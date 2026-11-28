import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { sessionControllers } from "../controllers/sessions.controller.js";
import { idempotencyHeaders, idSchema } from "../plugins/validation.js";

interface SessionRoutesOptions extends FastifyPluginOptions {
  aiService: AIServiceConnection;
}

export async function sessionRoutes(app: FastifyInstance, options: SessionRoutesOptions) {
  const controller = sessionControllers(options.aiService);

  app.post("/sessions", {
    schema: {
      headers: idempotencyHeaders,
      body: {
        type: "object",
        additionalProperties: false,
        properties: { dataset_id: idSchema },
      },
    },
  }, controller.create);

  app.get("/sessions/:session_id", {
    schema: {
      params: {
        type: "object",
        required: ["session_id"],
        properties: { session_id: idSchema },
      },
    },
  }, controller.get);
}
