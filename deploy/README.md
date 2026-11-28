# Publishing the app (Hugging Face Space, free CPU)

The Space is the **public app link** for Phase 2. It shows the demo answers made on the HPC GPU
(`data/cache/demo_answers.json`) and answers other questions live (slow on CPU).

## Once (team leader)
1. huggingface.co → New Space → SDK **Streamlit**, hardware **CPU basic (free)**, public.
2. Space → Settings → **Variables and secrets**:

   | Name | Kind | Value |
   |---|---|---|
   | `PRAMANA_FETCH_TEXTS` | variable | `1` (download the open texts and build the index at start-up) |
   | `PRAMANA_LLM` | variable | `mock` until the cache is built; then `local` (slow live answers) or `remote` |
   | `PRAMANA_REMOTE_URL`, `PRAMANA_REMOTE_TOKEN` | secret | only for a live GPU worker |
   | `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | secret | AuraDB; leave out to read facts from the sheet |

   Secrets are entered in the Space settings only, never in git or in chat.
3. On your machine: `pip install huggingface_hub` and `huggingface-cli login` (token with write access).

## Each release
```bash
bash deploy/push_space.sh <owner>/<space-name>
```
It copies the current commit (not your working files, not `.env`, not `data/sources/`) and adds the Space header
(`deploy/space_header.yml`). Check the Space's **Logs** tab: the first start downloads the texts (~60 MB) and
builds the index (about a minute).

## With `PRAMANA_LLM=local` on the Space
Add `requirements-gpu.txt`'s `torch`, `transformers`, `accelerate` to the Space's requirements (CPU torch).
AyurParam (2.9B) fits in 16 GB RAM in float32 only just; expect minutes per live answer. The demo questions
always come from the cache, so they stay instant.
