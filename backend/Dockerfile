# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MEDIA_STORAGE_ROOT=/var/lib/aurameme/media \
    CATALOG_STORAGE_ROOT=/var/lib/aurameme/catalog

RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/aurameme/backend
COPY --chmod=0644 backend/pyproject.toml backend/requirements-ci.txt ./
# Install only runtime dependencies, constrained by the versions used in CI.
RUN --mount=type=cache,target=/root/.cache/pip \
    python -c 'import tomllib; print(*tomllib.load(open("pyproject.toml", "rb"))["project"]["dependencies"], sep="\n")' > /tmp/aurameme-runtime.txt \
    && python -m pip install pip==26.3 \
    && python -m pip install --constraint requirements-ci.txt --requirement /tmp/aurameme-runtime.txt \
    && python -m pip check \
    && rm /tmp/aurameme-runtime.txt

RUN groupadd --gid 10001 aurameme \
    && useradd --uid 10001 --gid 10001 --no-create-home aurameme \
    && install -d -o aurameme -g aurameme -m 0700 /var/lib/aurameme/media /var/lib/aurameme/catalog \
    && install -d -m 0755 /opt/aurameme/frontend/src/fonts /opt/aurameme/frontend/public/assets/brand

COPY --chmod=u=rwX,go=rX backend/app ./app
COPY --chmod=0644 backend/alembic.ini ./
COPY --chmod=u=rwX,go=rX backend/alembic ./alembic
# Existing PDF and email code reads these public assets from the sibling frontend.
COPY --chmod=0644 frontend/src/fonts/roboto-fonts.js ../frontend/src/fonts/
COPY --chmod=0644 frontend/public/assets/brand/favicon-64.png ../frontend/public/assets/brand/

USER aurameme
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=3).close()"]
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--timeout-graceful-shutdown", "20"]
