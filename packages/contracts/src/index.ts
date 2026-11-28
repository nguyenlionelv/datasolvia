import type { components } from "./generated.js";

export * from "./ingestion.js";
export * from "./runs.js";

export type AIServiceHealth = Required<components["schemas"]["HealthResponse"]>;

export type BackendHealth = {
  service: "backend";
  stage: AIServiceHealth["stage"];
} & (
  | { status: "ok"; aiService: "reachable" }
  | { status: "degraded"; aiService: "unreachable" }
);

const expectedAIHealth: AIServiceHealth = {
  status: "ok",
  service: "ai-service",
  stage: "scaffold",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function isAIServiceHealth(value: unknown): value is AIServiceHealth {
  return isRecord(value) &&
    value.status === expectedAIHealth.status &&
    value.service === expectedAIHealth.service &&
    value.stage === expectedAIHealth.stage;
}

export function isBackendHealth(value: unknown): value is BackendHealth {
  if (!isRecord(value) || value.service !== "backend" || value.stage !== expectedAIHealth.stage) {
    return false;
  }

  return (value.status === "ok" && value.aiService === "reachable") ||
    (value.status === "degraded" && value.aiService === "unreachable");
}
