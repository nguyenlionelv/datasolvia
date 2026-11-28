import { isSessionResponse, type CreateSessionRequest } from "@data-agent/contracts";
import {
  requestAIService,
  invalidResponse,
  responseBody,
  type AIServiceConnection,
} from "../clients/ai-service.gateway.js";

export async function createSession(
  connection: AIServiceConnection,
  body: CreateSessionRequest,
  requestId: string,
  idempotencyKey: string,
) {
  const response = await requestAIService(connection.url, "/internal/v1/sessions", {
    method: "POST",
    requestId,
    idempotencyKey,
    contentType: "application/json",
    body: JSON.stringify(body),
    timeoutMs: connection.timeoutMs,
  });

  return responseBody(response, 201, isSessionResponse);
}

export async function getSession(
  connection: AIServiceConnection,
  sessionId: string,
  requestId: string,
) {
  const response = await requestAIService(
    connection.url,
    `/internal/v1/sessions/${encodeURIComponent(sessionId)}`,
    { requestId, timeoutMs: connection.timeoutMs },
  );

  const session = responseBody(response, 200, isSessionResponse);

  if (session.session_id !== sessionId) {
    throw invalidResponse();
  }

  return session;
}
