import type { CreateSessionRequest } from "@data-agent/contracts";
import type { FastifyReply, FastifyRequest } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { createSession, getSession } from "../services/sessions.service.js";

export function sessionControllers(connection: AIServiceConnection) {
  return {
    async create(
      request: FastifyRequest<{ Body: CreateSessionRequest }>,
      reply: FastifyReply,
    ) {
      const session = await createSession(
        connection,
        request.body,
        request.id,
        request.headers["idempotency-key"] as string,
      );

      return reply.code(201).send(session);
    },
    async get(
      request: FastifyRequest<{ Params: { session_id: string } }>,
      reply: FastifyReply,
    ) {
      const session = await getSession(connection, request.params.session_id, request.id);
      return reply.send(session);
    },
  };
}
