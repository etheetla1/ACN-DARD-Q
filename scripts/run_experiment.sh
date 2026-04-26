#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ "$(id -u)" -ne 0 ]]; then
  echo "This script must run as root (Mininet + OVS). Try:"
  echo "  sudo ./scripts/run_experiment.sh"
  echo "  docker compose run --rm dardq"
  exit 1
fi

# Start OVS robustly in containerized environments where systemd services
# may not spawn ovs-vswitchd.
if command -v ovs-ctl >/dev/null 2>&1; then
  ovs-ctl --system-id=random start >/dev/null 2>&1 || true
elif [[ -x /usr/share/openvswitch/scripts/ovs-ctl ]]; then
  /usr/share/openvswitch/scripts/ovs-ctl --system-id=random start >/dev/null 2>&1 || true
fi
service openvswitch-switch start >/dev/null 2>&1 || true

if ! pgrep -x ovs-vswitchd >/dev/null 2>&1; then
  echo "Open vSwitch daemon (ovs-vswitchd) is not running; cannot start Mininet."
  exit 1
fi

ovs-vsctl show >/dev/null 2>&1 || {
  echo "Open vSwitch database is not reachable; start OVS before Mininet."
  exit 1
}

export PYTHONPATH="${PYTHONPATH:-}:$(pwd)"

python3 -m dardq.experiment --mode baseline --duration 35 --out experiments/results/ping_baseline.csv
python3 -m dardq.experiment --mode agent --duration 35 --out experiments/results/ping_agent.csv
python3 experiments/plot_metrics.py --baseline experiments/results/ping_baseline.csv \
  --agent experiments/results/ping_agent.csv --out figures/p99_baseline_vs_dardq.png

echo "Done. Open figures/p99_baseline_vs_dardq.png"
