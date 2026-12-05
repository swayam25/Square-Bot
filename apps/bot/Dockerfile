FROM node:24-slim@sha256:dc26ae92c9fb15cf6b1d63e20f0944b2efe0f115b20e00be48fb23fceb061c54 AS fonts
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

FROM ghcr.io/astral-sh/uv:0.13.9 AS uv

FROM python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f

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
