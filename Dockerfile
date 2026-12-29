FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    DB_PATH=/app/podcasts.db \
    DOWNLOADS_DIR=/app/downloads

WORKDIR /app

RUN python -m pip uninstall -y pip && \
    rm -rf /root/.cache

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
