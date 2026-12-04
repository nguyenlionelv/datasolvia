import type { AIServiceConnection } from "../clients/ai-service.gateway.js";
import { openAIServiceStream } from "../clients/ai-service.stream.js";

const artifactTypes = new Set([
  "application/json", "application/octet-stream", "image/png", "image/svg+xml",
  "text/csv", "text/markdown", "text/plain", "text/x-python",
]);

export function getArtifact(
  connection: AIServiceConnection,
  artifactId: string,
  requestId: string,
  signal: AbortSignal,
) {
  return openAIServiceStream(connection.url, `/internal/v1/artifacts/${encodeURIComponent(artifactId)}`, {
    requestId,
    signal,
    timeoutMs: connection.timeoutMs,
    accept: "*/*",
    validate: (response) => artifactTypes.has(
      response.headers["content-type"]?.split(";", 1)[0].trim().toLowerCase() ?? "",
    ),
  });
}
