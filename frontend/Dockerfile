FROM node:22-bookworm-slim
WORKDIR /app
RUN corepack enable && corepack prepare pnpm@11.25.0 --activate
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY frontend/package.json ./frontend/package.json
COPY backend/package.json ./backend/package.json
COPY packages/contracts/package.json ./packages/contracts/package.json
RUN pnpm install --frozen-lockfile
COPY frontend ./frontend
COPY backend ./backend
COPY packages ./packages
RUN pnpm --filter @data-agent/contracts build \
    && mkdir -p frontend/node_modules/.vite frontend/node_modules/.vite-temp \
    && chown node:node frontend/node_modules/.vite frontend/node_modules/.vite-temp

WORKDIR /app/frontend
EXPOSE 5173
USER node
CMD ["node", "node_modules/vite/bin/vite.js", "--host", "0.0.0.0"]
