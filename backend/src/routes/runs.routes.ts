import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { runControllers } from "../controllers/runs.controller.js";
import { idempotencyHeaders, idSchema } from "../plugins/validation.js";

interface RunRoutesOptions extends FastifyPluginOptions {
  aiService: AIServiceConnection;
}

export async function runRoutes(app: FastifyInstance, options: RunRoutesOptions) {
  const controller = runControllers(options.aiService);
  const params = {
    type: "object",
    required: ["run_id"],
    properties: { run_id: idSchema },
  };

  app.get("/runs/:run_id", {
    schema: { params },
  }, controller.get);

  app.get("/runs/:run_id/events", {
    schema: {
      params,
      headers: {
        type: "object",
        properties: { "last-event-id": idSchema },
      },
    },
  }, controller.events);

  app.post("/runs/:run_id/cancel", {
    schema: { params, headers: idempotencyHeaders, body: { type: "null" } },
  }, controller.cancel);

  app.post("/runs/:run_id/input", {
    schema: {
      params,
      headers: idempotencyHeaders,
      body: {
        type: "object",
        required: ["question_id", "answer"],
        additionalProperties: false,
        properties: {
          question_id: idSchema,
          answer: { type: "string", minLength: 1, pattern: "\\S" },
        },
      },
    },
  }, controller.input);
}
