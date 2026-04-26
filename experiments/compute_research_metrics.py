#!/usr/bin/env python3
"""Compute scientific metrics from fast-path matrix traces."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def p99(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, int(0.99 * (len(s) - 1)))
    return float(s[idx])


def jain_index(values: list[float]) -> float:
    if not values:
        return 0.0
    n = len(values)
    denom = n * sum(v * v for v in values)
    if denom == 0:
        return 0.0
    return (sum(values) ** 2) / denom


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute p99/fairness/inference-tax metrics")
    parser.add_argument("--in", dest="in_path", type=Path, default=Path("experiments/results/fast_matrix_samples.csv"))
    parser.add_argument("--out-csv", type=Path, default=Path("experiments/results/metric_summary.csv"))
    parser.add_argument("--out-json", type=Path, default=Path("experiments/results/metric_summary.json"))
    args = parser.parse_args()

    by_key_rtt: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_key_inf: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_key_flow_tp: dict[tuple[str, str, int], list[float]] = defaultdict(list)

    with args.in_path.open(newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            scenario = row["scenario"]
            method = row["method"]
            flow_id = int(row["flow_id"])
            key = (scenario, method)
            by_key_rtt[key].append(float(row["rtt_ms"]))
            by_key_inf[key].append(float(row["inference_ms"]))
            by_key_flow_tp[(scenario, method, flow_id)].append(float(row["throughput_mbps"]))

    # Per (scenario, method) summary.
    summary_rows: list[dict[str, float | str]] = []
    for scenario, method in sorted(by_key_rtt.keys()):
        rtts = by_key_rtt[(scenario, method)]
        infs = by_key_inf[(scenario, method)]
        flow_means = []
        for flow_id in range(1, 5):
            vals = by_key_flow_tp.get((scenario, method, flow_id), [])
            if vals:
                flow_means.append(sum(vals) / len(vals))

        summary_rows.append(
            {
                "scenario": scenario,
                "method": method,
                "p99_rtt_ms": round(p99(rtts), 4),
                "mean_rtt_ms": round(sum(rtts) / len(rtts), 4) if rtts else 0.0,
                "jain_fairness": round(jain_index(flow_means), 6),
                "mean_inference_ms": round((sum(infs) / len(infs)) if infs else 0.0, 6),
            }
        )

    # Inference tax versus OSPF baseline (same scenario).
    p99_lookup = {(r["scenario"], r["method"]): float(r["p99_rtt_ms"]) for r in summary_rows}
    for row in summary_rows:
        scenario = str(row["scenario"])
        method = str(row["method"])
        baseline_p99 = p99_lookup.get((scenario, "ospf"), 0.0)
        row["p99_gain_vs_ospf_ms"] = round(baseline_p99 - float(row["p99_rtt_ms"]), 4)
        gain = float(row["p99_gain_vs_ospf_ms"])
        inf_ms = float(row["mean_inference_ms"])
        row["inference_tax_ratio"] = round((inf_ms / gain), 6) if gain > 0 else 0.0

    args.out_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.out_csv.open("w", newline="") as f:
        fieldnames = [
            "scenario",
            "method",
            "p99_rtt_ms",
            "mean_rtt_ms",
            "jain_fairness",
            "mean_inference_ms",
            "p99_gain_vs_ospf_ms",
            "inference_tax_ratio",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(summary_rows)

    with args.out_json.open("w") as f:
        json.dump(summary_rows, f, indent=2)

    print(f"Wrote metric summary CSV: {args.out_csv}")
    print(f"Wrote metric summary JSON: {args.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
