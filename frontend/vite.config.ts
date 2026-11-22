import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const workspaceRoot = fileURLToPath(new URL("..", import.meta.url));
  const env = loadEnv(mode, workspaceRoot, ["VITE_PROXY_TARGET", "BACKEND_PORT"]);
  const backendPort = process.env.BACKEND_PORT ?? env.BACKEND_PORT ?? "3000";
  const proxyTarget = process.env.VITE_PROXY_TARGET ?? env.VITE_PROXY_TARGET ??
    `http://127.0.0.1:${backendPort}`;

  return {
    plugins: [react()],
    server: {
      port: 5173,
      strictPort: true,
      proxy: {
        "/api": {
          target: proxyTarget,
          changeOrigin: true,
        },
      },
    },
  };
});
