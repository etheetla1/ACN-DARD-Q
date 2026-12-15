#!/bin/bash
# Count finished runs on each VM: v2_progress.sh [v3]
d=${1:-v3}; for v in dardq dq2 dq3 dq4 dq5; do limactl shell --workdir / $v -- bash -c "cd ~/dardq-validate; echo \$(hostname) \$(ls $d/*.json 2>/dev/null | wc -l)/\$(wc -l < /tmp/jobs_$d) fails \$(grep -c FAIL $d.log) unit \$(systemctl is-active dq$d)"; done
