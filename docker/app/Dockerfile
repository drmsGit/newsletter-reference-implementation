# The app image (task-347.3, Own Install final design pass).
#
# Build from the repository root:  docker build -f docker/app/Dockerfile .
# The image is public; .dockerignore is an allow-list that keeps secrets,
# local environments and data out of it.
#
# Base images are pinned by digest, as CI pins its actions and images.

# --- the manager client --------------------------------------------------------
FROM node:24-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS client
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# The build reads ../product.json for the product's name.
COPY product.json /src/product.json
RUN npm run build

# --- the app ----------------------------------------------------------------------
FROM python:3.14-slim@sha256:03d49e06b761277805c529646a538515c22d7b1e2240fc62b704b0e027a2ae2e

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    ASSETS_DIR=/data/assets

COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --require-hashes -r /tmp/requirements.txt && rm /tmp/requirements.txt

# The app finds its files relative to its own source (frontend/dist,
# product.json, storage/, backend/scripts for the migrations), so the
# repository's layout is kept under /app.
WORKDIR /app
COPY product.json ./
COPY storage/ ./storage/
COPY backend/ ./backend/
COPY --from=client /src/frontend/dist ./frontend/dist
COPY docker/app/entrypoint.sh /usr/local/bin/entrypoint.sh

RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /data/assets \
    && chown app /data/assets \
    && chmod 0755 /usr/local/bin/entrypoint.sh

USER app
# The Jinja templates are found as app/templates relative to this directory.
WORKDIR /app/backend
EXPOSE 8000

HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
# One process, as the deployment page says: the platform has no scheduler of
# its own, and startup work runs at import in every process. The send workers
# run from this image too, with `python -m app.send_worker` (ADR-213).
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
