import Fastify from "fastify";
import { healthRoutes } from "./routes/health.routes.js";
export function buildApp() {
  const app = Fastify({ logger: true });
  app.register(healthRoutes, { prefix: "/api/v1" });
  // TODO: đăng ký API nghiệp vụ và phục vụ React build sau.
  return app;
}
