import { Readable } from "node:stream";
import { isDatasetResponse, isUploadAccepted } from "@data-agent/contracts";
import {
  requestAIService,
  invalidResponse,
  responseBody,
  type AIServiceConnection,
} from "../clients/ai-service.gateway.js";

export async function uploadDataset(
  connection: AIServiceConnection,
  body: Readable,
  contentType: string,
  requestId: string,
  idempotencyKey: string,
  signal: AbortSignal,
) {
  const response = await requestAIService(connection.url, "/internal/v1/datasets", {
    method: "POST",
    requestId,
    idempotencyKey,
    contentType,
    body,
    timeoutMs: connection.timeoutMs ?? 60000,
    signal,
  });

  return responseBody(response, 202, isUploadAccepted);
}

export async function getDataset(
  connection: AIServiceConnection,
  datasetId: string,
  requestId: string,
) {
  const response = await requestAIService(
    connection.url,
    `/internal/v1/datasets/${encodeURIComponent(datasetId)}`,
    { requestId, timeoutMs: connection.timeoutMs },
  );

  const dataset = responseBody(response, 200, isDatasetResponse);

  if (dataset.dataset_id !== datasetId) {
    throw invalidResponse();
  }

  return dataset;
}
