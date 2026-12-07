FROM ghcr.io/astral-sh/uv:0.13.13 AS uv_bin

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/tmp/uv-cache \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

COPY --from=uv_bin /uv /uvx /usr/local/bin/

RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --upgrade "pip>=26.2.0" \
    && groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser --home-dir /app --shell /sbin/nologin appuser

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-cache

COPY --chown=appuser:appuser . .

RUN mkdir -p /app/media \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=6 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/', timeout=3)" || exit 1

CMD ["sh", "-c", "uv run --no-sync python manage.py migrate --noinput && exec uv run --no-sync python manage.py runserver 0.0.0.0:8000"]
