#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ "$(id -u)" -ne 0 ]]; then
  echo "This script must run as root (Mininet + OVS). Try:"
  echo "  sudo ./scripts/run_experiment.sh"
  echo "  docker compose run --rm dardq"
  exit 1
fi

service openvswitch-switch start >/dev/null 2>&1 || true
ovs-vsctl show >/dev/null 2>&1 || {
  echo "Open vSwitch is not running; start it before Mininet."
  exit 1
}

export PYTHONPATH="${PYTHONPATH:-}:$(pwd)"

python3 -m dardq.experiment --mode baseline --duration 35 --out experiments/results/ping_baseline.csv
python3 -m dardq.experiment --mode agent --duration 35 --out experiments/results/ping_agent.csv
python3 experiments/plot_metrics.py --baseline experiments/results/ping_baseline.csv \
  --agent experiments/results/ping_agent.csv --out figures/p99_baseline_vs_dardq.png

echo "Done. Open figures/p99_baseline_vs_dardq.png"
