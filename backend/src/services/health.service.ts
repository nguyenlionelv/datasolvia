import type { HealthModel } from "../models/health.model.js";

export type HealthCheck = (requestId: string) => Promise<boolean>;

export async function getHealth(
  requestId: string,
  checkAIService: HealthCheck,
): Promise<HealthModel> {
  const reachable = await checkAIService(requestId);

  if (reachable) {
    return {
      status: "ok",
      service: "backend",
      aiService: "reachable",
      stage: "scaffold",
    };
  }

  return {
    status: "degraded",
    service: "backend",
    aiService: "unreachable",
    stage: "scaffold",
  };
}
