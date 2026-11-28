import { isRunAccepted, type CreateMessageRequest } from "@data-agent/contracts";
import {
  invalidResponse,
  requestAIService,
  responseBody,
  type AIServiceConnection,
} from "../clients/ai-service.gateway.js";

export async function createMessage(
  connection: AIServiceConnection,
  sessionId: string,
  body: CreateMessageRequest,
  requestId: string,
  idempotencyKey: string,
) {
  const response = await requestAIService(
    connection.url,
    `/internal/v1/sessions/${encodeURIComponent(sessionId)}/messages`,
    {
      method: "POST",
      requestId,
      idempotencyKey,
      contentType: "application/json",
      body: JSON.stringify(body),
      timeoutMs: connection.timeoutMs,
    },
  );
  const accepted = responseBody(response, 202, isRunAccepted);

  if (accepted.session_id !== sessionId) {
    throw invalidResponse();
  }

  return accepted;
}
