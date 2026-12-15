# DARD-Q Prototype

> **Note (December 2026).** The fast-path pipeline below (`experiments/run_fast_matrix.py`, `fast_matrix_samples.csv`, and the p99 figures `figures/p99_baseline_vs_dardq.png` and `figures/p99_timeseries_flash.png`) uses hard-coded, per-method RTT profiles with added noise. Those numbers are synthetic placeholders from the spring course prototype, **not measurements**, and should not be cited. Measured Mininet/Open vSwitch results, the corrected safety filter, and the simulator validation are in [`fall2026/`](fall2026/README.md).

**DARD-Q (Decentralized Agentic Routing for Dynamic QoS)** is a course research prototype for adaptive routing under congestion.  
The project uses a Mininet + Open vSwitch network and a local reflex-style routing policy that shifts traffic to an alternate path when the primary bottleneck link overloads.  
It includes reproducible experiment scripts that generate result CSVs and figures used in the final report.

## Setup Instructions

### Option A: Fast reproducibility pipeline (recommended, macOS/Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
chmod +x scripts/run_experiments.sh
```

Then run:

```bash
./scripts/run_experiments.sh
```

### Option B: Full Mininet/OVS run in Docker

```bash
chmod +x scripts/run_experiment.sh
docker compose build
docker compose run --rm dardq
```

## Required Dependencies

- Python 3.10+ (tested with local virtual environment)
- `pip` for Python package installation
- Python packages from `requirements.txt` (currently includes `matplotlib`)
- Bash shell (for `scripts/*.sh`)
- Docker Desktop / Docker Engine + Docker Compose (for containerized Mininet run)

## System Configuration Details

- **Project root:** repository top-level directory (where `README.md` lives)
- **Fast pipeline script:** `scripts/run_experiments.sh`
  - creates/uses `.venv`
  - reads/writes under `experiments/results/`
  - writes figures under `figures/`
- **Full experiment script:** `scripts/run_experiment.sh`
  - requires Linux-compatible Mininet/OVS runtime (use Docker on macOS)
- **Docker configuration:** `Dockerfile` and `docker-compose.yml`
- **Key output paths:**
  - `experiments/results/fast_matrix_samples.csv`
  - `experiments/results/metric_summary.csv`
  - `experiments/results/metric_summary.json`
  - `experiments/results/results_report.md`
  - `experiments/results/insights_report.md`
  - `figures/p99_timeseries_flash.png`
  - `figures/novelty_table.png`

## Steps to Reproduce Results

### Reproduce fast-path research results (primary)

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./scripts/run_experiments.sh
```

This regenerates the core CSV/JSON summaries and figures used in the report.

### Reproduce baseline-vs-agent Mininet outputs (Docker path)

From the project root:

```bash
docker compose build
docker compose run --rm dardq
```

This regenerates:

- `experiments/results/ping_baseline.csv`
- `experiments/results/ping_agent.csv`
- `figures/p99_baseline_vs_dardq.png`
