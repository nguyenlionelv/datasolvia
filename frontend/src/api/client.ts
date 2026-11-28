import {
  isAPIErrorResponse,
  isDatasetResponse,
  isRunResponse,
  isRunAccepted,
  isSessionResponse,
  isUploadAccepted,
  type CreateSessionRequest,
  type DatasetResponse,
  type RunResponse,
  type RunAccepted,
  type SubmitInputRequest,
  type CreateMessageRequest,
  type SessionResponse,
  type UploadAccepted,
} from "@data-agent/contracts";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly code: string,
    public readonly status = 0,
    public readonly requestId?: string,
    public readonly retryable = false,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type RequestOptions = {
  signal?: AbortSignal;
  idempotencyKey?: string;
};

async function request<T>(path: string, expectedStatus: number | readonly number[],
  guard: (value: unknown) => value is T, init: RequestInit,
  options: RequestOptions = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  headers.set("X-Request-ID", crypto.randomUUID());
  if (options.idempotencyKey) {
    headers.set("Idempotency-Key", options.idempotencyKey);
  }

  const timeoutSignal = AbortSignal.timeout(30_000);
  const signal = options.signal ? AbortSignal.any([options.signal, timeoutSignal]) : timeoutSignal;
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, { ...init, headers, signal });
  } catch (error) {
    if (options.signal?.aborted) {
      throw error;
    }

    throw new ApiError(
      timeoutSignal.aborted ? "Hết thời gian chờ phản hồi. Hãy kiểm tra lại kết nối." : "Không kết nối được với Backend. Hãy kiểm tra dịch vụ rồi thử lại.",
      timeoutSignal.aborted ? "REQUEST_TIMEOUT" : "NETWORK_ERROR",
      0, undefined, true,
    );
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch (error) {
    if (options.signal?.aborted) {
      throw error;
    }

    if (timeoutSignal.aborted) {
      throw new ApiError("Hết thời gian chờ phản hồi. Hãy kiểm tra lại kết nối.", "REQUEST_TIMEOUT", 0, undefined, true);
    }

    throw new ApiError("Phản hồi từ dịch vụ không phải JSON hợp lệ.", "INVALID_RESPONSE", response.status);
  }

  if (!response.ok) {
    if (isAPIErrorResponse(payload)) {
      throw new ApiError(payload.error.message, payload.error.code, response.status,
        payload.request_id, payload.error.retryable);
    }

    throw new ApiError(`Dịch vụ trả về lỗi HTTP ${response.status}.`, "HTTP_ERROR", response.status);
  }

  const acceptedStatus = typeof expectedStatus === "number"
    ? response.status === expectedStatus
    : expectedStatus.includes(response.status);

  if (!acceptedStatus || !guard(payload)) {
    throw new ApiError("Phản hồi từ dịch vụ chưa đúng hợp đồng dữ liệu.", "INVALID_RESPONSE", response.status);
  }

  return payload;
}

export function createSession(body: CreateSessionRequest = {}, options: RequestOptions = {}): Promise<SessionResponse> {
  return request("/sessions", 201, isSessionResponse, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  }, { ...options, idempotencyKey: options.idempotencyKey ?? crypto.randomUUID() });
}

export function uploadDataset(file: File, sessionId: string, options: RequestOptions = {}): Promise<UploadAccepted> {
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("file", file, file.name);
  return request("/datasets", 202, isUploadAccepted, { method: "POST", body: form },
    { ...options, idempotencyKey: options.idempotencyKey ?? crypto.randomUUID() });
}

export function getDataset(datasetId: string, options: RequestOptions = {}): Promise<DatasetResponse> {
  return request(`/datasets/${encodeURIComponent(datasetId)}`, 200, isDatasetResponse, { method: "GET" }, options);
}

export function getRun(runId: string, options: RequestOptions = {}): Promise<RunResponse> {
  return request(`/runs/${encodeURIComponent(runId)}`, 200, isRunResponse, { method: "GET" }, options);
}

export function getSession(sessionId: string, options: RequestOptions = {}): Promise<SessionResponse> {
  return request(`/sessions/${encodeURIComponent(sessionId)}`, 200, isSessionResponse, { method: "GET" }, options);
}

export function cancelRun(runId: string, options: RequestOptions = {}): Promise<RunResponse> {
  return request(`/runs/${encodeURIComponent(runId)}/cancel`, [200, 202], isRunResponse,
    { method: "POST" },
    { ...options, idempotencyKey: options.idempotencyKey ?? crypto.randomUUID() });
}

export function submitRunInput(
  runId: string,
  body: SubmitInputRequest,
  options: RequestOptions = {},
): Promise<RunAccepted> {
  return request(`/runs/${encodeURIComponent(runId)}/input`, 202, isRunAccepted, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }, { ...options, idempotencyKey: options.idempotencyKey ?? crypto.randomUUID() });
}

export function createMessage(
  sessionId: string,
  body: CreateMessageRequest,
  options: RequestOptions = {},
): Promise<RunAccepted> {
  return request(`/sessions/${encodeURIComponent(sessionId)}/messages`, 202, isRunAccepted, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }, { ...options, idempotencyKey: options.idempotencyKey ?? crypto.randomUUID() });
}
