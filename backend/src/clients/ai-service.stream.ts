import { request as httpRequest, type IncomingMessage } from "node:http";
import { request as httpsRequest } from "node:https";
import { GatewayError } from "../plugins/errors.js";
import { invalidResponse, responseBody } from "./ai-service.gateway.js";

interface StreamOptions {
  requestId: string;
  accept: string;
  validate: (response: IncomingMessage) => boolean;
  lastEventId?: string;
  timeoutMs?: number;
  signal: AbortSignal;
}

export async function openAIServiceStream(
  baseUrl: string,
  path: string,
  options: StreamOptions,
): Promise<IncomingMessage> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 15_000);
  const signal = AbortSignal.any([controller.signal, options.signal]);
  const target = new URL(`${baseUrl}${path}`);
  const transport = target.protocol === "https:" ? httpsRequest : httpRequest;
  const headers: Record<string, string> = {
    Accept: options.accept,
    "X-Request-ID": options.requestId,
  };

  if (options.lastEventId) {
    headers["Last-Event-ID"] = options.lastEventId;
  }

  try {
    return await new Promise<IncomingMessage>((resolve, reject) => {
      const request = transport(target, { headers, signal });
      request.on("error", reject);
      request.on("response", async (response) => {
        const status = response.statusCode ?? 502;
        const contentType = response.headers["content-type"]?.split(";", 1)[0].trim().toLowerCase();

        if (status === 200 && options.validate(response)) {
          // Deadline chỉ giới hạn lúc mở stream, body được truyền với backpressure
          clearTimeout(timer);
          resolve(response);
          return;
        }

        try {
          if (status < 400 || contentType !== "application/json") {
            throw invalidResponse();
          }

          const chunks: Buffer[] = [];
          let bytes = 0;

          for await (const chunk of response) {
            bytes += chunk.length;

            if (bytes > 64 * 1024) {
              throw invalidResponse();
            }

            chunks.push(Buffer.from(chunk));
          }

          let body: unknown;

          try {
            body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
          } catch {
            throw invalidResponse();
          }

          responseBody({ status, body }, 200, (_value): _value is never => false);
          reject(invalidResponse());
        } catch (error) {
          response.destroy();
          reject(error);
        }
      });
      request.end();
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
  }
}
