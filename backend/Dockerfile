# syntax=docker/dockerfile:1
FROM docker.io/library/python:3.12.16-alpine3.24@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MEDIA_STORAGE_ROOT=/var/lib/aurameme/media \
    CATALOG_STORAGE_ROOT=/var/lib/aurameme/catalog

RUN apk upgrade --no-cache

WORKDIR /opt/aurameme/backend
COPY --chmod=0644 backend/pyproject.toml backend/requirements-ci.txt ./
# Install only runtime dependencies from wheels. Keep packaging tools out of runtime.
RUN --mount=type=cache,target=/root/.cache/pip \
    python -c 'import tomllib; print(*tomllib.load(open("pyproject.toml", "rb"))["project"]["dependencies"], sep="\n")' > /tmp/aurameme-runtime.txt \
    && python -m pip install pip==26.3 \
    && python -m pip install --only-binary=:all: --constraint requirements-ci.txt --requirement /tmp/aurameme-runtime.txt \
    && python -m pip check \
    && python -c 'import ensurepip, shutil; from pathlib import Path; shutil.rmtree(Path(ensurepip.__file__).parent)' \
    && python -m pip uninstall --yes pip \
    && rm /tmp/aurameme-runtime.txt

RUN addgroup -g 10001 aurameme \
    && adduser -D -H -u 10001 -G aurameme aurameme \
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
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--no-access-log", "--timeout-graceful-shutdown", "20"]
