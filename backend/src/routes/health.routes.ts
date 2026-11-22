import type { FastifyInstance, FastifyPluginOptions } from "fastify";
import { createHealthController } from "../controllers/health.controller.js";
import type { HealthCheck } from "../services/health.service.js";

interface HealthRoutesOptions extends FastifyPluginOptions {
  checkAIService: HealthCheck;
}

export async function healthRoutes(app: FastifyInstance, options: HealthRoutesOptions) {
  app.get("/health", createHealthController(options.checkAIService));
}
