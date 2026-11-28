import { isRunAccepted, isRunResponse, type SubmitInputRequest } from "@data-agent/contracts";
import { openAIServiceEvents } from "../clients/ai-service.events.js";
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

export async function cancelRun(
  connection: AIServiceConnection,
  runId: string,
  requestId: string,
  idempotencyKey: string,
) {
  const response = await requestAIService(
    connection.url,
    `/internal/v1/runs/${encodeURIComponent(runId)}/cancel`,
    { method: "POST", requestId, idempotencyKey, timeoutMs: connection.timeoutMs },
  );
  const run = responseBody(response, response.status === 202 ? 202 : 200, isRunResponse);

  if (run.run_id !== runId) {
    throw invalidResponse();
  }

  return { status: response.status, run };
}

export async function submitRunInput(
  connection: AIServiceConnection,
  runId: string,
  input: SubmitInputRequest,
  requestId: string,
  idempotencyKey: string,
) {
  const response = await requestAIService(
    connection.url,
    `/internal/v1/runs/${encodeURIComponent(runId)}/input`,
    {
      method: "POST",
      requestId,
      idempotencyKey,
      contentType: "application/json",
      body: JSON.stringify(input),
      timeoutMs: connection.timeoutMs,
    },
  );
  const accepted = responseBody(response, 202, isRunAccepted);

  if (accepted.run_id !== runId) {
    throw invalidResponse();
  }

  return accepted;
}

export function getRunEvents(
  connection: AIServiceConnection,
  runId: string,
  requestId: string,
  lastEventId: string | undefined,
  signal: AbortSignal,
) {
  return openAIServiceEvents(
    connection.url,
    `/internal/v1/runs/${encodeURIComponent(runId)}/events`,
    { requestId, lastEventId, signal, timeoutMs: connection.timeoutMs },
  );
}
