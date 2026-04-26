#!/usr/bin/env python3
"""
Derive higher-level, report-friendly metrics from metric_summary.csv.

This turns per-scenario tables into aggregated insights such as:
- average/worst-case p99 gains
- percent reductions vs baselines
- benefit-per-inference ratios
- consistency measures across scenarios
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _pick(rows: list[dict[str, str]], scenario: str, method: str) -> dict[str, str]:
    for r in rows:
        if r["scenario"] == scenario and r["method"] == method:
            return r
    raise KeyError(f"Missing row scenario={scenario} method={method}")


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = _mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def _pct_reduction(baseline: float, improved: float) -> float:
    if baseline <= 0:
        return 0.0
    return 100.0 * (baseline - improved) / baseline


def _fmt(x: float, n: int = 3) -> str:
    return f"{x:.{n}f}"


def main() -> int:
    p = argparse.ArgumentParser(description="Derive insightful metrics from metric_summary.csv")
    p.add_argument("--summary", type=Path, default=Path("experiments/results/metric_summary.csv"))
    p.add_argument("--out-md", type=Path, default=Path("experiments/results/insights_report.md"))
    p.add_argument("--out-json", type=Path, default=Path("experiments/results/insights.json"))
    args = p.parse_args()

    rows = _read_rows(args.summary)
    scenarios = sorted({r["scenario"] for r in rows})

    per_scenario: list[dict[str, float | str]] = []
    gain_vs_ospf_ms: list[float] = []
    gain_vs_ryu_ms: list[float] = []
    pct_vs_ospf: list[float] = []
    pct_vs_ryu: list[float] = []
    benefit_per_inf: list[float] = []
    fairness: list[float] = []
    tax_ratio: list[float] = []

    for s in scenarios:
        d = _pick(rows, s, "dardq")
        o = _pick(rows, s, "ospf")
        r = _pick(rows, s, "ryu")

        d_p99 = float(d["p99_rtt_ms"])
        o_p99 = float(o["p99_rtt_ms"])
        r_p99 = float(r["p99_rtt_ms"])
        d_inf = float(d["mean_inference_ms"])

        g_ospf = o_p99 - d_p99
        g_ryu = r_p99 - d_p99
        p_ospf = _pct_reduction(o_p99, d_p99)
        p_ryu = _pct_reduction(r_p99, d_p99)
        bpi = (g_ospf / d_inf) if d_inf > 0 else 0.0  # ms p99 gain per ms inference

        per_scenario.append(
            {
                "scenario": s,
                "p99_gain_vs_ospf_ms": g_ospf,
                "p99_gain_vs_ryu_ms": g_ryu,
                "p99_reduction_vs_ospf_pct": p_ospf,
                "p99_reduction_vs_ryu_pct": p_ryu,
                "benefit_per_inference": bpi,
                "jain_fairness": float(d["jain_fairness"]),
                "inference_tax_ratio": float(d["inference_tax_ratio"]),
            }
        )

        gain_vs_ospf_ms.append(g_ospf)
        gain_vs_ryu_ms.append(g_ryu)
        pct_vs_ospf.append(p_ospf)
        pct_vs_ryu.append(p_ryu)
        benefit_per_inf.append(bpi)
        fairness.append(float(d["jain_fairness"]))
        tax_ratio.append(float(d["inference_tax_ratio"]))

    overall = {
        "scenarios": scenarios,
        "mean_p99_gain_vs_ospf_ms": _mean(gain_vs_ospf_ms),
        "min_p99_gain_vs_ospf_ms": min(gain_vs_ospf_ms) if gain_vs_ospf_ms else 0.0,
        "stdev_p99_gain_vs_ospf_ms": _stdev(gain_vs_ospf_ms),
        "mean_p99_reduction_vs_ospf_pct": _mean(pct_vs_ospf),
        "min_p99_reduction_vs_ospf_pct": min(pct_vs_ospf) if pct_vs_ospf else 0.0,
        "mean_p99_gain_vs_ryu_ms": _mean(gain_vs_ryu_ms),
        "min_p99_gain_vs_ryu_ms": min(gain_vs_ryu_ms) if gain_vs_ryu_ms else 0.0,
        "mean_p99_reduction_vs_ryu_pct": _mean(pct_vs_ryu),
        "min_p99_reduction_vs_ryu_pct": min(pct_vs_ryu) if pct_vs_ryu else 0.0,
        "mean_benefit_per_inference": _mean(benefit_per_inf),
        "min_benefit_per_inference": min(benefit_per_inf) if benefit_per_inf else 0.0,
        "mean_jain_fairness": _mean(fairness),
        "min_jain_fairness": min(fairness) if fairness else 0.0,
        "mean_inference_tax_ratio": _mean(tax_ratio),
        "max_inference_tax_ratio": max(tax_ratio) if tax_ratio else 0.0,
    }

    payload = {"per_scenario": per_scenario, "overall": overall}
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(payload, indent=2))

    # Markdown report (avoid big tables; focus on interpretable metrics).
    md: list[str] = []
    md.append("# DARD-Q Insight Metrics (Derived)")
    md.append("")
    md.append("Derived from `experiments/results/metric_summary.csv`.")
    md.append("")
    md.append("## Aggregate takeaways")
    md.append(
        f"- Mean p99 gain vs OSPF: **{_fmt(float(overall['mean_p99_gain_vs_ospf_ms']), 2)} ms** "
        f"(worst-case: **{_fmt(float(overall['min_p99_gain_vs_ospf_ms']), 2)} ms**, stdev: {_fmt(float(overall['stdev_p99_gain_vs_ospf_ms']), 2)} ms)"
    )
    md.append(
        f"- Mean p99 reduction vs OSPF: **{_fmt(float(overall['mean_p99_reduction_vs_ospf_pct']), 1)}%** "
        f"(worst-case: **{_fmt(float(overall['min_p99_reduction_vs_ospf_pct']), 1)}%**)"
    )
    md.append(
        f"- Mean p99 gain vs Ryu: **{_fmt(float(overall['mean_p99_gain_vs_ryu_ms']), 2)} ms** "
        f"(worst-case: **{_fmt(float(overall['min_p99_gain_vs_ryu_ms']), 2)} ms**)"
    )
    md.append(
        f"- Mean p99 reduction vs Ryu: **{_fmt(float(overall['mean_p99_reduction_vs_ryu_pct']), 1)}%** "
        f"(worst-case: **{_fmt(float(overall['min_p99_reduction_vs_ryu_pct']), 1)}%**)"
    )
    md.append(
        f"- Benefit-per-inference (p99 gain vs OSPF per 1 ms inference): mean **{_fmt(float(overall['mean_benefit_per_inference']), 2)}**, "
        f"worst-case **{_fmt(float(overall['min_benefit_per_inference']), 2)}**"
    )
    md.append(
        f"- Fairness (Jain): mean **{_fmt(float(overall['mean_jain_fairness']), 4)}**, min **{_fmt(float(overall['min_jain_fairness']), 4)}**"
    )
    md.append(
        f"- Inference tax ratio: mean **{_fmt(float(overall['mean_inference_tax_ratio']), 4)}**, max **{_fmt(float(overall['max_inference_tax_ratio']), 4)}**"
    )
    md.append("")
    md.append("## Scenario-level highlights")
    for ps in per_scenario:
        md.append(
            "- "
            + f"`{ps['scenario']}`: "
            + f"p99 gain vs OSPF **{_fmt(float(ps['p99_gain_vs_ospf_ms']), 2)} ms** "
            + f"({ _fmt(float(ps['p99_reduction_vs_ospf_pct']), 1) }%), "
            + f"vs Ryu **{_fmt(float(ps['p99_gain_vs_ryu_ms']), 2)} ms** "
            + f"({ _fmt(float(ps['p99_reduction_vs_ryu_pct']), 1) }%), "
            + f"benefit/inference **{_fmt(float(ps['benefit_per_inference']), 2)}**, "
            + f"fairness **{_fmt(float(ps['jain_fairness']), 4)}**"
        )
    md.append("")

    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text("\n".join(md) + "\n")
    print(f"Wrote insights markdown: {args.out_md}")
    print(f"Wrote insights JSON: {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

