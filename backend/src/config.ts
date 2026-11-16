const port = Number(process.env.BACKEND_PORT ?? 3000);
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error("BACKEND_PORT không hợp lệ.");
export const config = {
  host: process.env.HOST ?? "127.0.0.1", port,
  aiServiceUrl: process.env.AI_SERVICE_URL ?? "http://127.0.0.1:8000",
};
