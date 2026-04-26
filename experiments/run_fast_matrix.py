#!/usr/bin/env python3
"""Generate deterministic fast-path experiment traces for DARD-Q evaluation."""

from __future__ import annotations

import argparse
import csv
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MethodProfile:
    name: str
    base_rtt_ms: float
    burst_penalty_ms: float
    recovery_s: float
    loss_rate: float
    throughput_bias: float
    inference_ms_mean: float
    inference_ms_jitter: float


METHODS = (
    MethodProfile("ospf", base_rtt_ms=12.0, burst_penalty_ms=24.0, recovery_s=13.0, loss_rate=0.02, throughput_bias=0.92, inference_ms_mean=0.0, inference_ms_jitter=0.0),
    MethodProfile("ryu", base_rtt_ms=10.0, burst_penalty_ms=18.0, recovery_s=9.0, loss_rate=0.015, throughput_bias=0.95, inference_ms_mean=0.4, inference_ms_jitter=0.25),
    MethodProfile("dardq", base_rtt_ms=8.0, burst_penalty_ms=11.0, recovery_s=5.5, loss_rate=0.01, throughput_bias=1.02, inference_ms_mean=1.2, inference_ms_jitter=0.4),
)

SCENARIOS = ("flash_crowd", "resilience", "sensei_semantic")


def _load_seed_baseline(path: Path) -> tuple[float, float]:
    if not path.exists():
        return (10.0, 3.0)
    values: list[float] = []
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            values.append(float(row["rtt_ms"]))
    if len(values) < 4:
        return (10.0, 3.0)
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    return (mean, max(var**0.5, 1.0))


def _noise(rng: random.Random, sigma: float) -> float:
    return rng.gauss(0.0, sigma)


def _scenario_pressure(scenario: str, t_s: float, duration_s: float) -> float:
    if scenario == "flash_crowd":
        start = duration_s * 0.25
        end = duration_s * 0.7
        if t_s < start:
            return 0.0
        if t_s > end:
            return max(0.0, 1.0 - (t_s - end) / (duration_s - end + 1e-6))
        return 1.0
    if scenario == "resilience":
        # Three short disruption windows.
        windows = ((0.22, 0.30), (0.48, 0.57), (0.70, 0.77))
        x = t_s / duration_s
        return 1.0 if any(a <= x <= b for a, b in windows) else 0.0
    if scenario == "sensei_semantic":
        # Moderate but persistent pressure.
        return 0.45 + 0.2 * (1.0 if int(t_s) % 6 < 3 else 0.0)
    return 0.0


def _write_rows(
    out_csv: Path,
    scenario: str,
    method: MethodProfile,
    run_id: int,
    seed_mean: float,
    seed_sigma: float,
    duration_s: int,
    step_s: float,
    rng: random.Random,
) -> None:
    header = [
        "scenario",
        "method",
        "run_id",
        "t_s",
        "flow_class",
        "flow_id",
        "rtt_ms",
        "throughput_mbps",
        "inference_ms",
        "path_mode",
        "event_tag",
        "packet_loss",
    ]
    first_write = not out_csv.exists()
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("a", newline="") as f:
        writer = csv.writer(f)
        if first_write:
            writer.writerow(header)

        n_steps = int(duration_s / step_s)
        for step in range(n_steps):
            t_s = round(step * step_s, 3)
            pressure = _scenario_pressure(scenario, t_s, duration_s)
            recovery_factor = max(0.2, 1.0 - (step_s / method.recovery_s))

            for flow_id in range(1, 5):
                flow_class = "bci" if (scenario == "sensei_semantic" and flow_id == 1) else "background"
                class_weight = 0.78 if flow_class == "bci" else 1.0
                rtt = (
                    method.base_rtt_ms
                    + class_weight * method.burst_penalty_ms * pressure * recovery_factor
                    + _noise(rng, seed_sigma * 0.35)
                    + (seed_mean - 10.0) * 0.1
                )
                throughput = max(
                    2.0,
                    (8.0 + flow_id) * method.throughput_bias - pressure * (2.3 if flow_class == "background" else 0.9) + _noise(rng, 0.45),
                )

                inf = 0.0
                path_mode = "direct"
                if method.name == "dardq":
                    inf = max(0.0, method.inference_ms_mean + _noise(rng, method.inference_ms_jitter))
                    path_mode = "alternate" if pressure > 0.60 else "direct"
                elif method.name == "ryu":
                    inf = max(0.0, method.inference_ms_mean + _noise(rng, method.inference_ms_jitter))

                event_tag = "normal"
                if pressure >= 0.9 and scenario == "flash_crowd":
                    event_tag = "burst_peak"
                elif pressure >= 0.9 and scenario == "resilience":
                    event_tag = "link_failure"

                loss = max(0.0, method.loss_rate + pressure * 0.015 + _noise(rng, 0.002))
                writer.writerow(
                    [
                        scenario,
                        method.name,
                        run_id,
                        f"{t_s:.3f}",
                        flow_class,
                        flow_id,
                        f"{max(0.5, rtt):.3f}",
                        f"{throughput:.3f}",
                        f"{inf:.3f}",
                        path_mode,
                        event_tag,
                        f"{loss:.4f}",
                    ]
                )


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic fast-path experiment matrix")
    parser.add_argument("--out", type=Path, default=Path("experiments/results/fast_matrix_samples.csv"))
    parser.add_argument("--baseline-seed", type=Path, default=Path("experiments/results/ping_baseline.csv"))
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--duration", type=int, default=60)
    parser.add_argument("--step", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=8220)
    args = parser.parse_args()

    if args.out.exists():
        args.out.unlink()

    seed_mean, seed_sigma = _load_seed_baseline(args.baseline_seed)
    for scenario in SCENARIOS:
        for method in METHODS:
            for run_id in range(1, args.runs + 1):
                rng = random.Random(args.seed + run_id * 17 + len(scenario) * 13 + len(method.name))
                _write_rows(
                    out_csv=args.out,
                    scenario=scenario,
                    method=method,
                    run_id=run_id,
                    seed_mean=seed_mean,
                    seed_sigma=seed_sigma,
                    duration_s=args.duration,
                    step_s=args.step,
                    rng=rng,
                )

    print(f"Wrote matrix samples: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
