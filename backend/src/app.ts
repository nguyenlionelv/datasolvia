import { existsSync } from "node:fs";
import { extname, join } from "node:path";
import { fileURLToPath } from "node:url";
import fastifyStatic from "@fastify/static";
import Fastify from "fastify";
import { pingAIService } from "./clients/ai-service.client.js";
import { readConfig, type BackendConfig } from "./config.js";
import { createRequestId, registerRequestId } from "./plugins/request-id.js";
import { healthRoutes } from "./routes/health.routes.js";

interface BuildAppOptions {
  config?: BackendConfig;
  logger?: boolean;
  frontendDist?: string;
  aiServiceTimeoutMs?: number;
}

export function buildApp(options: BuildAppOptions = {}) {
  const config = options.config ?? readConfig();
  const frontendDist = options.frontendDist
    ?? fileURLToPath(new URL("../../frontend/dist/", import.meta.url));
  const hasFrontendBuild = existsSync(join(frontendDist, "index.html"));
  const app = Fastify({
    logger: options.logger ?? true,
    requestIdHeader: false,
    genReqId: createRequestId,
  });

  registerRequestId(app);

  app.register(healthRoutes, {
    prefix: "/api/v1",
    checkAIService: (requestId) => pingAIService(
      config.aiServiceUrl,
      requestId,
      options.aiServiceTimeoutMs,
    ),
  });

  if (hasFrontendBuild) {
    app.register(fastifyStatic, { root: frontendDist });
  }

  app.setNotFoundHandler((request, reply) => {
    const pathname = new URL(request.url, "http://localhost").pathname;
    const isApi = pathname === "/api" || pathname.startsWith("/api/")
      || pathname === "/internal" || pathname.startsWith("/internal/");
    const isNavigation = request.method === "GET" || request.method === "HEAD";

    if (hasFrontendBuild && isNavigation && !isApi && extname(pathname) === "") {
      return reply.sendFile("index.html");
    }

    return reply.code(404).send({
      message: "Không tìm thấy tài nguyên.",
      error: "Not Found",
      statusCode: 404,
    });
  });

  return app;
}
