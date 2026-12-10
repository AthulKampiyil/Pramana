# Pramāṇa web app: React frontend (web/) + FastAPI backend (pramana/api.py) in one container.
# Runs on any container host that sets $PORT (Render, Koyeb, a Hugging Face Space) and locally:
#   docker build -t pramana . && docker run --rm -p 7860:7860 pramana
# No model runs here (no torch): the public server shows the cached demo answers and, for other questions, the
# source passages it finds. Live AI answers come from the HPC worker (PRAMANA_LLM=remote). See deploy/README.md.

# ---- 1. build the frontend ------------------------------------------------------------------------------
FROM node:24-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- 2. Python app --------------------------------------------------------------------------------------
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOST=0.0.0.0 \
    PORT=7860 \
    PRAMANA_FETCH_TEXTS=1 \
    PRAMANA_LLM=mock
# Hugging Face Spaces run as uid 1000
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY --chown=user . .
COPY --from=web --chown=user /web/dist web/dist
USER user
# Optional: download the open texts and build the index while building the image (--build-arg BAKE_TEXTS=1), so a
# sleeping free server wakes in seconds instead of re-downloading ~70 MB. The texts are CC BY-NC-SA: only do this
# where the image stays private (Render keeps it private to the service). Default: download at start-up.
ARG BAKE_TEXTS=0
RUN if [ "$BAKE_TEXTS" = "1" ]; then python -c "from pramana.index import get_index; print(len(get_index().docs), 'verses')"; fi
EXPOSE 7860
CMD ["python", "-m", "pramana.api"]
