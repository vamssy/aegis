FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

COPY pyproject.toml uv.lock README.md ./
COPY apps/engine ./apps/engine
COPY config ./config
COPY prompts ./prompts
COPY db ./db

RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH" \
    AEGIS_CONFIG_DIR=/app/config \
    AEGIS_PROMPTS_DIR=/app/prompts \
    AEGIS_MIGRATIONS_DIR=/app/db

CMD ["aegis", "--help"]
