# Publishing the app

## What runs where
| Part | Where | Cost |
|---|---|---|
| Web app (React + FastAPI, `Dockerfile`) | **Render Free** web service (512 MB RAM, 0.1 CPU) | free |
| Demo answers made by AyurParam | built on the HPC GPU, saved in `data/cache/demo_answers.json`, shipped in the image | free |
| Facts (optional) | Neo4j AuraDB Free; without it the app reads the sheet in the image | free |
| Live AI answers (finale only) | the HPC worker (`hpc/worker.slurm`) reached as `PRAMANA_LLM=remote` | free (HPC) |

AyurParam has 2.9 billion parameters (about 6 GB in bf16, 12 GB in float32) and needs a GPU to answer in seconds.
No free web host can run it, so the public app never loads it: it serves the **cached demo answers** and, for any
other question, the **source passages** it finds and its safety checks, clearly marked "Sources only · no AI answer".

Measured in Docker with `-m 512m --cpus 0.1` (10 Dec 2026): peak memory 212 MB, port open in under 1 s, first
start downloads ~70 MB of texts and builds the index in 2–4 minutes, later questions about 5 s.

Hugging Face note: free accounts can no longer create Docker Spaces (CPU quota 0). A Space works with HF PRO
($9/month): `bash deploy/push_space.sh <owner>/<space>` still does that.

## Once (team leader)
1. Build the demo cache on the HPC (`hpc/README.md`), have it reviewed by the BAMS teammate, then commit
   `data/cache/demo_answers.json` (it holds answers only: no texts, no keys).
2. render.com → sign in with GitHub → **New → Blueprint** → this repo. It reads `render.yaml`.
3. In the service's **Environment** tab, optionally add `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` (AuraDB).
   Secrets go in the dashboard only, never in git or chat.
4. **Manual Deploy** → wait for "Live" → open the `*.onrender.com` link. The first start downloads the texts
   (watch **Logs** for `[pramana] ready`).

## Each release
Merge to `main`, then **Manual Deploy → Deploy latest commit** in Render.

Faster wake-ups (optional, team decision): building with `--build-arg BAKE_TEXTS=1` puts the CC BY-NC-SA texts in
the image so a sleeping server wakes without re-downloading them. Render keeps the image private to the service.
In Render, add the environment variable `BAKE_TEXTS=1`: Render passes a service's environment variables to the
Docker build as build arguments (check the build log shows the "verses" line).

## Live AI answers at the finale
Main plan (10 Dec): AyurParam runs live on our 6 GB laptop GPU with `PRAMANA_VOCAB_ON_CPU=1`; see `changes.md`
§4. The HPC worker below is the backup.

On the HPC: `sbatch hpc/worker.slurm`, then from the laptop running the app open the SSH tunnel it prints. Run the
app on that laptop with `PRAMANA_LLM=remote`, `PRAMANA_REMOTE_URL=http://127.0.0.1:8765` and the token from the
worker's token file. If the worker is slow or down, the app falls back to source passages, never a blank error.

## Before the demo
- Open the link a few minutes early: a free server that slept takes about a minute to wake (the page retries).
- `curl https://<app>.onrender.com/api/health` → `"ready": true`.

## Fallback
Run the same image locally: `docker build -t pramana . && docker run --rm -p 7860:7860 pramana` → http://localhost:7860
