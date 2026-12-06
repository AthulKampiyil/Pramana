#!/usr/bin/env bash
#SBATCH --job-name=pramana-worker
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=logs/worker-%j.out
## PLACEHOLDERS - edit for your cluster before sbatch: the partition and account names are not known yet
## (IIIT Kottayam HPC: ask the admin). Example:  #SBATCH --partition=gpu   #SBATCH --account=<project>

# AyurParam over HTTP for live sessions. Reach it with an SSH tunnel (hpc/README.md §3).
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/..}"
source .venv/bin/activate

export PRAMANA_LLM=local
export PRAMANA_MODEL_PATH=${PRAMANA_MODEL_PATH:-models/AyurParam}
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
PORT=${PRAMANA_WORKER_PORT:-8765}

# Other cluster users can reach the node, so always require a token.
if [ -z "${PRAMANA_REMOTE_TOKEN:-}" ]; then
  export PRAMANA_REMOTE_TOKEN=$(python -c "import secrets; print(secrets.token_urlsafe(24))")
  echo "PRAMANA_REMOTE_TOKEN for this session (set it on your laptop too): $PRAMANA_REMOTE_TOKEN"
fi
echo "worker node: $(hostname)  port: $PORT"
echo "tunnel from your laptop:  ssh -N -L $PORT:$(hostname):$PORT <user>@<hpc-login-host>"
# 0.0.0.0 inside the cluster so the login node can forward to it; the cluster firewall keeps it private.
python -m pramana.worker --host 0.0.0.0 --port "$PORT" --backend local
