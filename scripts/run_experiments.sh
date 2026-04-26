#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")/.."
export MPLCONFIGDIR="$(pwd)/.mpl-cache"

if [[ ! -x ".venv/bin/python" ]]; then
  echo "Creating local virtual environment (.venv)..."
  python3 -m venv .venv
fi

echo "Installing/updating Python dependencies..."
.venv/bin/pip install -r requirements.txt >/dev/null

echo "Running fast experiment matrix generation..."
.venv/bin/python experiments/run_fast_matrix.py \
  --out experiments/results/fast_matrix_samples.csv \
  --runs 8 \
  --duration 60

echo "Computing research metrics..."
.venv/bin/python experiments/compute_research_metrics.py \
  --in experiments/results/fast_matrix_samples.csv \
  --out-csv experiments/results/metric_summary.csv \
  --out-json experiments/results/metric_summary.json

echo "Rendering publication-style figures..."
.venv/bin/python experiments/plot_research_outputs.py \
  --matrix experiments/results/fast_matrix_samples.csv \
  --summary experiments/results/metric_summary.csv \
  --time-series-out figures/p99_timeseries_flash.png \
  --table-out figures/novelty_table.png

echo "Generating paper-ready markdown report..."
.venv/bin/python experiments/generate_results_report.py \
  --summary experiments/results/metric_summary.csv \
  --style paper \
  --out experiments/results/results_report.md

echo "Deriving higher-level insight metrics..."
.venv/bin/python experiments/derive_insights.py \
  --summary experiments/results/metric_summary.csv \
  --out-md experiments/results/insights_report.md \
  --out-json experiments/results/insights.json

echo
echo "Done."
echo "Generated:"
echo "  - experiments/results/fast_matrix_samples.csv"
echo "  - experiments/results/metric_summary.csv"
echo "  - experiments/results/metric_summary.json"
echo "  - figures/p99_timeseries_flash.png"
echo "  - figures/novelty_table.png"
echo "  - experiments/results/results_report.md"
echo "  - experiments/results/insights_report.md"
echo "  - experiments/results/insights.json"
