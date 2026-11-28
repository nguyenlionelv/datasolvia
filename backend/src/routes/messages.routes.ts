import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { messageController } from "../controllers/messages.controller.js";
import { idempotencyHeaders, idSchema } from "../plugins/validation.js";

interface MessageRoutesOptions extends FastifyPluginOptions {
  aiService: AIServiceConnection;
}

export async function messageRoutes(app: FastifyInstance, options: MessageRoutesOptions) {
  app.post("/sessions/:session_id/messages", {
    schema: {
      params: {
        type: "object",
        required: ["session_id"],
        properties: { session_id: idSchema },
      },
      headers: idempotencyHeaders,
      body: {
        type: "object",
        required: ["text", "dataset_id", "input_version_id", "expected_revision", "mode"],
        additionalProperties: false,
        properties: {
          text: { type: "string", minLength: 1, pattern: "\\S" },
          dataset_id: idSchema,
          input_version_id: idSchema,
          expected_revision: { type: "integer", minimum: 0 },
          mode: { type: "string", enum: ["analysis", "preparation"] },
        },
      },
    },
  }, messageController(options.aiService));
}
