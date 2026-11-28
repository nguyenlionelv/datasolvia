import { request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";
import { Readable } from "node:stream";
import { isAPIErrorResponse } from "@data-agent/contracts";
import { GatewayError } from "../plugins/errors.js";

export interface AIServiceRequest {
  method?: "GET" | "POST";
  requestId: string;
  idempotencyKey?: string;
  contentType?: string;
  body?: string | Readable;
  timeoutMs?: number;
  signal?: AbortSignal;
}

export interface AIServiceResponse {
  status: number;
  body: unknown;
}

export interface AIServiceConnection {
  url: string;
  timeoutMs?: number;
}

export function responseBody<T>(
  response: AIServiceResponse,
  expectedStatus: number,
  validate: (value: unknown) => value is T,
): T {
  if (response.status >= 400) {
    if (isAPIErrorResponse(response.body)) {
      const error = response.body.error;
      const status = response.status >= 500 && response.status !== 503 && response.status !== 504
        ? 502
        : response.status;
      throw new GatewayError(status, error.code, error.message, error.retryable);
    }

    throw new GatewayError(
      response.status === 503 ? 503 : response.status === 504 ? 504 : 502,
      "UPSTREAM_ERROR",
      "AI Service không thể xử lý yêu cầu.",
      response.status >= 500,
    );
  }

  if (response.status !== expectedStatus || !validate(response.body)) {
    throw invalidResponse();
  }

  return response.body;
}

const maxResponseBytes = 12 * 1024 * 1024;

export async function requestAIService(
  baseUrl: string,
  path: string,
  options: AIServiceRequest,
): Promise<AIServiceResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 15000);
  const signal = options.signal
    ? AbortSignal.any([controller.signal, options.signal])
    : controller.signal;
  const target = new URL(`${baseUrl}${path}`);
  const transport = target.protocol === "https:" ? httpsRequest : httpRequest;
  const headers: Record<string, string> = {
    Accept: "application/json",
    "X-Request-ID": options.requestId,
  };

  if (options.contentType) {
    headers["Content-Type"] = options.contentType;
  }

  if (options.idempotencyKey) {
    headers["Idempotency-Key"] = options.idempotencyKey;
  }

  let detachAbort: (() => void) | undefined;

  try {
    return await new Promise<AIServiceResponse>((resolve, reject) => {
      const request = transport(target, {
        method: options.method ?? "GET",
        headers,
        signal,
      });
      let uploadFinished = !(options.body instanceof Readable);
      let responseValue: AIServiceResponse | undefined;

      const abort = () => {
        request.destroy();
        reject(new GatewayError(
          controller.signal.aborted ? 504 : 503,
          controller.signal.aborted ? "UPSTREAM_TIMEOUT" : "REQUEST_ABORTED",
          controller.signal.aborted
            ? "AI Service phản hồi quá thời gian chờ."
            : "Yêu cầu upload đã bị ngắt.",
          true,
        ));
      };
      signal.addEventListener("abort", abort, { once: true });
      detachAbort = () => signal.removeEventListener("abort", abort);

      if (signal.aborted) {
        abort();
        return;
      }

      function complete() {
        if (uploadFinished && responseValue) {
          resolve(responseValue);
        }
      }

      request.on("error", reject);
      request.on("response", async (response) => {
        try {
          const chunks: Buffer[] = [];
          let bytes = 0;

          for await (const chunk of response) {
            bytes += chunk.length;

            if (bytes > maxResponseBytes) {
              response.destroy();
              throw invalidResponse();
            }

            chunks.push(Buffer.from(chunk));
          }

          if (!response.headers["content-type"]?.toLowerCase().includes("application/json")) {
            throw invalidResponse();
          }

          let body: unknown;

          try {
            body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
          } catch {
            throw invalidResponse();
          }

          responseValue = { status: response.statusCode ?? 502, body };

          if (responseValue.status >= 400) {
            uploadFinished = true;
          }

          complete();
        } catch (error) {
          request.destroy();
          reject(error);
        }
      });

      if (options.body instanceof Readable) {
        const body = options.body;

        body.once("error", (error) => {
          request.destroy();
          reject(error);
        });
        body.once("end", () => {
          uploadFinished = true;
          complete();
        });
        request.once("close", () => {
          if (!body.destroyed) {
            body.destroy();
          }

          if (!uploadFinished && responseValue?.status && responseValue.status < 400) {
            reject(invalidResponse());
          }
        });
        body.pipe(request);
      } else {
        request.end(options.body);
      }
    });
  } catch (error) {
    if (error instanceof GatewayError) {
      throw error;
    }

    if (controller.signal.aborted) {
      throw new GatewayError(504, "UPSTREAM_TIMEOUT", "AI Service phản hồi quá thời gian chờ.", true);
    }

    throw new GatewayError(503, "UPSTREAM_UNAVAILABLE", "Không kết nối được AI Service.", true);
  } finally {
    clearTimeout(timer);
    detachAbort?.();
  }
}

export function invalidResponse(): GatewayError {
  return new GatewayError(502, "UPSTREAM_INVALID_RESPONSE", "AI Service trả về phản hồi không hợp lệ.", false);
}
