FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

COPY --from=ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN apk add --no-cache build-base && \
    uv sync --frozen --no-dev --no-install-project

FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS runtime

ARG APP_VERSION=dev

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_VERSION=${APP_VERSION} \
    VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    DB_PATH=/app/podcasts.db \
    DOWNLOADS_DIR=/app/downloads

WORKDIR /app

RUN rm -rf "$(python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
           "$(python -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')/ensurepip" \
           /usr/local/bin/pip* \
           /sbin/apk /etc/apk /lib/apk /var/cache/apk \
           /root/.cache

COPY --from=builder /app/.venv /app/.venv
COPY app.py audio_validator.py auth.py cleanup_sync.py config.py database.py \
     download_manager.py downloader.py file_watcher.py init_superadmin.py \
     models.py resume_downloads.py rss_generator.py rss_sync.py entrypoint.sh /app/
COPY migrations /app/migrations
COPY static /app/static

RUN addgroup -S -g 10001 app && \
    adduser -S -D -H -u 10001 -G app -h /app -s /sbin/nologin app && \
    mkdir -p /app/downloads && \
    chmod +x /app/entrypoint.sh && \
    chown -R app:app /app

USER app

EXPOSE 3000

ENTRYPOINT ["./entrypoint.sh"]
