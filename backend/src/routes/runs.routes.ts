import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { runController } from "../controllers/runs.controller.js";
import { idSchema } from "../plugins/validation.js";

interface RunRoutesOptions extends FastifyPluginOptions {
  aiService: AIServiceConnection;
}

export async function runRoutes(app: FastifyInstance, options: RunRoutesOptions) {
  app.get("/runs/:run_id", {
    schema: {
      params: {
        type: "object",
        required: ["run_id"],
        properties: { run_id: idSchema },
      },
    },
  }, runController(options.aiService));
}
