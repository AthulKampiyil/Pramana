#!/usr/bin/env bash
# One-time set-up on the HPC login node (needs internet). Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3}
[ -d .venv ] || $PY -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt -r requirements-gpu.txt

[ -f .env ] || cp .env.example .env
set -a; . ./.env; set +a          # PRAMANA_MODEL_REVISION etc. must reach the download below
mkdir -p logs

echo "== texts"
python -m pipeline.paryaya.sources || echo "!! some texts are missing (see above); run this script again later"
echo "== verse index"
python -m pramana.index build

echo "== AyurParam weights -> models/AyurParam (gated: accept access on the model page and run 'huggingface-cli login' first)"
python - <<'EOF'
import os
from huggingface_hub import snapshot_download
rev = os.environ.get("PRAMANA_MODEL_REVISION") or None
path = snapshot_download(os.environ.get("PRAMANA_MODEL", "bharatgenai/AyurParam"), revision=rev,
                         local_dir="models/AyurParam")
from huggingface_hub import HfApi
info = HfApi().model_info(os.environ.get("PRAMANA_MODEL", "bharatgenai/AyurParam"), revision=rev)
print("downloaded to", path)
open("models/AyurParam/REVISION", "w").write(info.sha + "\n")   # what was actually downloaded
print("PIN THIS in .env -> PRAMANA_MODEL_REVISION=" + info.sha)
EOF

echo "== quick check (mock backend, no GPU needed)"
PRAMANA_LLM=mock python -m pramana.pipeline "Which form of Guḍūcī is used for memory?" | head -20
echo "done. Next: sbatch hpc/build_cache.slurm"
