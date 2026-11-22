import type { FastifyRequest, FastifyReply } from "fastify";
import { getHealth, type HealthCheck } from "../services/health.service.js";

export function createHealthController(checkAIService: HealthCheck) {
  return async function healthController(request: FastifyRequest, reply: FastifyReply) {
    const result = await getHealth(request.id, checkAIService);
    return reply.code(result.status === "ok" ? 200 : 503).send(result);
  };
}
