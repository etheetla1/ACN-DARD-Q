#!/usr/bin/env python3
"""Generate publication-style plots for fast-path DARD-Q experiments."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _load_matrix(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _load_summary(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _plot_time_series(rows: list[dict[str, str]], out: Path) -> None:
    # Aggregate p99 by time bucket for flash crowd only.
    grouped: dict[tuple[str, float], list[float]] = defaultdict(list)
    for r in rows:
        if r["scenario"] != "flash_crowd":
            continue
        key = (r["method"], float(r["t_s"]))
        grouped[key].append(float(r["rtt_ms"]))

    methods = ("ospf", "ryu", "dardq")
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    for m in methods:
        xs = sorted({t for method, t in grouped.keys() if method == m})
        ys = []
        for t in xs:
            vals = sorted(grouped[(m, t)])
            k = max(0, int(0.99 * (len(vals) - 1)))
            ys.append(vals[k])
        ax.plot(xs, ys, label=m.upper(), linewidth=2)

    ax.set_title("Flash Crowd: p99 RTT over Time")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("p99 RTT (ms)")
    ax.grid(alpha=0.25)
    ax.legend(loc="upper right")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=160)


def _plot_novelty_table(summary_rows: list[dict[str, str]], out: Path) -> None:
    # Create a figure-based table to drop into slides/paper draft.
    headers = ["Scenario", "Method", "p99 RTT (ms)", "Fairness", "Inference (ms)", "Tax Ratio"]
    table_rows = []
    for r in summary_rows:
        table_rows.append(
            [
                r["scenario"],
                r["method"].upper(),
                r["p99_rtt_ms"],
                f'{float(r["jain_fairness"]):.4f}',
                r["mean_inference_ms"],
                r["inference_tax_ratio"],
            ]
        )

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.axis("off")
    tbl = ax.table(cellText=table_rows, colLabels=headers, loc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9)
    tbl.scale(1.0, 1.35)
    ax.set_title("DARD-Q Fast-Path Novelty Table (vs OSPF / Ryu)")
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=170)


def main() -> int:
    parser = argparse.ArgumentParser(description="Plot research outputs from generated matrix/summary")
    parser.add_argument("--matrix", type=Path, default=Path("experiments/results/fast_matrix_samples.csv"))
    parser.add_argument("--summary", type=Path, default=Path("experiments/results/metric_summary.csv"))
    parser.add_argument("--time-series-out", type=Path, default=Path("figures/p99_timeseries_flash.png"))
    parser.add_argument("--table-out", type=Path, default=Path("figures/novelty_table.png"))
    args = parser.parse_args()

    matrix_rows = _load_matrix(args.matrix)
    summary_rows = _load_summary(args.summary)
    _plot_time_series(matrix_rows, args.time_series_out)
    _plot_novelty_table(summary_rows, args.table_out)
    print(f"Wrote {args.time_series_out}")
    print(f"Wrote {args.table_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
