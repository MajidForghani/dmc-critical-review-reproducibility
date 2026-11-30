"""Recreate the timing-repeat protocol from the two original result archives."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile


FAMILIES = ("published", "structured", "random", "sndlib")


def archive_data(path, study):
    with ZipFile(path) as archive:
        prefix = "study_60s/" if study == "fixed" else "all_study/"
        manifest = archive.read(prefix + ("instances.jsonl" if study == "fixed" else "instances.json"))
        runs = list(csv.DictReader(io.StringIO(archive.read(prefix + "results.csv").decode("utf-8-sig"))))
        config = json.loads(archive.read(prefix + "run.json"))
        expected_hash = sha256(manifest if study == "fixed" else manifest.strip()).hexdigest()
        if expected_hash != config["manifest_sha256"]:
            raise ValueError(f"Manifest hash differs for {study}")
        if study == "fixed":
            cases = [json.loads(line) for line in manifest.splitlines()]
        else:
            cases = json.loads(manifest)
        levels = defaultdict(lambda: defaultdict(list))
        if study == "all":
            for row in csv.DictReader(io.StringIO(archive.read(prefix + "levels.csv").decode("utf-8-sig"))):
                levels[row["case_id"]][row["method"]].append(
                    [int(row["demand"]), int(row["count"]), row["digest"]]
                )
    return {case["case_id"]: case for case in cases}, runs, config, levels


def select(path, study):
    cases, runs, config, levels = archive_data(path, study)
    method_field = "algorithm" if study == "fixed" else "method"
    grouped = defaultdict(list)
    for row in runs:
        grouped[row["case_id"]].append(row)

    eligible = []
    for case_id, rows in grouped.items():
        if (len(rows) != len(config["methods"])
                or {r[method_field] for r in rows} != set(config["methods"])
                or any(r["status"] != "ok" for r in rows)):
            continue
        ranked = sorted(rows, key=lambda r: (float(r["enumeration_seconds"]), r[method_field]))
        best = float(ranked[0]["enumeration_seconds"])
        ratio = float(ranked[1]["enumeration_seconds"]) / best
        worker = sum(float(r["worker_seconds"]) for r in rows)
        eligible.append((case_id, best, ratio, worker, rows[0]["family"], ranked))

    selected, used = [], set()

    def take(stratum, predicate, count, key):
        for item in sorted(eligible, key=key):
            topology = re.sub(r"-d\d+$", "", item[0])
            if topology in used or not predicate(item):
                continue
            used.add(topology)
            selected.append((stratum, item))
            count -= 1
            if count == 0:
                return
        raise ValueError(f"Too few eligible {study} cases in {stratum}")

    if study == "fixed":
        take("close", lambda x: .01 <= x[1] < 1 and x[2] <= 1.10, 4,
             lambda x: (x[2], x[0]))
    else:
        take("close", lambda x: x[2] <= 1.20, 2, lambda x: (x[2], x[0]))
    for family in FAMILIES:
        take("short", lambda x: x[4] == family and x[1] < .01, 1,
             lambda x: sha256(x[0].encode()).hexdigest())
    take("slower", lambda x: x[3] <= 40, 2, lambda x: (-x[1], x[0]))

    payload = []
    for stratum, (case_id, best, ratio, worker, _, ranked) in selected:
        archived_methods = {}
        for row in ranked:
            method = row[method_field]
            archived_methods[method] = (
                [[int(row["demand"]), int(row["vector_count"]), row["vector_digest"]]]
                if study == "fixed" else sorted(levels[case_id][method])
            )
        baseline = archived_methods[ranked[0][method_field]]
        if not baseline or any(v != baseline for v in archived_methods.values()):
            raise ValueError(f"Archived digests disagree on {case_id}")
        payload.append({
            "stratum": stratum, "case": cases[case_id], "expected": baseline,
            "archived_leaders": [r[method_field] for r in ranked[:2]],
            "archived_fastest_seconds": best, "archived_runner_up_ratio": ratio,
            "archived_worker_seconds": worker,
            "archived_cut_count": int(ranked[0]["cut_count"]),
        })
    return {
        "archive": path.name, "archive_sha256": sha256(path.read_bytes()).hexdigest(),
        "timeout": config["timeout_seconds"], "methods": config["methods"], "cases": payload,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixed_archive", type=Path)
    parser.add_argument("all_archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-provenance", type=Path)
    args = parser.parse_args()
    manifest = {"fixed": select(args.fixed_archive, "fixed"), "all": select(args.all_archive, "all")}
    if args.public_provenance:
        provenance = json.loads(args.public_provenance.read_text(encoding="utf-8"))
        for study, record in manifest.items():
            info = provenance[record["archive"]]
            if record["archive_sha256"] != info["public_sha256"]:
                raise ValueError(f"Unexpected public archive hash for {study}")
            record["archive_sha256"] = info["original_sha256"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
