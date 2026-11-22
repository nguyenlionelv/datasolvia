import { isBackendHealth } from "@data-agent/contracts";

export async function checkConnection(): Promise<string> {
  const response = await fetch("/api/v1/health", {
    signal: AbortSignal.timeout(8000),
  });

  if (!response.ok) {
    throw new Error("Health check failed.");
  }

  const health: unknown = await response.json();

  if (
    !isBackendHealth(health) ||
    health.status !== "ok" ||
    health.aiService !== "reachable"
  ) {
    throw new Error("Invalid or unavailable service health.");
  }

  return "Đã kết nối React → Node.js → FastAPI.";
}
