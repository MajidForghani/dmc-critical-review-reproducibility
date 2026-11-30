"""Command line runner with a process per timed trial and atomic checkpoints."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
from time import perf_counter

from . import __version__
from .algorithms import ALGORITHMS, solve
from .corpus import SUITES, load_network


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def atomic_json(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_bytes(json_bytes(value) + b"\n")
    temp.replace(path)


def peak_memory_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (field, ctypes.c_size_t) for field in (
                    "peak_ws", "ws", "peak_paged_pool", "paged_pool", "peak_nonpaged_pool",
                    "nonpaged_pool", "page_file", "peak_page_file")
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.windll.kernel32.GetCurrentProcess
        handle.restype = wintypes.HANDLE
        measure = ctypes.windll.psapi.GetProcessMemoryInfo
        measure.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
        return int(counters.peak_ws) if measure(handle(), ctypes.byref(counters), counters.cb) else None
    try:
        import resource
        size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return size if sys.platform == "darwin" else size * 1024
    except (ImportError, AttributeError):
        return None


def worker():
    task = json.load(sys.stdin)
    case, method = task["case"], task["method"]
    net = load_network(case["network"])
    vectors, stats = solve(net, case["demand"], method)
    stats["peak_process_bytes"] = peak_memory_bytes()
    digest = hashlib.sha256()
    for vector in sorted(vectors):
        digest.update(json_bytes(vector))
        digest.update(b"\n")
    stats.update(vector_count=len(vectors), vector_digest=digest.hexdigest())
    if task.get("vectors"):
        stats["vectors"] = sorted(vectors)
    print(json.dumps(stats, separators=(",", ":")))


def trial(case, method, repeat, timeout, keep_vectors):
    net = case["network"]
    row = dict(case_id=case["case_id"], family=case["family"], demand=case["demand"],
               nodes=net["n"], arcs=len(net["arcs"]), directed=net.get("directed", True),
               algorithm=method, repeat=repeat)
    start = perf_counter()
    try:
        proc = subprocess.run([sys.executable, "-m", "dmcbench", "_worker"],
                              input=json_bytes(dict(case=case, method=method, vectors=keep_vectors)),
                              capture_output=True, timeout=timeout)
        if proc.returncode:
            row.update(status="error", detail=proc.stderr.decode(errors="replace")[-4000:])
        else:
            result = json.loads(proc.stdout)
            row.update(result)
            timing = result["cut_seconds"] + result["enumeration_seconds"]
            row.update(status="ok", total_seconds=timing)
            if "expected_count" in case and case["expected_count"] != result["vector_count"]:
                row.update(status="wrong_count", detail=f"Expected {case['expected_count']}")
    except subprocess.TimeoutExpired:
        row.update(status="timeout")
    except (OSError, ValueError) as error:
        row.update(status="error", detail=str(error))
    row["worker_seconds"] = perf_counter() - start
    return row


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def summarize(out):
    metadata = json.loads((out / "run.json").read_text())
    methods = metadata["methods"]
    repeats = metadata["repeats"]
    rows = [json.loads(p.read_text()) for p in sorted((out / "trials").glob("*.json"))]
    fields = ("case_id family demand nodes arcs directed algorithm repeat status cut_count maximum_flow "
              "vector_count vector_digest cut_seconds enumeration_seconds total_seconds worker_seconds "
              "support_index_seconds peak_process_bytes candidates verified duplicate_removals cut_evaluations maxflow_calls "
              "residual_searches duplicate_cut_checks supports structural_accepts detail").split()
    write_csv(out / "results.csv", rows, fields)
    groups = {}
    for row in rows:
        groups.setdefault(row["case_id"], []).append(row)
    ratios = {metric: {a: [] for a in methods} for metric in ("enumeration_seconds", "total_seconds")}
    checks, summary = [], []
    for case, trials in groups.items():
        successful = [row for row in trials if row["status"] == "ok"]
        wrong = any(row["status"] == "wrong_count" for row in trials)
        digests = {row["vector_digest"] for row in successful}
        if wrong or len(digests) > 1:
            agreement = "mismatch"
        elif len({r["algorithm"] for r in successful}) >= 2:
            agreement = "agree_among_completed"
        else:
            agreement = "insufficient_completed_methods"
        complete = len(trials) == len(methods) * repeats
        checks.append(dict(case_id=case, family=trials[0]["family"], state=agreement,
                           trials=len(trials), expected_trials=len(methods)*repeats,
                           completed_methods=len({r["algorithm"] for r in successful})))
        if not complete or agreement == "mismatch":
            continue
        for metric, times in ratios.items():
            medians = {}
            for method in methods:
                values = [r[metric] for r in successful if r["algorithm"] == method]
                if len(values) == repeats:
                    medians[method] = statistics.median(values)
            if medians:
                best = min(medians.values())
                for method in methods:
                    times[method].append(medians[method] / best if method in medians else math.inf)
    write_csv(out / "agreement.csv", checks,
              ("case_id", "family", "state", "trials", "expected_trials", "completed_methods"))
    for family in ["all", *sorted({row["family"] for row in rows})]:
        for method in methods:
            subset = [r for r in rows if r["algorithm"] == method
                      and (family == "all" or r["family"] == family)]
            summary.append(dict(family=family, algorithm=method, trials=len(subset),
                                **{s: sum(r["status"] == s for r in subset)
                                   for s in ("ok", "timeout", "error", "wrong_count")}))
    write_csv(out / "completion.csv", summary,
              ("family", "algorithm", "trials", "ok", "timeout", "error", "wrong_count"))
    profiles = []
    for metric, times in ratios.items():
        for method, values in times.items():
            for tau in (1, 1.05, 1.1, 1.25, 1.5, 2, 3, 4, 5, 10, 20, 50, 100, 1000):
                if values:
                    profiles.append(dict(metric=metric, algorithm=method, tau=tau,
                                         fraction=sum(value <= tau for value in values) / len(values),
                                         denominator=len(values)))
    write_csv(out / "profiles.csv", profiles, ("metric", "algorithm", "tau", "fraction", "denominator"))
    return sum(row["state"] == "mismatch" for row in checks)


def run(args):
    frozen = Path(__file__).parent / "data" / (args.suite + ".jsonl")
    manifest = args.instances or frozen
    data = manifest.read_bytes()
    cases = [json.loads(line) for line in data.splitlines() if line.strip()]
    if args.family:
        cases = [case for case in cases if case["family"] == args.family]
    if not cases or len({c["case_id"] for c in cases}) != len(cases):
        raise ValueError("Manifest filter must select cases with unique IDs")
    for case in cases:
        load_network(case["network"])
    methods = list(dict.fromkeys(args.algorithms.split(",")))
    if set(methods) - set(ALGORITHMS):
        raise ValueError(f"Choose algorithm IDs from {', '.join(ALGORITHMS)}")
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.repeats < 1:
        raise ValueError("Specify a positive finite timeout and at least one repetition")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "trials").mkdir(exist_ok=True)
    meta = dict(version=__version__, suite=args.suite, case_count=len(cases), family=args.family,
                manifest_sha256=hashlib.sha256(data).hexdigest(), methods=methods,
                repeats=args.repeats, timeout_seconds=args.timeout, keep_vectors=args.keep_vectors,
                python=sys.version, executable=sys.executable, platform=platform.platform(),
                machine=platform.machine(), processor=platform.processor(), logical_cpus=os.cpu_count(),
                cpu_hint=os.environ.get("PROCESSOR_IDENTIFIER"))
    meta_file = out / "run.json"
    if meta_file.exists():
        if json.loads(meta_file.read_text()) != meta:
            raise ValueError("Run settings or machine metadata differ. Use a new output folder.")
    else:
        atomic_json(meta_file, meta)
        (out / "instances.jsonl").write_bytes(b"".join(json_bytes(case) + b"\n" for case in cases))
    random.Random(20261125).shuffle(cases)
    total = len(cases) * len(methods) * args.repeats
    print(f"{len(cases)} cases, {total} trials ({args.timeout:g}s limit per worker).", flush=True)
    done = 0
    try:
        for repeat in range(args.repeats):
            for index, case in enumerate(cases):
                shift = (index + repeat) % len(methods)
                for method in methods[shift:] + methods[:shift]:
                    done += 1
                    key = hashlib.sha256(json_bytes([case["case_id"], method, repeat])).hexdigest()[:24]
                    path = out / "trials" / (key + ".json")
                    if path.exists():
                        continue
                    row = trial(case, method, repeat, args.timeout, args.keep_vectors)
                    atomic_json(path, row)
                    if done % 25 == 0 or row["status"] != "ok" or total < 25:
                        print(f"[{done}/{total}] {case['case_id']} {method}: {row['status']}", flush=True)
    finally:
        mismatches = summarize(out)
        print(f"{mismatches} mismatching cases. Files: {out}", flush=True)
    if mismatches:
        return 2
    if any(json.loads(p.read_text())["status"] == "error" for p in (out / "trials").glob("*.json")):
        return 3
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    bench = sub.add_parser("run", help="Run, or resume, the comparison")
    bench.add_argument("--suite", choices=SUITES, default="smoke")
    bench.add_argument("--instances", type=Path, help="Optional JSONL manifest in the bundled schema")
    bench.add_argument("--family", choices=("published", "structured", "random", "sndlib"))
    bench.add_argument("--out", type=Path, required=True)
    bench.add_argument("--timeout", type=float, default=30)
    bench.add_argument("--repeats", type=int, default=1)
    bench.add_argument("--algorithms", default=",".join(ALGORITHMS))
    bench.add_argument("--keep-vectors", action="store_true", help="Store every output vector (small cases only)")
    report = sub.add_parser("summarize", help="Rebuild CSVs from saved trials")
    report.add_argument("--out", type=Path, required=True)
    sub.add_parser("validate", help="Check six algorithms against small independent oracles")
    sub.add_parser("_worker", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        if args.command == "_worker":
            worker()
            return 0
        if args.command == "validate":
            from .validation import validate
            validate()
            return 0
        if args.command == "summarize":
            return 2 if summarize(args.out) else 0
        return run(args)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
