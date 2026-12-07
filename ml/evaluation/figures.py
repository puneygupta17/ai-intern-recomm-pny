"""Charts for docs/04_evaluation.md, drawn from ml/evaluation/results/results.json.

    python -m evaluation.figures

Palette: the validated reference palette (slot 1 blue #257de0, slot 2 orange #f47230; adjacent CVD ΔE 26.6).
Orange is below 3:1 contrast on white, so every bar carries a direct value label, and the report includes
the same numbers as tables.
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from datagen.reference import REPO_ROOT  # noqa: E402

RESULTS = REPO_ROOT / "ml" / "evaluation" / "results" / "results.json"
FIG_DIR = REPO_ROOT / "docs" / "figures"
BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT_2, GRID, REF = "#191919", "#666666", "#e6e6e6", "#9c9c9c"


def _style(ax, title, xlabel):
    ax.set_title(title, loc="left", fontsize=11, color=TEXT, pad=10)
    ax.set_xlabel(xlabel, fontsize=9, color=TEXT_2)
    ax.tick_params(colors=TEXT_2, labelsize=9, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def models_ndcg(r):
    names = [n for n in r["test"] if not n.startswith("Oracle")]
    vals = [r["test"][n]["mean"]["ndcg10"] for n in names]
    ci = [r["bootstrap"][n]["ndcg10_ci"] for n in names]
    oracle = r["test"]["Oracle (hidden utility)"]["mean"]["ndcg10"]
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=150)
    y = range(len(names))[::-1]
    ax.barh(list(y), vals, height=0.55, color=BLUE, edgecolor="white", linewidth=1.5)
    for yy, v, (lo, hi) in zip(y, vals, ci):
        ax.plot([lo, hi], [yy, yy], color=TEXT, linewidth=1)
        ax.text(hi + 0.004, yy, f"{v:.3f}", va="center", fontsize=8.5, color=TEXT)
    ax.axvline(oracle, color=REF, linestyle="--", linewidth=1)
    ax.text(oracle + 0.003, -0.45, f"oracle ceiling\n{oracle:.3f}", fontsize=8, color=TEXT_2, va="bottom")
    ax.set_yticks(list(y), names)
    ax.set_xlim(0, oracle * 1.18)
    _style(ax, "NDCG@10 on the test split (synthetic data), with 95% bootstrap CI", "NDCG@10")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_models_ndcg.png")
    plt.close(fig)


def ablation(r):
    names = list(r["ablation"])
    vals = [r["ablation"][n]["mean"]["ndcg10"] for n in names]
    base = r["ablation"]["Hybrid (tuned)"]["mean"]["ndcg10"]
    fig, ax = plt.subplots(figsize=(7.2, 2.8), dpi=150)
    y = range(len(names))[::-1]
    ax.barh(list(y), vals, height=0.55, color=BLUE, edgecolor="white", linewidth=1.5)
    for yy, v in zip(y, vals):
        delta = v - base
        label = f"{v:.3f}" + ("" if abs(delta) < 1e-12 else f"  ({delta:+.3f})")
        ax.text(v + 0.003, yy, label, va="center", fontsize=8.5, color=TEXT)
    ax.axvline(base, color=REF, linestyle="--", linewidth=1)
    ax.set_yticks(list(y), names)
    ax.set_xlim(0, max(vals) * 1.35)
    _style(ax, "Ablation: tuned hybrid with one part removed (test NDCG@10)", "NDCG@10")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_ablation.png")
    plt.close(fig)


def cold_warm(r):
    names = [n for n in r["segments_ndcg10"] if not n.startswith(("Oracle", "Random"))]
    cold = [r["segments_ndcg10"][n]["cold"] for n in names]
    warm = [r["segments_ndcg10"][n]["warm"] for n in names]
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=150)
    h = 0.36
    ys = list(range(len(names)))[::-1]
    ax.barh([y + h / 2 + 0.02 for y in ys], warm, height=h, color=BLUE, label="Warm (≥ 5 internships interacted)")
    ax.barh([y - h / 2 - 0.02 for y in ys], cold, height=h, color=ORANGE, label="Cold start (< 5)")
    for y, w, c in zip(ys, warm, cold):
        ax.text(w + 0.003, y + h / 2 + 0.02, f"{w:.3f}", va="center", fontsize=8, color=TEXT)
        ax.text(c + 0.003, y - h / 2 - 0.02, f"{c:.3f}", va="center", fontsize=8, color=TEXT)
    ax.set_yticks(ys, names)
    ax.set_xlim(0, max(warm + cold) * 1.25)
    n_cold = r["dataset"]["test_cold_start_students"]
    n_all = r["dataset"]["test_students"]
    _style(ax, f"NDCG@10 by student segment (cold n={n_cold}, warm n={n_all - n_cold})", "NDCG@10")
    ax.legend(loc="upper right", fontsize=8, frameon=False, labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig_cold_warm.png")
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    r = json.loads(RESULTS.read_text())
    models_ndcg(r)
    ablation(r)
    cold_warm(r)
    print("figures written to", FIG_DIR)


if __name__ == "__main__":
    main()
