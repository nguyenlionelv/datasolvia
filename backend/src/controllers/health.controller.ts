import type { FastifyRequest, FastifyReply } from "fastify";
import { getHealth } from "../services/health.service.js";
export async function healthController(_request: FastifyRequest, reply: FastifyReply) {
  const result = await getHealth();
  return reply.code(result.status === "ok" ? 200 : 503).send(result);
}
