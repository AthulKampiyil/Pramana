# Pramāṇa web app: React frontend (web/) + FastAPI backend (pramana/api.py) in one container.
# Used by the Hugging Face Space (sdk: docker, port 7860) and for local runs:
#   docker build -t pramana . && docker run --rm -p 7860:7860 -e PRAMANA_LLM=mock pramana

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
    PRAMANA_FETCH_TEXTS=1
# Hugging Face Spaces run as uid 1000
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY --chown=user . .
COPY --from=web --chown=user /web/dist web/dist
USER user
EXPOSE 7860
# texts are downloaded and the index is built on the first request that needs them (never baked into the image)
CMD ["python", "-m", "pramana.api"]
