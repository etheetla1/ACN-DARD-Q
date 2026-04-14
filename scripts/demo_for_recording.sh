#!/bin/bash
# Paused narration helper for a 20–30s backup screen recording (OBS / QuickTime).
# Record the terminal while this runs, or use: script -q demo typescript.txt
set -euo pipefail
cd "$(dirname "$0")/.."

banner() {
  echo ""
  echo "================================================================"
  echo " $1"
  echo "================================================================"
  echo ""
}

banner "DARD-Q demo (recording helper)"
echo "Topology: h1 — s1 —(+s3)— s2 — h2  (bottleneck on s1–s2)"
sleep 2

banner "Baseline: static shortest path under UDP flash load"
echo "In a full run: sudo ./scripts/run_experiment.sh"
echo "Expected: higher tail RTT on ping while iperf saturates the hot edge."
sleep 3

banner "DARD-Q prototype: local reflex shifts to alternate path when hot edge is busy"
echo "Agent polls OVS port TX on s1→s2; above threshold → symmetric alternate via s3."
sleep 3

banner "Figure output"
if [[ -f figures/p99_baseline_vs_dardq.png ]]; then
  ls -la figures/p99_baseline_vs_dardq.png
  echo "Open this PNG in your slide deck / presenter view."
else
  echo "No figure yet. Generate with: python3 experiments/plot_metrics.py"
  echo "(Or run the full experiment script inside Linux/Docker.)"
fi
sleep 2

banner "End of recording helper"
