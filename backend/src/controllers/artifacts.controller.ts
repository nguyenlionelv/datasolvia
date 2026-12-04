import type { FastifyReply, FastifyRequest } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { getArtifact } from "../services/artifacts.service.js";

export function artifactController(connection: AIServiceConnection) {
  return async (
    request: FastifyRequest<{ Params: { artifact_id: string } }>,
    reply: FastifyReply,
  ) => {
    const controller = new AbortController();
    const disconnect = () => controller.abort();
    request.raw.once("aborted", disconnect);
    reply.raw.once("close", disconnect);

    const detach = () => {
      request.raw.off("aborted", disconnect);
      reply.raw.off("close", disconnect);
    };

    try {
      const stream = await getArtifact(connection, request.params.artifact_id, request.id, controller.signal);
      stream.once("close", detach);
      const contentType = stream.headers["content-type"]!;
      const mime = contentType.split(";", 1)[0].trim().toLowerCase();
      const disposition = stream.headers["content-disposition"] ?? "attachment";

      reply.header("Content-Type", contentType);
      reply.header("Content-Disposition", mime === "image/svg+xml"
        ? disposition.replace(/^[^;]*/, "attachment")
        : disposition);
      reply.header("X-Content-Type-Options", "nosniff");
      reply.header("Cache-Control", "private, no-store");

      if (stream.headers["content-length"]) {
        reply.header("Content-Length", stream.headers["content-length"]);
      }

      return reply.send(stream);
    } catch (error) {
      detach();
      throw error;
    }
  };
}
