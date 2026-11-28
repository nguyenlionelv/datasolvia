import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { datasetControllers } from "../controllers/datasets.controller.js";
import { idempotencyHeaders, idSchema } from "../plugins/validation.js";

interface DatasetRoutesOptions extends FastifyPluginOptions {
  aiService: AIServiceConnection;
}

export async function datasetRoutes(app: FastifyInstance, options: DatasetRoutesOptions) {
  const controller = datasetControllers(options.aiService);

  app.post("/datasets", {
    schema: { headers: idempotencyHeaders },
  }, controller.upload);

  app.get("/datasets/:dataset_id", {
    schema: {
      params: {
        type: "object",
        required: ["dataset_id"],
        properties: { dataset_id: idSchema },
      },
      querystring: {
        type: "object",
        additionalProperties: false,
        properties: {},
      },
    },
  }, controller.get);
}
