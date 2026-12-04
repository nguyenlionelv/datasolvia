import { openAIServiceStream } from "./ai-service.stream.js";

interface EventStreamOptions {
  requestId: string;
  lastEventId?: string;
  timeoutMs?: number;
  signal: AbortSignal;
}

export function openAIServiceEvents(
  baseUrl: string,
  path: string,
  options: EventStreamOptions,
) {
  return openAIServiceStream(baseUrl, path, {
    ...options,
    accept: "text/event-stream",
    validate: (response) => response.headers["content-type"]
      ?.split(";", 1)[0].trim().toLowerCase() === "text/event-stream",
  });
}
