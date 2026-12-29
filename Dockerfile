FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7 AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    DB_PATH=/app/podcasts.db \
    DOWNLOADS_DIR=/app/downloads

WORKDIR /app

RUN rm -rf /usr/local/lib/python3.13/site-packages/* \
           /usr/local/bin/pip* \
           /usr/lib/apt /var/lib/apt /var/cache/apt \
           /usr/bin/apt* /usr/bin/dpkg* /usr/sbin/dpkg* \
           /root/.cache

COPY --from=builder /app/.venv /app/.venv
COPY app.py audio_validator.py auth.py cleanup_sync.py config.py database.py \
     download_manager.py downloader.py file_watcher.py init_superadmin.py \
     models.py resume_downloads.py rss_generator.py rss_sync.py entrypoint.sh /app/
COPY migrations /app/migrations
COPY static /app/static

RUN groupadd --system --gid 10001 app && \
    useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app && \
    mkdir -p /app/downloads && \
    chmod +x /app/entrypoint.sh && \
    chown -R app:app /app

USER app

EXPOSE 3000

ENTRYPOINT ["./entrypoint.sh"]
