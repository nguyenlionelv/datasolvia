import { isRunResponse } from "@data-agent/contracts";
import {
  requestAIService,
  invalidResponse,
  responseBody,
  type AIServiceConnection,
} from "../clients/ai-service.gateway.js";

export async function getRun(
  connection: AIServiceConnection,
  runId: string,
  requestId: string,
) {
  const response = await requestAIService(
    connection.url,
    `/internal/v1/runs/${encodeURIComponent(runId)}`,
    { requestId, timeoutMs: connection.timeoutMs },
  );

  const run = responseBody(response, 200, isRunResponse);

  if (run.run_id !== runId) {
    throw invalidResponse();
  }

  return run;
}
