"""Run the four-method, all-demand comparison in isolated workers."""

import argparse
from collections import defaultdict
from dataclasses import replace
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import random
import statistics
import subprocess
import sys
from time import perf_counter

from .all_levels import METHODS, all_levels
from .corpus import controls, load_network, published, random_network, record, sndlib
from .model import Network, exhaustive_boundary, minimal_cuts
from .run import atomic_json, json_bytes, peak_memory_bytes, write_csv


def corpus():
    arcs = ((1, 3), (0, 1), (2, 1), (1, 2), (2, 3), (0, 2))
    zhou = Network(4, arcs, (3, 2, 1, 1, 1, 2), 0, 3)
    niu = replace(zhou, w=(5, 3, 2, 2, 3, 4))
    reference = [record("zhou-fig1", "published", zhou, 1, counts=[4, 8, 8, 5]),
                 record("niu-fig1", "published", niu, 7, expected_count=7)]
    reference.extend([published()[0], published()[1], published()[2]])
    result = reference[:]
    for case in controls()[::3]:
        net = load_network(case["network"])
        for factor in (1, 2, 3):
            scaled = replace(net, w=(factor,) * len(net.w))
            result.append(record(f"{case['structure']}-scale{factor}", "structured", scaled, 1))
    for n in (8, 12):
        for density in ("sparse", "dense"):
            for shape in ("dag", "cyclic"):
                for rep in (20, 21, 22):
                    net = random_network(n, density, shape, "low", rep)
                    for factor in (1, 2):
                        scaled = replace(net, w=tuple(factor * cap for cap in net.w))
                        result.append(record(f"r-{n}-{density}-{shape}-{rep}-scale{factor}",
                                             "random", scaled, 1))
    for case in sndlib():
        if case["demand_percent_targets"][0] == 25:
            result.append(case)
    return result


def validate():
    cases = [case for case in corpus()[:5] if not case["case_id"].startswith("fm16")]
    # Include the article examples, a gap between serial cut capacities,
    # and several hundred heterogeneous directed/undirected small graphs.
    cases.append(record("series-gap", "check", Network(3, ((0, 1), (1, 2)), (2, 5), 0, 2), 1))
    rng = random.Random(20261126)
    for i in range(240):
        n = rng.randint(3, 5)
        arcs = [(v, v + 1) for v in range(n - 1)]
        choices = [(u, v) for u in range(n) for v in range(n) if u != v]
        arcs += rng.choices(choices, k=rng.randint(0, 3))
        net = Network(n, tuple(arcs), tuple(rng.randint(1, 3) for _ in arcs), 0, n - 1, bool(i % 2))
        cases.append(record(f"oracle-{i}", "check", net, 1))
    levels = 0
    for case in cases:
        net = load_network(case["network"])
        cuts = minimal_cuts(net)
        capacity = min(sum(net.w[e] for e in cut) for cut in cuts)
        expected = {k: exhaustive_boundary(net, k + 1) for k in range(capacity)}
        if "counts" in case and [len(expected[k]) for k in range(capacity)] != case["counts"]:
            raise AssertionError(f"Published counts differ for {case['case_id']}")
        if "expected_count" in case and len(expected[case["demand"] - 1]) != case["expected_count"]:
            raise AssertionError(f"Published count differs for {case['case_id']}")
        for method in METHODS:
            actual = dict(all_levels(net, cuts, method))
            if actual != expected:
                differing = [k for k, vectors in expected.items() if actual.get(k) != vectors]
                raise AssertionError(f"{case['case_id']} {method} differs at levels {differing}")
        levels += capacity
    print(f"All four methods matched exhaustive boundaries on {len(cases)} networks and {levels} demands.")


def worker():
    task = json.load(sys.stdin)
    net = load_network(task["network"])
    cuts = tuple(map(tuple, task["cuts"]))
    method = task["method"]
    records = []
    enumeration = 0.0
    iterator = iter(all_levels(net, cuts, method))
    while True:
        start = perf_counter()
        try:
            k, vectors = next(iterator)
        except StopIteration:
            enumeration += perf_counter() - start
            break
        elapsed = perf_counter() - start
        enumeration += elapsed
        digest = sha256()
        for x in sorted(vectors):
            digest.update(json_bytes(x) + b"\n")
        records.append(dict(demand=k + 1, count=len(vectors), digest=digest.hexdigest(),
                            seconds=elapsed))
        del vectors
    records.sort(key=lambda row: row["demand"])
    print(json.dumps(dict(enumeration_seconds=enumeration, levels=records,
                          peak_process_bytes=peak_memory_bytes())))


def trial(net, cuts, method, timeout, capacity):
    start = perf_counter()
    try:
        proc = subprocess.run([sys.executable, "-m", "dmcbench.all_run", "_worker"],
                              input=json_bytes(dict(network=net, cuts=cuts, method=method)),
                              capture_output=True, timeout=timeout, check=True)
        row = json.loads(proc.stdout)
        if [r["demand"] for r in row["levels"]] != list(range(1, capacity + 1)):
            raise ValueError("Missing or duplicate demand in worker output")
        row["status"] = "ok"
    except subprocess.TimeoutExpired:
        row = {"status": "timeout"}
    except subprocess.CalledProcessError as error:
        row = {"status": "error", "detail": error.stderr.decode(errors="replace")[-4000:]}
    except (OSError, ValueError) as error:
        row = {"status": "error", "detail": str(error)}
    row["worker_seconds"] = perf_counter() - start
    return row


def summarize(out, rows, repeats):
    fields = ("case_id family method repeat status max_flow cut_count cut_seconds "
              "enumeration_seconds worker_seconds peak_process_bytes detail").split()
    write_csv(out / "results.csv", rows, fields)
    levels = [dict(case_id=r["case_id"], method=r["method"], repeat=r["repeat"], **level)
              for r in rows if r["status"] == "ok" for level in r["levels"]]
    write_csv(out / "levels.csv", levels, ("case_id", "method", "repeat", "demand", "count", "digest", "seconds"))
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["case_id"]].append(row)
    reports = []
    ratios = {method: [] for method in METHODS}
    for case_id, trials in grouped.items():
        successful = [r for r in trials if r["status"] == "ok"]
        signatures = {tuple((l["demand"], l["count"], l["digest"]) for l in r["levels"])
                      for r in successful}
        finishers = {r["method"] for r in successful}
        state = "mismatch" if len(signatures) > 1 else (
            "agree_among_completed" if len(finishers) >= 2 else "insufficient_completed_methods")
        reports.append(dict(case_id=case_id, status=state, completed_methods=len(finishers)))
        if state == "mismatch" or len(trials) != len(METHODS) * repeats:
            continue
        times = {method: [r["enumeration_seconds"] for r in successful if r["method"] == method]
                 for method in METHODS}
        medians = {method: statistics.median(values) for method, values in times.items()
                   if len(values) == repeats}
        if medians:
            best = min(medians.values())
            for method in METHODS:
                ratios[method].append(medians[method] / best if method in medians else math.inf)
    write_csv(out / "agreement.csv", reports, ("case_id", "status", "completed_methods"))
    profiles = [dict(method=m, tau=t, fraction=sum(x <= t for x in values)/len(values),
                     denominator=len(values))
                for m, values in ratios.items() if values for t in (1, 1.25, 1.5, 2, 3, 5, 10, 20)]
    write_csv(out / "profiles.csv", profiles, ("method", "tau", "fraction", "denominator"))
    return any(row["status"] == "mismatch" for row in reports)


def run(args):
    if not math.isfinite(args.timeout) or args.timeout <= 0 or args.repeats < 1:
        raise ValueError("Use a positive finite limit and at least one repeat")
    cases = corpus()
    if args.suite == "smoke":
        cases = cases[:5]
    elif args.suite == "pilot":
        cases = cases[:5] + [case for case in cases[5:] if case["family"] == "structured"
                            and case["case_id"].endswith("scale1")]
        cases += [case for case in corpus() if case["case_id"].startswith((
            "r-8-sparse-dag-20-", "r-12-dense-cyclic-20-",
            "sndlib-abilene-adjacent-low-", "sndlib-polska-diameter-high-"))]
    random.Random(20261126).shuffle(cases)
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    checkpoints = out / "trials"
    checkpoints.mkdir(exist_ok=True)
    metadata = dict(version="1.0.0", suite=args.suite, timeout_seconds=args.timeout,
                    repeats=args.repeats, python=sys.version, platform=platform.platform(),
                    processor=platform.processor(), executable=sys.executable, methods=list(METHODS),
                    manifest_sha256=sha256(json_bytes(cases)).hexdigest())
    path = out / "run.json"
    if path.exists() and json.loads(path.read_text()) != metadata:
        raise ValueError("Settings or machine changed. Use a new output directory.")
    atomic_json(path, metadata)
    atomic_json(out / "instances.json", cases)
    rows = []
    total = len(cases) * len(METHODS) * args.repeats
    print(f"{len(cases)} networks, {total} trials, {args.timeout:g}s per all-demand worker.", flush=True)
    try:
        for i, case in enumerate(cases):
            prepared = checkpoints / f"{i:03d}-cuts.json"
            if not prepared.exists():
                net = load_network(case["network"])
                start = perf_counter()
                cuts = minimal_cuts(net)
                atomic_json(prepared, dict(cuts=cuts, cut_seconds=perf_counter() - start))
            setup = json.loads(prepared.read_text())
            cuts = setup["cuts"]
            capacity = min(sum(case["network"]["w"][e] for e in cut) for cut in cuts)
            for repeat in range(args.repeats):
                shift = (i + repeat) % len(METHODS)
                for method in METHODS[shift:] + METHODS[:shift]:
                    saved = checkpoints / f"{i:03d}-{repeat}-{method}.json"
                    row = json.loads(saved.read_text()) if saved.exists() else None
                    if row is None or row["status"] == "error":
                        row = trial(case["network"], cuts, method, args.timeout, capacity)
                        if row["status"] == "ok":
                            counts = [level["count"] for level in row["levels"]]
                            if ("counts" in case and counts != case["counts"]
                                or "expected_count" in case and
                                counts[case["demand"] - 1] != case["expected_count"]):
                                row["status"] = "error"
                                row["detail"] = "Published boundary count mismatch"
                        row.update(case_id=case["case_id"], family=case["family"], repeat=repeat,
                                   method=method, max_flow=capacity, cut_count=len(cuts),
                                   cut_seconds=setup["cut_seconds"])
                        atomic_json(saved, row)
                    rows.append(row)
                    print(f"[{len(rows)}/{total}] {case['case_id']} {method}: {row['status']}", flush=True)
    finally:
        mismatch = summarize(out, rows, args.repeats)
    return 2 if mismatch or any(r["status"] == "error" for r in rows) else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("_worker")
    bench = sub.add_parser("run")
    bench.add_argument("--suite", choices=("smoke", "pilot", "study"), default="study")
    bench.add_argument("--out", type=Path, required=True)
    bench.add_argument("--timeout", type=float, default=120)
    bench.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    if args.command == "validate":
        validate()
    elif args.command == "_worker":
        worker()
    else:
        sys.exit(run(args))


if __name__ == "__main__":
    main()
