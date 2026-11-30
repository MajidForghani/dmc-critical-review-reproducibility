"""Reproduce the fixed-demand benchmark summaries and performance profiles."""

import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from zipfile import ZipFile


METHODS = {
    "jly": ("JLY", "#222222", "-"),
    "fm2016": ("FM16", "#0072B2", (0, (5, 2))),
    "ngl2017": ("NGL17", "#009E73", (0, (2, 1.6))),
    "nx2020": ("NX20", "#AA4499", (0, (5, 2, 1, 2))),
    "kozyra2022": ("K22", "#D55E00", (0, (1, 2))),
    "xu2026": ("X26", "#007C98", (0, (8, 2, 2, 2))),
}
METRICS = {
    "enumeration_seconds": "(a) Boundary enumeration",
    "total_seconds": "(b) Binary cuts + boundary enumeration",
}


def load_cases(archive_path):
    with ZipFile(archive_path) as archive:
        run = json.loads(archive.read("study_60s/run.json"))
        manifest = archive.read("study_60s/instances.jsonl")
        with archive.open("study_60s/results.csv") as raw:
            rows = list(csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8")))
    if hashlib.sha256(manifest).hexdigest() != run["manifest_sha256"]:
        raise ValueError("The input manifest does not match the run metadata.")
    cases = {case["case_id"]: case for case in map(json.loads, manifest.splitlines())}
    if len(cases) != run["case_count"] or run["repeats"] != 1:
        raise ValueError("This analysis expects the complete single-repetition study.")
    trials = defaultdict(dict)
    for row in rows:
        case_id, method = row["case_id"], row["algorithm"]
        if (case_id not in cases or method not in METHODS or method in trials[case_id]
                or row["repeat"] != "0"):
            raise ValueError(f"Unexpected trial for {case_id}, {method}.")
        if row["status"] not in {"ok", "timeout"}:
            raise ValueError(f"Unexpected run status for {case_id}, {method}: {row['status']}")
        if row["status"] == "ok":
            for metric in METRICS:
                row[metric] = float(row[metric])
                if not math.isfinite(row[metric]) or row[metric] <= 0:
                    raise ValueError(f"Invalid time for {case_id}, {method}: {metric}")
            expected = cases[case_id].get("expected_count")
            if expected is not None and int(row["vector_count"]) != expected:
                raise ValueError(f"Published count mismatch for {case_id}, {method}.")
        trials[case_id][method] = row
    if cases.keys() != trials.keys() or any(v.keys() != METHODS.keys() for v in trials.values()):
        raise ValueError("Missing scheduled trials.")
    completed = {}
    for case_id, trial in trials.items():
        ok = {method: row for method, row in trial.items() if row["status"] == "ok"}
        if len({(r["vector_count"], r["vector_digest"]) for r in ok.values()}) > 1:
            raise ValueError(f"Returned boundaries disagree for {case_id}.")
        completed[case_id] = ok
    return cases, completed


def wins(cases, metric, method):
    return sum(method in case and case[method][metric] == min(r[metric] for r in case.values())
               for case in cases)


def ratios(cases, metric, method):
    return [case[method][metric] / min(r[metric] for r in case.values())
            if method in case else math.inf for case in cases]


def print_summary(cases, completed):
    enumeration = "enumeration_seconds"
    total = "total_seconds"
    joint = [case for case in completed.values() if len(case) == len(METHODS)]
    hard = [case for case in joint if max(r[enumeration] for r in case.values()) >= 1]
    eligible = [case for case in completed.values() if case]
    print("Instances by family:", dict(Counter(case["family"] for case in cases.values())))
    print("Instances by number of finishers:", dict(sorted(Counter(map(len, completed.values())).items())))
    print("Method  Finish  Timeout  Wins: joint enum / hard enum / hard total   Within 2x: enum / total")
    for method, (label, _, _) in METHODS.items():
        count = sum(method in case for case in completed.values())
        print(label, count, len(cases) - count, wins(joint, enumeration, method),
              wins(hard, enumeration, method), wins(hard, total, method),
              *(sum(r <= 2 for r in ratios(eligible, metric, method)) for metric in METRICS))
    first_figure = [case for case_id, case in completed.items() if case_id.startswith("xu26-fig1-")]
    for method in ("nx2020", "kozyra2022"):
        pairs = [case[method][enumeration] / case["xu2026"][enumeration]
                 for case in eligible if method in case and "xu2026" in case]
        print(f"X26 vs {method}: {sum(r > 1 for r in pairs)}/{len(pairs)} wins,"
              f" median competitor/X26 ratio {median(pairs):.3f}")
        same_network_ratio = (sum(case[method][enumeration] for case in first_figure)
                              / sum(case["xu2026"][enumeration] for case in first_figure))
        print(f"  Xu et al. Fig. 1, ratio of summed enumeration times: {same_network_ratio:.3f}")


def plot_profiles(completed, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    eligible = [case for case in completed.values() if case]
    max_ratio = 20
    with plt.rc_context({"font.size": 8.5, "pdf.fonttype": 42}):
        fig, panels = plt.subplots(1, 2, sharey=True, figsize=(6.2, 2.78))
        for ax, (metric, title) in zip(panels, METRICS.items()):
            for method, (label, color, style) in METHODS.items():
                values = Counter(r for r in ratios(eligible, metric, method) if r <= max_ratio)
                points = sorted(set(values) | {1, max_ratio})
                cumulative = 0
                fractions = []
                for point in points:
                    cumulative += values[point]
                    fractions.append(cumulative / len(eligible))
                ax.step(points, fractions, where="post", color=color, linestyle=style,
                        linewidth=1.45, label=label)
            ax.set(xscale="log", xlim=(1, max_ratio), ylim=(0, 1.015),
                   title=title, xlabel=r"Time ratio $\tau$")
            ax.set_xticks([1, 2, 5, 10, 20], ["1", "2", "5", "10", "20"])
            ax.minorticks_off()
            ax.set_yticks([0, .2, .4, .6, .8, 1])
            ax.grid(alpha=.25, linewidth=.5)
            ax.spines[["top", "right"]].set_visible(False)
        panels[0].set_ylabel("Fraction of eligible cases")
        handles, labels = panels[0].get_legend_handles_labels()
        fig.legend(handles, labels, ncol=6, loc="lower center", frameon=False,
                   bbox_to_anchor=(.53, .01), handlelength=2.5)
        fig.subplots_adjust(left=.105, right=.98, bottom=.27, top=.88, wspace=.12)
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, metadata={"CreationDate": None})
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--figure", type=Path, default=Path("figures/dmc_profiles.pdf"))
    args = parser.parse_args()
    cases, completed = load_cases(args.archive)
    print_summary(cases, completed)
    plot_profiles(completed, args.figure)


if __name__ == "__main__":
    main()
