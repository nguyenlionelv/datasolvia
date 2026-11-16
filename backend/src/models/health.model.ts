export interface HealthModel {
  status: "ok" | "degraded";
  service: "backend";
  aiService: "reachable" | "unreachable";
  stage: "scaffold";
}
