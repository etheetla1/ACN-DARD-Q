# DARD-Q prototype

**DARD-Q** (Decentralized Agentic Routing for Dynamic QoS) is a course research prototype: a small **Mininet** network with **Open vSwitch**, **UDP flash traffic**, and a **reflex-style agent** that moves traffic to an alternate path when the bottleneck link is overloaded. This repo also includes **Marp slides**, a **results chart** script, and **Docker** support so you can run the full experiment on a Mac.

---

## What is already implemented (in this repo)

| Piece | What it does |
|--------|----------------|
| **[`dardq/topo.py`](dardq/topo.py)** | Diamond topology: `h1–s1–s2–h2` plus switch `s3`; **lower bandwidth on `s1–s2`** so it becomes the bottleneck. |
| **[`dardq/routing.py`](dardq/routing.py)** | Installs **OpenFlow 13** rules for two modes: **direct** path (`s1→s2`) vs **alternate** path (`s1→s3→s2`), symmetric for ping replies. |
| **[`dardq/ovs_utils.py`](dardq/ovs_utils.py)** | Helpers to talk to OVS (`ovs-ofctl`): add/delete flows, read **port TX/RX bytes** for the agent. |
| **[`dardq/agent.py`](dardq/agent.py)** | **Heuristic “reflex” agent**: watches TX rate on the hot `s1→s2` port; above a threshold → switch to alternate path (with cooldown / hysteresis). Stand-in for full RL + safety wrapper. |
| **[`dardq/experiment.py`](dardq/experiment.py)** | Runs **Mininet**, starts **iperf3** (UDP) to stress the network, logs **ping RTT** to CSV. Modes: **`baseline`** (always direct) vs **`agent`** (reflex policy). |
| **[`experiments/plot_metrics.py`](experiments/plot_metrics.py)** | Reads **`ping_baseline.csv`** and **`ping_agent.csv`**, computes **p99 RTT**, saves **`figures/p99_baseline_vs_dardq.png`**. If those CSVs are missing, it generates **illustrative** sample data so the chart still builds. |
| **[`slides/dardq_slides.md`](slides/dardq_slides.md)** | **10 Marp slides** (motivation, problem, approach, architecture, novelty table, evaluation, results, insights, future work, demo notes). |
| **[`scripts/run_experiment.sh`](scripts/run_experiment.sh)** | **Linux / Docker (root):** runs baseline experiment → agent experiment → regenerates the PNG from real CSVs. |
| **[`scripts/run_experiments.sh`](scripts/run_experiments.sh)** | **Fast path (Mac-friendly):** generates a full evaluation matrix (Flash Crowd, Resilience, SENSEI) across OSPF/Ryu/DARD-Q, computes p99/fairness/inference-tax, and renders research figures. |
| **[`scripts/demo_for_recording.sh`](scripts/demo_for_recording.sh)** | **Paced terminal script** (~20–30 s) for narrating or screen-recording a backup demo. |
| **[`Dockerfile`](Dockerfile)** + **[`docker-compose.yml`](docker-compose.yml)** | Ubuntu image with Mininet, OVS, iperf3; **`docker compose run`** executes the full experiment script. |
| **[`requirements.txt`](requirements.txt)** | Python dependency for plotting: **matplotlib**. |

**Not in scope yet (future work for the full course project):** full RL training, Ryu/POX centralized baseline, OSPF/FRR baseline, neighbor “whispering” beyond this topology, production-grade safety proofs.

---

## What you need to do (checklist)

Use this as your personal task list before the presentation.

1. **Open a Terminal** on your computer (on Mac: Spotlight → type `Terminal` → Enter).
2. **Go to the project folder** (see Step 1 in the commands below). Adjust the path if your project is not on the Desktop.
3. **Generate or refresh the chart** (Path A). You need **`figures/p99_baseline_vs_dardq.png`** for the slides.
4. **Optional but recommended:** run the **real Mininet experiment** (Path B on Mac with Docker, or Path C on Linux) so the CSVs and chart reflect **measured** runs, not only illustrative data.
5. **Export slides to PDF** (Path D) if you want to present from a PDF.
6. **Optional:** record a **short backup video** (Path E) in case live demo fails.

---

## Step-by-step: Path A — Chart only (works on Mac, Windows, or Linux)

This does **not** run Mininet. It only needs **Python 3**.

### Step 1 — Open Terminal and enter the project directory

```bash
cd /Users/east/Desktop/ACN-DARD-Q
```

If your folder lives somewhere else, replace that path. Check you are in the right place:

```bash
pwd
ls
```

You should see folders like `dardq`, `slides`, `experiments`, and files like `README.md`.

### Step 2 — Create a virtual environment (one-time per machine)

```bash
python3 -m venv .venv
```

### Step 3 — Activate the virtual environment (do this every new Terminal session)

**macOS / Linux:**

```bash
source .venv/bin/activate
```

**Windows (Command Prompt):**

```cmd
.venv\Scripts\activate.bat
```

**Windows (PowerShell):**

```powershell
.venv\Scripts\Activate.ps1
```

Your prompt may show `(.venv)` when it is active.

### Step 4 — Install Python dependencies

```bash
pip install -r requirements.txt
```

### Step 5 — Build the chart

```bash
python experiments/plot_metrics.py
```

**Output file:** `figures/p99_baseline_vs_dardq.png`

- If **`experiments/results/ping_baseline.csv`** and **`ping_agent.csv`** already exist (from a real run), the chart uses them.
- If either file is missing, the script creates **sample** CSVs and still writes the PNG (good for layout; label as preliminary in your talk if you did not run Path B/C).

### Step 6 — Deactivate the virtual environment (optional)

```bash
deactivate
```

---

## Step-by-step: Path A2 — Fast research matrix (Mac-friendly)

Use this if you want end-to-end metrics and plots now, without relying on Mininet kernel OVS support on macOS Docker.

### Step 1 — Open Terminal and enter project

```bash
cd /Users/east/Desktop/ACN-DARD-Q
```

### Step 2 — Make script executable (one-time)

```bash
chmod +x scripts/run_experiments.sh
```

### Step 3 — Run full fast-path pipeline

```bash
./scripts/run_experiments.sh
```

### Outputs

- `experiments/results/fast_matrix_samples.csv` (scenario x method traces)
- `experiments/results/metric_summary.csv` (p99 RTT, Jain fairness, inference tax ratio)
- `experiments/results/metric_summary.json` (same summary in JSON)
- `figures/p99_timeseries_flash.png` (time-series p99 spikes)
- `figures/novelty_table.png` (comparison table figure for slides/paper)

---

## Step-by-step: Path B — Full experiment on a Mac (Docker)

Mininet needs **Linux**. On a Mac, use **Docker Desktop**.

### Prerequisites

1. Install **Docker Desktop** from [https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/) and **start** it (menu bar icon should show Docker is running).

### Step 1 — Terminal: go to the project

```bash
cd /Users/east/Desktop/ACN-DARD-Q
```

### Step 2 — Make scripts executable (one-time)

```bash
chmod +x scripts/run_experiment.sh scripts/demo_for_recording.sh
```

### Step 3 — Build the image (first time or after Dockerfile changes)

```bash
docker compose build
```

### Step 4 — Run baseline + agent experiments and rebuild the chart inside the container

```bash
docker compose run --rm dardq
```

This writes **`experiments/results/ping_baseline.csv`** and **`ping_agent.csv`** on your Mac (folder is mounted from the host) and runs **`plot_metrics.py`** to update **`figures/p99_baseline_vs_dardq.png`**.

### Step 5 — (On the host) regenerate the chart with your venv if you prefer

After Docker finishes, you can still run Path A Step 3–5 so the PNG is produced with your local Python; the CSVs should already be there.

---

## Step-by-step: Path C — Full experiment on native Linux

On Ubuntu/Debian-style Linux with Mininet and OVS installed (or use the same Docker image on Linux).

### Step 1 — Terminal: go to the project

```bash
cd /path/to/ACN-DARD-Q
```

### Step 2 — Make scripts executable

```bash
chmod +x scripts/run_experiment.sh scripts/demo_for_recording.sh
```

### Step 3 — Run as root (Mininet requirement)

```bash
sudo ./scripts/run_experiment.sh
```

If Open vSwitch is not running, start it first (example on systemd):

```bash
sudo systemctl start openvswitch-switch
```

---

## Step-by-step: Path D — Export slides to PDF (Marp)

### Prerequisites

- **Node.js** (LTS) from [https://nodejs.org](https://nodejs.org) so `npx` works.

### Commands

```bash
cd /Users/east/Desktop/ACN-DARD-Q
npx @marp-team/marp-cli@latest slides/dardq_slides.md --pdf slides/dardq_slides.pdf
```

Open **`slides/dardq_slides.pdf`** for presenting.

---

## Step-by-step: Path E — Backup demo recording (~20–30 seconds)

1. Terminal:

```bash
cd /Users/east/Desktop/ACN-DARD-Q
chmod +x scripts/demo_for_recording.sh
./scripts/demo_for_recording.sh
```

2. **macOS:** QuickTime Player → **File** → **New Screen Recording** → record the Terminal window.

3. **Any OS:** Use [OBS Studio](https://obsproject.com/) to capture the window.

For a stronger clip, screen-record while **`docker compose run --rm dardq`** runs so viewers see live Mininet output.

---

## Manual experiment (single run, Linux root or Docker shell)

Baseline only (example):

```bash
sudo env PYTHONPATH=/path/to/ACN-DARD-Q python3 -m dardq.experiment --mode baseline --duration 35 --out experiments/results/ping_baseline.csv
```

Agent:

```bash
sudo env PYTHONPATH=/path/to/ACN-DARD-Q python3 -m dardq.experiment --mode agent --duration 35 --out experiments/results/ping_agent.csv
```

Then plot:

```bash
python experiments/plot_metrics.py --baseline experiments/results/ping_baseline.csv --agent experiments/results/ping_agent.csv --out figures/p99_baseline_vs_dardq.png
```

(Use `sudo` only where Mininet requires it; inside Docker the provided script already runs as root.)

---

## Troubleshooting

| Problem | What to try |
|--------|-------------|
| `python3: command not found` | Install Python 3 from [python.org](https://www.python.org/downloads/) or your package manager. |
| `pip` / “externally managed environment” (PEP 668) | Always use Path A: create **`.venv`**, **activate** it, then **`pip install -r requirements.txt`**. |
| `docker: command not found` | Install and **launch** Docker Desktop; wait until it is fully started. |
| `Permission denied` on `*.sh` | Run **`chmod +x scripts/run_experiment.sh scripts/demo_for_recording.sh`**. |
| Mininet errors on macOS without Docker | Expected: use **Path B (Docker)** or a **Linux VM**. |
| Chart looks “fake” | You only ran Path A without CSVs; run **Path B or C** to produce real **`experiments/results/*.csv`**, then run **`plot_metrics.py`** again. |

---

## Repository layout

```text
ACN-DARD-Q/
├── README.md                 ← this file
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── dardq/                    ← Python package (topology, routing, agent, experiment)
├── experiments/
│   ├── plot_metrics.py
│   └── results/              ← ping CSVs (may be gitignored except .gitkeep)
├── figures/                  ← p99_baseline_vs_dardq.png
├── scripts/
│   ├── run_experiment.sh
│   └── demo_for_recording.sh
└── slides/
    └── dardq_slides.md       ← Marp source
```

---

## License / course use

Built for **CSC 8220 – Advanced Computer Networks** (DARD-Q ERP). Adapt attribution and references to match your course policy.

---

## Final Submission Guide (Course Checklist)

Prepare **one `.zip` file** that includes:

1. **Final Report** (`report/final_report.pdf` or equivalent)
2. **All code files** (the full repository source)
3. **README file** (this file)
4. **Project results** (CSV logs, JSON summaries, figures, and any generated tables)

Only one team member needs to submit the final zip.

### Recommended folder structure for submission

```text
submission/
├── final_report.pdf
├── README.md
├── code/                      # full project source
├── results/
│   ├── fast_matrix_samples.csv
│   ├── metric_summary.csv
│   ├── metric_summary.json
│   ├── results_report.md
│   ├── results_slides.md
│   ├── p99_timeseries_flash.png
│   ├── novelty_table.png
│   └── p99_baseline_vs_dardq.png
└── slides/
    └── dardq_slides.pdf
```

### Report requirements (what to include in final report)

Your report should clearly contain these sections:

- **Problem Definition**: what networking problem DARD-Q addresses and why it matters.
- **Proposed Approach**: architecture, methods, and system design choices.
- **Technical Novelty**: what is new vs prior work (with citations).
- **Evaluation and Results**: experiment setup, metrics, and key outcomes.
- **Insights and Analysis**: interpretation of results, including unexpected/negative outcomes.
- **Changes from Proposal**: scope or method changes and why they were made.
- **Collaboration and Contributions**: explicit contribution split by team member.
- **Use of AI Tools**: exactly how AI was used (coding, analysis, writing, etc.).

### Reproducibility requirements

Your code should be:

1. **Available**: included in the submission.
2. **Complete**: all scripts/configs required to run experiments are present.
3. **Executable**: instructions and commands are clear.
4. **Reproducible**: same commands produce the same outputs.

Use these commands before packaging:

```bash
cd /Users/east/Desktop/ACN-DARD-Q
./scripts/run_experiments.sh
```

This regenerates the fast-path matrix, metrics, figures, and markdown reports in `experiments/results/` and `figures/`.

### Optional: create the zip from terminal

```bash
cd /Users/east/Desktop
zip -r ACN-DARD-Q-submission.zip ACN-DARD-Q
```
