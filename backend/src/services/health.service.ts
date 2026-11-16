import { pingAIService } from "../clients/ai-service.client.js";
import type { HealthModel } from "../models/health.model.js";
export async function getHealth(): Promise<HealthModel> {
  const reachable = await pingAIService();
  return { status: reachable ? "ok" : "degraded", service: "backend",
    aiService: reachable ? "reachable" : "unreachable", stage: "scaffold" };
}
