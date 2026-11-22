import { existsSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";

export interface BackendConfig {
  host: string;
  port: number;
  aiServiceUrl: string;
}

export function readConfig(env: NodeJS.ProcessEnv = process.env): BackendConfig {
  const port = Number(env.BACKEND_PORT ?? 3000);

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("BACKEND_PORT không hợp lệ.");
  }

  const host = env.HOST?.trim() ?? "127.0.0.1";

  if (host.length === 0) {
    throw new Error("HOST không được rỗng.");
  }

  let aiServiceUrl: URL;

  try {
    aiServiceUrl = new URL(env.AI_SERVICE_URL ?? "http://127.0.0.1:8000");
  } catch {
    throw new Error("AI_SERVICE_URL phải là URL HTTP hoặc HTTPS hợp lệ.");
  }

  if (
    !["http:", "https:"].includes(aiServiceUrl.protocol)
    || aiServiceUrl.username.length > 0
    || aiServiceUrl.password.length > 0
    || aiServiceUrl.search.length > 0
    || aiServiceUrl.hash.length > 0
  ) {
    throw new Error("AI_SERVICE_URL phải là URL HTTP hoặc HTTPS không chứa thông tin đăng nhập, query hoặc fragment.");
  }

  return {
    host,
    port,
    aiServiceUrl: aiServiceUrl.toString().replace(/\/+$/, ""),
  };
}

export function loadConfig(
  envFile: string | URL = new URL("../../.env", import.meta.url),
): BackendConfig {
  const fileEnv = existsSync(envFile) ? parseEnv(readFileSync(envFile, "utf8")) : {};

  return readConfig({
    BACKEND_PORT: process.env.BACKEND_PORT ?? fileEnv.BACKEND_PORT,
    HOST: process.env.HOST ?? fileEnv.HOST,
    AI_SERVICE_URL: process.env.AI_SERVICE_URL ?? fileEnv.AI_SERVICE_URL,
  });
}
