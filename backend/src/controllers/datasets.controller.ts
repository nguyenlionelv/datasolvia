import type { FastifyReply, FastifyRequest } from "fastify";
import { invalidResponse, type AIServiceConnection } from "../clients/ai-service.gateway.js";
import { multipartUpload } from "../plugins/upload.js";
import { getDataset, uploadDataset } from "../services/datasets.service.js";

export function datasetControllers(connection: AIServiceConnection) {
  return {
    async upload(request: FastifyRequest, reply: FastifyReply) {
      const controller = new AbortController();
      const abort = () => controller.abort();
      request.raw.once("aborted", abort);

      try {
        const upload = multipartUpload(request);
        const accepted = await uploadDataset(
          connection,
          upload.body,
          request.headers["content-type"] as string,
          request.id,
          request.headers["idempotency-key"] as string,
          controller.signal,
        );

        if (accepted.session_id !== upload.fields.sessionId) {
          throw invalidResponse();
        }

        return reply.code(202).send(accepted);
      } finally {
        request.raw.off("aborted", abort);
      }
    },
    async get(
      request: FastifyRequest<{ Params: { dataset_id: string } }>,
      reply: FastifyReply,
    ) {
      const dataset = await getDataset(
        connection,
        request.params.dataset_id,
        request.id,
      );

      return reply.send(dataset);
    },
  };
}
