# Running AyurParam on the college HPC

The HPC is our GPU. It does the heavy work in the background; the public link stays on the free Hugging Face
Space, which shows the answers made here (PLAN.md §6).

| Job | Script | Output |
|---|---|---|
| One-time set-up (env + model download) | `bash hpc/setup.sh` | `.venv/`, `models/AyurParam/` |
| Demo answers for the Space | `sbatch hpc/build_cache.slurm` | `data/cache/demo_answers.json` → commit after BAMS review |
| Live GPU for a session (optional) | `sbatch hpc/worker.slurm` + SSH tunnel | `PRAMANA_LLM=remote` on your laptop |

The scripts assume SLURM. If the college uses something else (PBS, plain SSH to a GPU box), the commands inside
the scripts still work: run them by hand on the GPU node.

## 1. Set-up (login node, once)

AyurParam is **gated**: before the first download, the person running it opens
https://huggingface.co/bharatgenai/AyurParam while logged in, fills in BharatGen's access form (access is
granted straight away; BharatGen receives your Hugging Face username and email) and creates a **read** token
(huggingface.co → Settings → Access Tokens). Then, on the HPC: `huggingface-cli login` and paste the token there.
Never put the token in the repo, `.env` files you share, or chat.

```bash
git clone https://github.com/AthulKampiyil/Pramana.git && cd Pramana
bash hpc/setup.sh            # venv, requirements, texts, verse index, model weights into models/AyurParam
```

`setup.sh` needs internet. If compute nodes have **no internet**, that is fine: everything is downloaded on the
login node and the jobs run with `HF_HUB_OFFLINE=1` from `models/AyurParam`.

After the first download, check that the revision it printed is the pinned one in `.env.example`
(`PRAMANA_MODEL_REVISION=b98a2c78ac3c2560c4f88fe5fbb0d95912309d7d`); if it differs, tell the team before using it,
so every run uses the same weights.

## 2. Demo answers

```bash
sbatch hpc/build_cache.slurm           # check: squeue -u $USER ; logs in logs/
```

It runs every question in `data/demo_questions.json` through the full pipeline with AyurParam on the GPU
(verifier in `llm` mode), plus plain AyurParam for the comparison (demo 6), and records the timings.
Copy `data/cache/demo_answers.json` back, let the BAMS lead review it, then commit it. The Space picks it up.

## 3. Live worker (only if the HPC allows long jobs)

```bash
sbatch hpc/worker.slurm                # prints the node name in logs/worker-<id>.out
# on your laptop (keep this window open):
ssh -N -L 8765:<node>:8765 <user>@<hpc-login-host>
# then, on your laptop:
PRAMANA_LLM=remote PRAMANA_REMOTE_URL=http://127.0.0.1:8765 python -m pramana.api   # web app at http://localhost:8000
```

The worker listens only inside the cluster; the SSH tunnel is the only way in. Set the same
`PRAMANA_REMOTE_TOKEN` on both sides for an extra check.

## Edit for your cluster

The `#SBATCH` partition and account lines in `build_cache.slurm` and `worker.slurm` are **placeholders**: they are
commented out because the names for this cluster are not known yet. So far the IIIT Kottayam HPC has been used through
its browser portal, running the commands directly instead of `sbatch`.
In the `#SBATCH` lines: partition name, GPU request (`--gres=gpu:1`), time limit, account. Ask the HPC admin
(PLAN.md §6 lists the questions).
