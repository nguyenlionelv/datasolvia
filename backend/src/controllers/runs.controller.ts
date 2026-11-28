import type { FastifyReply, FastifyRequest } from "fastify";
import type { SubmitInputRequest } from "@data-agent/contracts";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { GatewayError } from "../plugins/errors.js";
import { cancelRun, getRun, getRunEvents, submitRunInput } from "../services/runs.service.js";

type RunRequest = FastifyRequest<{ Params: { run_id: string } }>;

export function runControllers(connection: AIServiceConnection) {
  return {
    async get(request: RunRequest, reply: FastifyReply) {
      const run = await getRun(connection, request.params.run_id, request.id);
      return reply.send(run);
    },
    async cancel(request: RunRequest, reply: FastifyReply) {
      if (request.body !== undefined) {
        throw new GatewayError(400, "INVALID_REQUEST", "Yêu cầu hủy không nhận nội dung body.");
      }

      const result = await cancelRun(
        connection,
        request.params.run_id,
        request.id,
        request.headers["idempotency-key"] as string,
      );

      return reply.code(result.status).send(result.run);
    },
    async input(
      request: FastifyRequest<{ Params: { run_id: string }; Body: SubmitInputRequest }>,
      reply: FastifyReply,
    ) {
      const accepted = await submitRunInput(
        connection,
        request.params.run_id,
        request.body,
        request.id,
        request.headers["idempotency-key"] as string,
      );

      return reply.code(202).send(accepted);
    },
    async events(request: RunRequest, reply: FastifyReply) {
      const controller = new AbortController();
      const disconnect = () => controller.abort();
      request.raw.once("aborted", disconnect);
      reply.raw.once("close", disconnect);

      const detach = () => {
        request.raw.off("aborted", disconnect);
        reply.raw.off("close", disconnect);
      };

      try {
        const stream = await getRunEvents(
          connection,
          request.params.run_id,
          request.id,
          request.headers["last-event-id"] as string | undefined,
          controller.signal,
        );
        stream.once("close", detach);

        return reply
          .header("Content-Type", "text/event-stream; charset=utf-8")
          .header("Cache-Control", "no-cache")
          .header("X-Accel-Buffering", "no")
          .send(stream);
      } catch (error) {
        detach();
        throw error;
      }
    },
  };
}
