"""Repeat the frozen fixed-demand and all-demand timing cases."""

import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import platform
from random import Random
from statistics import median
import sys
from time import perf_counter

from dmcbench import all_run, run
from dmcbench.corpus import load_network
from dmcbench.model import minimal_cuts


ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "protocol" / "cases.json"
REPEATS = 5
ORDER_SEED = 20261127


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_result(study, item, row):
    if row["status"] != "ok":
        return row
    if study == "fixed":
        observed = [[row["demand"], row["vector_count"], row["vector_digest"]]]
    else:
        observed = [[r["demand"], r["count"], r["digest"]] for r in row["levels"]]
    if observed != item["expected"] or row["cut_count"] != item["archived_cut_count"]:
        row.update(status="mismatch", detail="Boundary digest, count, or cut count differs from archive")
    else:
        row["archive_agreement"] = True
    return row


def prepare_all(cases, out):
    path = out / "all_cutsets.json"
    if path.exists():
        return read_json(path)
    prepared = {}
    for item in cases:
        case = item["case"]
        net = load_network(case["network"])
        start = perf_counter()
        cuts = minimal_cuts(net)
        seconds = perf_counter() - start
        if len(cuts) != item["archived_cut_count"]:
            raise ValueError(f"Binary cut count differs on {case['case_id']}")
        prepared[case["case_id"]] = {
            "cuts": cuts, "cut_seconds": seconds,
            "capacity": min(sum(net.w[e] for e in cut) for cut in cuts),
        }
    run.atomic_json(path, prepared)
    return prepared


def timing_summary(out, rows, studies, repeats):
    groups = defaultdict(list)
    for row in rows:
        groups[row["study"], row["case_id"], row["method"]].append(row)
    timing_fields = (
        "enumeration_seconds", "cut_seconds", "total_seconds", "worker_seconds",
    )
    summary = []
    for (study, case_id, method), trials in sorted(groups.items()):
        accepted = [row for row in trials if row["status"] == "ok"]
        record = dict(study=study, case_id=case_id, stratum=trials[0]["stratum"], method=method,
                      expected_repeats=repeats, recorded=len(trials), completed=len(accepted),
                      timeouts=sum(r["status"] == "timeout" for r in trials),
                      errors=sum(r["status"] not in ("ok", "timeout") for r in trials))
        for field in timing_fields:
            values = [row[field] for row in accepted if field in row]
            for name, stat in (("median", median), ("min", min), ("max", max)):
                record[f"{field}_{name}"] = stat(values) if values else ""
        summary.append(record)
    fields = ("study", "case_id", "stratum", "method", "expected_repeats", "recorded",
              "completed", "timeouts", "errors")
    measures = tuple(f"{field}_{stat}" for field in timing_fields for stat in ("median", "min", "max"))
    run.write_csv(out / "timing_summary.csv", summary, fields + measures)

    pairs = []
    for study, plan in studies.items():
        for item in plan["cases"]:
            case_id = item["case"]["case_id"]
            first, second = item["archived_leaders"]
            first_trials = {r["repeat"]: r["enumeration_seconds"]
                            for r in groups[study, case_id, first] if r["status"] == "ok"}
            second_trials = {r["repeat"]: r["enumeration_seconds"]
                             for r in groups[study, case_id, second] if r["status"] == "ok"}
            common = sorted(first_trials.keys() & second_trials.keys())
            ratios = [second_trials[i] / first_trials[i] for i in common if first_trials[i] > 0]
            pairs.append(dict(
                study=study, case_id=case_id, stratum=item["stratum"],
                archived_first=first, archived_second=second,
                archived_ratio=item["archived_runner_up_ratio"], paired_repeats=len(common),
                ratio_repeats=len(ratios),
                archived_order_held=sum(first_trials[i] < second_trials[i] for i in common),
                order_reversed=sum(first_trials[i] > second_trials[i] for i in common),
                ties=sum(first_trials[i] == second_trials[i] for i in common),
                median_ratio=median(ratios) if ratios else "",
                min_ratio=min(ratios) if ratios else "", max_ratio=max(ratios) if ratios else "",
            ))
    run.write_csv(out / "paired_order.csv", pairs, tuple(pairs[0]))


def benchmark(out, smoke):
    studies = read_json(MANIFEST)
    for plan in studies.values():
        if smoke:
            plan["cases"] = [next(item for item in plan["cases"] if item["stratum"] == "short")]
        valid = {case["case"]["case_id"] for case in plan["cases"]}
        if len(valid) != len(plan["cases"]):
            raise ValueError("Frozen case IDs must be unique within a study")
        Random(ORDER_SEED).shuffle(plan["cases"])
    repeats = 1 if smoke else REPEATS
    total = repeats * sum(len(p["methods"]) * len(p["cases"]) for p in studies.values())
    out.mkdir(parents=True, exist_ok=True)
    checkpoints = out / "trials"
    checkpoints.mkdir(exist_ok=True)
    metadata = {
        "mode": "smoke" if smoke else "study", "repeats": repeats, "total_jobs": total,
        "order_seed": ORDER_SEED, "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "python": sys.version, "executable": sys.executable, "platform": platform.platform(),
        "processor": platform.processor(), "logical_cpus": os.cpu_count(),
        "cpu_hint": os.getenv("PROCESSOR_IDENTIFIER"),
        "code_sha256": {
            path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted([Path(__file__).resolve(), *ROOT.glob("dmcbench/*.py")])
        },
    }
    info = out / "run.json"
    if info.exists() and metadata != read_json(info):
        raise ValueError("Run settings, code, or machine changed. Use a fresh output folder.")
    run.atomic_json(info, metadata)
    run.atomic_json(out / "instances_and_baselines.json", studies)
    prepared = prepare_all(studies["all"]["cases"], out)
    print(f"{total} jobs. Results: {out}", flush=True)
    rows = []
    try:
        for study, plan in studies.items():
            methods = plan["methods"]
            for repeat in range(repeats):
                for index, item in enumerate(plan["cases"]):
                    case = item["case"]
                    case_id = case["case_id"]
                    shift = (index + repeat) % len(methods)
                    for method in methods[shift:] + methods[:shift]:
                        key = hashlib.sha256(run.json_bytes([study, case_id, method, repeat])).hexdigest()[:24]
                        saved = checkpoints / f"{key}.json"
                        if saved.exists():
                            row = read_json(saved)
                        else:
                            if study == "fixed":
                                row = run.trial(case, method, repeat, plan["timeout"], False)
                            else:
                                setup = prepared[case_id]
                                row = all_run.trial(case["network"], setup["cuts"], method,
                                                    plan["timeout"], setup["capacity"])
                                row.update(cut_count=len(setup["cuts"]), max_flow=setup["capacity"],
                                           cut_seconds=setup["cut_seconds"])
                            row.update(study=study, case_id=case_id, family=case["family"],
                                       stratum=item["stratum"], method=method, repeat=repeat)
                            check_result(study, item, row)
                            run.atomic_json(saved, row)
                        rows.append(row)
                        print(f"[{len(rows)}/{total}] {study} {case_id} {method} "
                              f"rep {repeat + 1}: {row['status']}", flush=True)
                        if row["status"] not in {"ok", "timeout"}:
                            raise RuntimeError(f"{case_id} {method}: {row.get('detail', row['status'])}")
    finally:
        fields = ("study", "case_id", "family", "stratum", "method", "repeat", "status",
                  "archive_agreement", "detail", "cut_count", "cut_seconds", "enumeration_seconds",
                  "total_seconds", "worker_seconds", "vector_count", "vector_digest", "max_flow")
        run.write_csv(out / "results.csv", rows, fields)
        timing_summary(out, rows, studies, repeats)
        run.atomic_json(out / "progress.json", {
            "recorded": len(rows), "total": total,
            "completed_with_archive_agreement": sum(r.get("archive_agreement", False) for r in rows),
            "timeouts": sum(r["status"] == "timeout" for r in rows),
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Run one short case per study once.")
    parser.add_argument("--out", type=Path, help="Override the output directory.")
    args = parser.parse_args()
    default = ROOT / ("repeat_smoke" if args.smoke else "repeat_results")
    benchmark((args.out or default).resolve(), args.smoke)


if __name__ == "__main__":
    main()
