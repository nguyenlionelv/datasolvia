import type { CreateMessageRequest } from "@data-agent/contracts";
import type { FastifyReply, FastifyRequest } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { createMessage } from "../services/messages.service.js";

// Controller nhận request từ client và gọi service để tạo message mới
export function messageController(connection: AIServiceConnection) {
  return async function create(
    request: FastifyRequest<{ Params: { session_id: string }; Body: CreateMessageRequest }>,
    reply: FastifyReply,
  ) {
    const accepted = await createMessage(
      connection,
      request.params.session_id,
      request.body,
      request.id,
      request.headers["idempotency-key"] as string,
    );

    return reply.code(202).send(accepted);
  };
}
