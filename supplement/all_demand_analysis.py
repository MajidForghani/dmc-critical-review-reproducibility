"""Verify the all-demand study and regenerate its performance profile."""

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
    "zhou2026": ("Zhou (addition)", "#0072B2", "-"),
    "niu2026": ("Niu (subtraction)", "#D55E00", (0, (1, 2))),
    "fm2016": ("FM16 repeated", "#009E73", (0, (5, 2))),
    "xu2026": ("X26 repeated", "#AA4499", (0, (5, 2, 1, 2))),
}


def analyze(path):
    with ZipFile(path) as archive:
        def read(name):
            return archive.read(f"all_study/{name}")

        def rows(name):
            return list(csv.DictReader(io.StringIO(read(name).decode("utf-8"))))

        settings = json.loads(read("run.json"))
        manifest = read("instances.json").strip()
        instances = {i["case_id"]: i for i in json.loads(manifest)}
        results, levels, profile = (rows(name) for name in (
            "results.csv", "levels.csv", "profiles.csv"
        ))

    assert hashlib.sha256(manifest).hexdigest() == settings["manifest_sha256"]
    assert settings["repeats"] == 1 and settings["timeout_seconds"] == 120
    pending = {(case, method) for case in instances for method in METHODS}
    outputs = defaultdict(dict)
    for row in levels:
        key = row["case_id"], row["method"]
        demand = int(row["demand"])
        assert row["repeat"] == "0" and demand not in outputs[key]
        outputs[key][demand] = (row["count"], row["digest"])

    case_times = {case: {} for case in instances}
    signatures = {}
    for row in results:
        case, method = row["case_id"], row["method"]
        pending.remove((case, method))
        assert row["repeat"] == "0" and row["family"] == instances[case]["family"]
        if row["status"] == "ok":
            signature = outputs.pop((case, method))
            assert set(signature) == set(range(1, int(row["max_flow"]) + 1))
            assert signature == signatures.setdefault(case, signature)
            seconds = float(row["enumeration_seconds"])
            assert seconds > 0 and math.isfinite(seconds)
            case_times[case][method] = seconds
        else:
            assert row["status"] == "timeout"
    assert not pending and not outputs

    eligible = [times for times in case_times.values() if times]
    ratios = {method: [t.get(method, math.inf) / min(t.values()) for t in eligible]
              for method in METHODS}
    for row in profile:
        values = ratios[row["method"]]
        assert int(row["denominator"]) == len(values)
        assert math.isclose(float(row["fraction"]),
                            sum(r <= float(row["tau"]) for r in values) / len(values))

    common = [times for times in eligible if len(times) == len(METHODS)]
    print("Completion distribution:", dict(Counter(map(len, case_times.values()))))
    print("Cases by family:", dict(Counter(i["family"] for i in instances.values())))
    print(f"Verified {len(results)} trials, {len(levels)} demand-level records and {len(profile)} profile points.")
    print(f"Best time below 10 ms on {sum(min(t.values()) < .01 for t in common)} common cases.")
    for method in METHODS:
        completed = sum(method in times for times in eligible)
        wins = sum(t[method] == min(t.values()) for t in common)
        scaled = sum(method in t for case, t in case_times.items()
                     if instances[case]["family"] == "random" and case.endswith("scale2"))
        paired = [t[method] / t["zhou2026"] for t in eligible if method in t and "zhou2026" in t]
        print(method, "completed / common wins / scaled completions / paired median",
              completed, wins, scaled, round(median(paired), 3))
    return ratios


def draw(ratios, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with plt.rc_context({"font.size": 10, "pdf.fonttype": 42}):
        fig, ax = plt.subplots(figsize=(5.7, 3.1), layout="constrained")
        for method, (label, color, style) in METHODS.items():
            values = ratios[method]
            counts = Counter(r for r in values if r <= 20)
            xs = sorted(set(counts) | {1, 20})
            ys, total = [], 0
            for x in xs:
                total += counts[x]
                ys.append(total / len(values))
            ax.step(xs, ys, where="post", label=label, color=color, linestyle=style, linewidth=1.75)
        ax.set(xscale="log", xlim=(1, 20), ylim=(0, 1.025),
               xlabel=r"Time ratio $\tau$", ylabel="Fraction of eligible instances")
        ax.set_xticks([1, 2, 5, 10, 20], ["1", "2", "5", "10", "20"])
        ax.minorticks_off()
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=.25)
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.22), ncol=2, frameon=False)
        output.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output, metadata={"CreationDate": None})
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--figure", type=Path, default=Path("figures/dmc_all_demand_profile.pdf"))
    args = parser.parse_args()
    draw(analyze(args.archive), args.figure)


if __name__ == "__main__":
    main()
