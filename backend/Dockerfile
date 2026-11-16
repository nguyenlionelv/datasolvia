FROM node:22-bookworm-slim
WORKDIR /app
RUN corepack enable && corepack prepare pnpm@11.25.0 --activate
COPY package.json pnpm-workspace.yaml ./
COPY frontend/package.json ./frontend/package.json
COPY backend/package.json ./backend/package.json
COPY packages/contracts/package.json ./packages/contracts/package.json
RUN pnpm install --no-frozen-lockfile
COPY frontend ./frontend
COPY backend ./backend
COPY packages ./packages

EXPOSE 3000
CMD ["pnpm", "--filter", "@data-agent/backend", "dev"]
