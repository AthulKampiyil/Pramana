#!/usr/bin/env bash
#SBATCH --job-name=pramana-cache
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=logs/cache-%j.out
## PLACEHOLDERS - edit for your cluster before sbatch: the partition and account names are not known yet
## (IIIT Kottayam HPC: ask the admin). Example:  #SBATCH --partition=gpu   #SBATCH --account=<project>

# Demo answers with AyurParam on the GPU -> data/cache/demo_answers.json
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/..}"
source .venv/bin/activate

export PRAMANA_LLM=local
export PRAMANA_MODEL_PATH=${PRAMANA_MODEL_PATH:-models/AyurParam}
export PRAMANA_VERIFY=llm            # AyurParam yes/no check on top of word overlap (GPU only)
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
nvidia-smi || true

python -m pramana.cache build
python -m pramana.cache show
