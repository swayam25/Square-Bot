FROM node:24-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS fonts
ENV PNPM_HOME=/pnpm \
    PATH=/pnpm:$PATH \
    CI=true
WORKDIR /app
COPY package.json ./
RUN npm install -g --allow-scripts=pnpm "$(node -p 'require("./package.json").packageManager')"
COPY pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/bot/package.json ./apps/bot/
COPY apps/web/package.json ./apps/web/
COPY packages/api-client/package.json ./packages/api-client/
RUN --mount=type=cache,id=pnpm-store,target=/pnpm/store \
    pnpm install --frozen-lockfile --prod --filter bot \
    && cp -L apps/bot/node_modules/@emoji-components/twemoji-font/dist/Twemoji.ttf /Twemoji.ttf

FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604

COPY --from=uv /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/square/.venv/bin:$PATH"

WORKDIR /square

# Dependencies first, so code changes don't reinstall them
COPY apps/bot/pyproject.toml apps/bot/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY apps/bot ./
COPY --from=fonts /Twemoji.ttf ./node_modules/@emoji-components/twemoji-font/dist/Twemoji.ttf
RUN uv sync --frozen --no-dev

CMD ["square"]
