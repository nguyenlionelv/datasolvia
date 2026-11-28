import { isAPIErrorResponse, isSSEEvent, type RunEvent } from "@data-agent/contracts";
import { ApiError } from "./client";

const maxFrameLength = 2_000_000;

export function parseRunEventFrame(frame: string, runId: string): RunEvent | null {
  let id = "";
  let type = "";
  const data: string[] = [];

  for (const line of frame.split(/\r\n|\r|\n/)) {
    if (!line || line.startsWith(":")) {
      continue;
    }

    const separator = line.indexOf(":");
    const field = separator < 0 ? line : line.slice(0, separator);
    const rawValue = separator < 0 ? "" : line.slice(separator + 1);
    const value = rawValue.startsWith(" ") ? rawValue.slice(1) : rawValue;

    if (field === "id") {
      id = value;
    } else if (field === "event") {
      type = value;
    } else if (field === "data") {
      data.push(value);
    }
  }

  if (data.length === 0) {
    return null;
  }

  let value: unknown;

  try {
    value = JSON.parse(data.join("\n"));
  } catch {
    throw invalidEvent();
  }

  if (!isSSEEvent(value) || value.run_id !== runId || value.event_id !== id || value.type !== type) {
    throw invalidEvent();
  }

  return value;
}

export type RunStreamOptions = {
  signal: AbortSignal;
  lastEventId?: string;
};

export async function* streamRunEvents(
  runId: string,
  options: RunStreamOptions,
): AsyncGenerator<RunEvent> {
  const headers = new Headers({
    Accept: "text/event-stream",
    "X-Request-ID": crypto.randomUUID(),
  });

  if (options.lastEventId) {
    headers.set("Last-Event-ID", options.lastEventId);
  }

  const timeout = new AbortController();
  const signal = AbortSignal.any([options.signal, timeout.signal]);
  let timer = setTimeout(() => timeout.abort(), 20_000);
  let response: Response;

  try {
    response = await fetch(`/api/v1/runs/${encodeURIComponent(runId)}/events`, {
      headers,
      signal,
    });
  } catch (error) {
    if (options.signal.aborted) {
      throw error;
    }

    throw new ApiError("Mất kết nối theo dõi tác vụ. Đang kết nối lại.", "NETWORK_ERROR", 0, undefined, true);
  } finally {
    clearTimeout(timer);
  }

  if (!response.ok) {
    let value: unknown;
    timer = setTimeout(() => timeout.abort(), 10_000);

    try {
      value = await response.json();
    } catch {
      throw new ApiError("Không mở được luồng theo dõi tác vụ.", "HTTP_ERROR", response.status);
    } finally {
      clearTimeout(timer);
    }

    if (isAPIErrorResponse(value)) {
      throw new ApiError(value.error.message, value.error.code, response.status,
        value.request_id, value.error.retryable);
    }

    throw new ApiError("Không mở được luồng theo dõi tác vụ.", "HTTP_ERROR", response.status);
  }

  if (!response.headers.get("content-type")?.toLowerCase().startsWith("text/event-stream") || !response.body) {
    await response.body?.cancel();
    throw invalidEvent();
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  const seen = new Set<string>();
  let cursor = options.lastEventId;
  let buffer = "";
  let pendingCR = false;

  try {
    while (true) {
      timer = setTimeout(() => timeout.abort(), 45_000);
      const { done, value } = await reader.read();
      clearTimeout(timer);

      if (done) {
        return;
      }

      let chunk = decoder.decode(value, { stream: true });

      // Keep CRLF intact even when its two bytes arrive in separate chunks.
      if (pendingCR) {
        chunk = `\r${chunk}`;
        pendingCR = false;
      }

      if (chunk.endsWith("\r")) {
        pendingCR = true;
        chunk = chunk.slice(0, -1);
      }

      buffer += chunk.replace(/\r\n?/g, "\n");
      let boundary = buffer.indexOf("\n\n");

      while (boundary >= 0) {
        if (boundary > maxFrameLength) {
          throw invalidEvent();
        }

        const event = parseRunEventFrame(buffer.slice(0, boundary), runId);
        buffer = buffer.slice(boundary + 2);
        boundary = buffer.indexOf("\n\n");

        if (!event || seen.has(event.event_id) || isPreviousEvent(event.event_id, cursor)) {
          continue;
        }

        seen.add(event.event_id);
        cursor = event.event_id;
        yield event;

        if (event.type === "done") {
          return;
        }
      }

      if (buffer.length > maxFrameLength) {
        throw invalidEvent();
      }
    }
  } finally {
    clearTimeout(timer);
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

function isPreviousEvent(eventId: string, cursor?: string): boolean {
  if (!cursor) {
    return false;
  }

  const next = /^(.*:)?(\d+)$/.exec(eventId);
  const previous = /^(.*:)?(\d+)$/.exec(cursor);

  if (next && previous && next[1] === previous[1]) {
    return BigInt(next[2]) <= BigInt(previous[2]);
  }

  return eventId === cursor;
}

function invalidEvent(): ApiError {
  return new ApiError("Sự kiện theo dõi tác vụ không đúng hợp đồng dữ liệu.", "INVALID_EVENT");
}
