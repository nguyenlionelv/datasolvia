import { randomUUID } from "node:crypto";
import type { IncomingMessage } from "node:http";
import type { FastifyInstance } from "fastify";

export function createRequestId(request: IncomingMessage): string {
  const requestId = request.headers["x-request-id"];

  if (typeof requestId === "string" && /^[A-Za-z0-9._:-]{1,128}$/.test(requestId)) {
    return requestId;
  }

  return randomUUID();
}

export function registerRequestId(app: FastifyInstance): void {
  app.addHook("onRequest", async (request, reply) => {
    reply.header("X-Request-ID", request.id);
  });
}
