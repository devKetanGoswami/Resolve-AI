FROM node:22-bookworm-slim AS ui
WORKDIR /ui
COPY web/package*.json ./
RUN npm ci
COPY web/ .
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /usr/local/bin/uv
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
COPY app/model.py app/model.py
RUN python -m app.model
COPY app/ app/
COPY corpus/ corpus/
COPY --from=ui /ui/dist web/dist
RUN useradd -m -u 1000 demo && mkdir data && chown demo data
USER demo
EXPOSE 7860
CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1"]
