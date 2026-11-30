"""Verify the timing repeats and recompute the original-leading-pair summaries."""

import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from statistics import median
from zipfile import ZipFile


def rows(archive, member):
    return list(csv.DictReader(io.StringIO(archive.read(member).decode("utf-8-sig"))))


def original_data(archive, study):
    prefix = "study_60s/" if study == "fixed" else "all_study/"
    config = json.loads(archive.read(prefix + "run.json"))
    if study == "fixed":
        inputs = [json.loads(line) for line in archive.read(prefix + "instances.jsonl").splitlines()]
    else:
        inputs = json.loads(archive.read(prefix + "instances.json"))
    stats = {(r["case_id"], r["algorithm" if study == "fixed" else "method"]): r
             for r in rows(archive, prefix + "results.csv")}
    signatures = defaultdict(list)
    if study == "all":
        for r in rows(archive, prefix + "levels.csv"):
            signatures[r["case_id"], r["method"]].append(
                [int(r["demand"]), int(r["count"]), r["digest"]]
            )
    return config, {r["case_id"]: r for r in inputs}, stats, signatures


def verify(repeats, fixed_archive, all_archive, code_root, provenance_path):
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    for archive in (repeats, fixed_archive, all_archive):
        digest = sha256(archive.read_bytes()).hexdigest()
        assert digest == provenance[archive.name]["public_sha256"], archive.name

    raw_manifest = (code_root / "protocol" / "cases.json").read_bytes()
    manifest = json.loads(raw_manifest)

    with ZipFile(repeats) as result:
        root = "repeat_results/"
        metadata = json.loads(result.read(root + "run.json"))
        assert metadata["mode"] == "study" and metadata["repeats"] == 5
        assert metadata["manifest_sha256"] == sha256(raw_manifest).hexdigest()
        for source, digest in metadata["code_sha256"].items():
            assert sha256((code_root / source).read_bytes()).hexdigest() == digest, source
        assert len(metadata["code_sha256"]) == 10
        delivered = json.loads(result.read(root + "instances_and_baselines.json"))
        for study in manifest:
            actual = delivered[study]
            wanted = manifest[study]
            assert {k: v for k, v in actual.items() if k != "cases"} == {
                k: v for k, v in wanted.items() if k != "cases"}
            assert sorted(actual["cases"], key=lambda x:x["case"]["case_id"]) == sorted(
                wanted["cases"], key=lambda x:x["case"]["case_id"])
        checkpoints = [json.loads(result.read(name)) for name in result.namelist()
                       if name.startswith(root + "trials/") and name.endswith(".json")]
        raw = rows(result, root + "results.csv")
        progress = json.loads(result.read(root + "progress.json"))
        reported_summary = rows(result, root + "paired_order.csv")
        timing_summary = rows(result, root + "timing_summary.csv")

    def job(r):
        return (r["study"], r["case_id"], r["method"], int(r["repeat"]))

    expected = set()
    index = {}
    for study, path in (("fixed", fixed_archive), ("all", all_archive)):
        with ZipFile(path) as archive:
            config, inputs, stats, original = original_data(archive, study)
        plan = manifest[study]
        assert provenance[path.name]["original_sha256"] == plan["archive_sha256"], path.name
        assert config["timeout_seconds"] == plan["timeout"] and config["methods"] == plan["methods"]
        for field in ("platform", "processor", "python", "logical_cpus", "cpu_hint"):
            if field in config:
                assert metadata[field] == config[field], field
        for item in plan["cases"]:
            case_id = item["case"]["case_id"]
            assert item["case"] == inputs[case_id]
            index[study, case_id] = item
            leaders = sorted(plan["methods"], key=lambda m: (float(stats[case_id, m]["enumeration_seconds"]), m))
            assert leaders[:2] == item["archived_leaders"]
            for method in plan["methods"]:
                archived = stats[case_id, method]
                assert archived["status"] == "ok" and int(archived["cut_count"]) == item["archived_cut_count"]
                signature = (
                    [[int(archived["demand"]), int(archived["vector_count"]), archived["vector_digest"]]]
                    if study == "fixed" else sorted(original[case_id, method])
                )
                assert signature and signature == item["expected"]
                expected.update((study, case_id, method, i) for i in range(5))
    assert len(raw) == len(checkpoints) == len(expected) == metadata["total_jobs"] == 460
    assert {job(r) for r in raw} == {job(r) for r in checkpoints} == expected
    assert all(progress[k] == len(expected) for k in ("total", "recorded", "completed_with_archive_agreement"))
    assert progress["timeouts"] == 0
    raw_index = {job(r): r for r in raw}
    times = defaultdict(dict)
    for r in checkpoints:
        study, case_id, method, repeat = job(r)
        item = index[study, case_id]
        assert r["status"] == "ok" and r["archive_agreement"]
        assert r["stratum"] == item["stratum"] and r["cut_count"] == item["archived_cut_count"]
        signature = ([[r["demand"], r["vector_count"], r["vector_digest"]]]
                     if study == "fixed" else [[l["demand"], l["count"], l["digest"]] for l in r["levels"]])
        assert signature == item["expected"]
        exported = raw_index[job(r)]
        for field in ("status", "archive_agreement", "stratum", "cut_count", "cut_seconds",
                      "enumeration_seconds", "worker_seconds", "total_seconds", "vector_count",
                      "vector_digest", "max_flow"):
            assert exported[field] == str(r.get(field, "")), (job(r), field)
        seconds = r["enumeration_seconds"]
        assert math.isfinite(seconds) and seconds > 0
        times[study, case_id][method, repeat] = seconds

    assert len(timing_summary) == len(expected) // 5
    for r in timing_summary:
        study, case_id, method = r["study"], r["case_id"], r["method"]
        sample = [times[study, case_id][method, i] for i in range(5)]
        assert int(r["completed"]) == 5
        for key, stat in (("median", median), ("min", min), ("max", max)):
            assert float(r[f"enumeration_seconds_{key}"]) == stat(sample)

    assert len(reported_summary) == len(index)
    totals = defaultdict(Counter)
    for r in reported_summary:
        study, case_id = r["study"], r["case_id"]
        item = index[study, case_id]
        first, second = item["archived_leaders"]
        assert (r["archived_first"], r["archived_second"], r["stratum"]) == (first, second, item["stratum"])
        ts = times[study, case_id]
        ratio = [ts[second, i] / ts[first, i] for i in range(5)]
        held, switched = sum(x > 1 for x in ratio), sum(x < 1 for x in ratio)
        assert held == int(r["archived_order_held"]) and switched == int(r["order_reversed"])
        assert int(r["ties"]) == 5 - held - switched
        assert [float(r[k]) for k in ("median_ratio", "min_ratio", "max_ratio")] == [
            median(ratio), min(ratio), max(ratio)]
        t = totals[study, item["stratum"]]
        t.update(cases=1, holds=held, reversals=switched, ties=5-held-switched)
        winner_count = sum(
            ts[first, i] == min(ts[m, i] for m in manifest[study]["methods"]) for i in range(5)
        )
        print(study, case_id, f"{held}/5 pair, {winner_count}/5 overall",
              f"{median(ratio):.4f} [{min(ratio):.4f}, {max(ratio):.4f}]")
    for key, tally in sorted(totals.items()):
        print(key, dict(tally))
    print(f"Verified all {len(checkpoints)} completed trials, archived boundaries, solver hashes and timing summaries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--results", type=Path, default=root / "results")
    args = parser.parse_args()
    verify(
        args.results / "repeat_results_20261128.zip",
        args.results / "study_60s_20261126.zip",
        args.results / "all_study_20261127.zip",
        root,
        args.results / "archive_provenance.json",
    )
