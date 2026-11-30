"""Generate the conceptual figures and verify the worked example."""

import csv
from itertools import product
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "figures"
plt.rcParams.update({"font.size": 10, "pdf.fonttype": 42})
BLUE = "#245886"
ORANGE = "#9a4921"


def save(fig, name):
    fig.savefig(FIGURES / (name + ".pdf"), bbox_inches="tight", pad_inches=.08,
                metadata={"CreationDate": None})
    plt.close(fig)


def taxonomy():
    with (ROOT / "supplement" / "taxonomy.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    scopes = ["Fixed demand", "All levels", "Model extensions"]
    fields = ["construction", "verification", "duplicates", "cross_level"]
    matrix = np.array([
        [sum(int(r[field]) for r in rows if r["scope"] == scope) for field in fields]
        for scope in scopes
    ])
    fig, ax = plt.subplots(figsize=(6.3, 1.85))
    ax.imshow(matrix, cmap="Blues", vmin=0, vmax=matrix.max(), aspect="auto")
    ax.set_xticks(range(4), ["Candidate\ngeneration", "Maximality\nverification",
                            "Duplicate\nhandling", "Cross-level\nreuse"])
    ax.xaxis.tick_top()
    ax.set_yticks(range(3), [
        f"{scope} ({sum(r['scope'] == scope for r in rows)})" for scope in scopes
    ])
    ax.set_xticks(np.arange(-.5, 4, 1), minor=True)
    ax.set_yticks(np.arange(-.5, 3, 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0, pad=6)
    for i, j in np.ndindex(matrix.shape):
        value = matrix[i, j]
        ax.text(j, i, str(value) if value else "–", ha="center", va="center",
                color="white" if value > .55 * matrix.max() else "#172e40")
    for spine in ax.spines.values():
        spine.set_visible(False)
    save(fig, "dmc_taxonomy")
    print("Taxonomy:", len(rows), matrix.tolist())


def timeline():
    milestones = [
        ("1993", "Generate cut vectors\nfrom binary cutsets"),
        ("2001–2002", "Tighten candidates\nand verification"),
        ("2014–2022", "Use vector identity,\ncapacity groups\nand supports"),
        ("2019", "Reuse vectors by\nupward addition"),
        ("2026", "Refine addition and\nintroduce subtraction"),
    ]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.7, 2.45), gridspec_kw={"height_ratios": [1, 1]})
    for ax, label, events, color in [
        (ax1, "Fixed demand", milestones[:3], BLUE),
        (ax2, "All levels", milestones[3:], ORANGE),
    ]:
        ax.set(xlim=(-.12, 3.05), ylim=(-.5, .49))
        ax.axis("off")
        ax.text(-.10, .37, label, weight="bold", color=color, va="center")
        sites = [1, 1.8, 2.6] if len(events) == 3 else [1.8, 2.6]
        ax.add_patch(FancyArrowPatch((sites[0] - .20, .14), (2.98, .14),
                                    arrowstyle="-|>", mutation_scale=9, color=color))
        for x, (year, detail) in zip(sites, events):
            ax.plot(x, .14, "o", ms=5, color=color)
            ax.text(x, .26, year, ha="center", va="bottom", weight="bold", fontsize=9)
            ax.text(x, .02, detail, ha="center", va="top", fontsize=8.5, linespacing=1.05)
    fig.subplots_adjust(hspace=.04)
    save(fig, "dmc_milestones")


def worked_network():
    maxima = (3, 3, 3, 2)
    cuts = list(product((0, 1), (2, 3)))
    states = list(product(*(range(w + 1) for w in maxima)))

    def flow(x):
        return min(x[:2]) + min(x[2:])

    def generators(x):
        return [
            cut for cut in cuts
            if sum(x[i] for i in cut) == 4
            and all(x[i] == maxima[i] for i in range(4) if i not in cut)
        ]

    failure = [x for x in states if flow(x) < 5]
    boundary = {x for x in failure if not any(
        x != y and all(a <= b for a, b in zip(x, y)) for y in failure
    )}
    assert boundary == {(2, 3, 3, 2), (3, 2, 3, 2), (3, 3, 1, 2), (3, 3, 3, 1)}
    assert sum(len(generators(x)) for x in states) == 10
    assert len(generators((3, 3, 3, 1))) == 2
    assert generators((2, 3, 2, 2)) and (2, 3, 2, 2) not in boundary

    fig, ax = plt.subplots(figsize=(4.7, 1.65))
    ax.set(xlim=(-.22, 2.22), ylim=(-.57, .57), aspect="equal")
    ax.axis("off")
    positions = {"s": (0, 0), "u": (1, .40), "v": (1, -.40), "t": (2, 0)}
    for i, (a, b) in enumerate((("s", "u"), ("u", "t"), ("s", "v"), ("v", "t"))):
        color = (BLUE, ORANGE)[i >= 2]
        ax.add_patch(FancyArrowPatch(positions[a], positions[b], arrowstyle="-|>",
                                    shrinkA=11, shrinkB=11, color=color,
                                    linewidth=1.5, mutation_scale=12))
        x, y = ((p + q) / 2 for p, q in zip(positions[a], positions[b]))
        ax.text(x, y + (.11 if i < 2 else -.11), f"$e_{{{i + 1}}}$  ({maxima[i]})",
                ha="center", va="center", color=color)
    for name, position in positions.items():
        ax.add_patch(Circle(position, .080, fc="white", ec="#253846", lw=1.1))
        ax.text(*position, f"${name}$", ha="center", va="center")
    save(fig, "dmc_worked_network")


if __name__ == "__main__":
    FIGURES.mkdir(exist_ok=True)
    taxonomy()
    timeline()
    worked_network()
