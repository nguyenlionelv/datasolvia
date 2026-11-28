import type { FastifyReply, FastifyRequest } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { getRun } from "../services/runs.service.js";

export function runController(connection: AIServiceConnection) {
  return async function get(
    request: FastifyRequest<{ Params: { run_id: string } }>,
    reply: FastifyReply,
  ) {
    const run = await getRun(connection, request.params.run_id, request.id);
    return reply.send(run);
  };
}
