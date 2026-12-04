import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { artifactController } from "../controllers/artifacts.controller.js";
import { idSchema } from "../plugins/validation.js";

interface ArtifactRoutesOptions extends FastifyPluginOptions {
  aiService: AIServiceConnection;
}

export async function artifactRoutes(app: FastifyInstance, options: ArtifactRoutesOptions) {
  app.get("/artifacts/:artifact_id", {
    schema: {
      params: {
        type: "object",
        required: ["artifact_id"],
        properties: { artifact_id: idSchema },
      },
      querystring: {
        type: "object",
        additionalProperties: false,
        properties: {},
      },
    },
  }, artifactController(options.aiService));
}
