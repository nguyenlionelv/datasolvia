import assert from "node:assert/strict";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import test, { type TestContext } from "node:test";
import { buildApp } from "../backend/src/app.ts";
import { readConfig } from "../backend/src/config.ts";
import { cancelRun, submitRunInput } from "../frontend/src/api/client.ts";
import { parseRunEventFrame, streamRunEvents } from "../frontend/src/api/events.ts";

const nativeFetch = globalThis.fetch;
const runId = "run-04";
const sessionId = "session-04";
const accepted = { run_id: runId, session_id: sessionId };
const running = {
  ...accepted,
  status: "running",
  input_version_id: null,
  output_version_id: null,
  readiness: "not_applicable",
  result: null,
  error: null,
  pending_input: null,
};
const cancelled = { ...running, status: "cancelled" };

function json(response: ServerResponse, body: unknown, status = 200) {
  response.writeHead(status, { "content-type": "application/json" });
  response.end(JSON.stringify(body));
}

function frame(eventId: string, type: string, payload: unknown) {
  const event = { event_id: eventId, run_id: runId, type, payload };
  return `id: ${eventId}\r\nevent: ${type}\r\ndata: ${JSON.stringify(event)}\r\n\r\n`;
}

async function readBody(request: IncomingMessage) {
  const chunks: Buffer[] = [];
  for await (const chunk of request) {
    chunks.push(Buffer.from(chunk));
  }
  return Buffer.concat(chunks).toString("utf8");
}

async function stub(
  context: TestContext,
  handler: (request: IncomingMessage, response: ServerResponse) => void | Promise<void>,
) {
  const server = createServer((request, response) => {
    Promise.resolve(handler(request, response)).catch((error) => response.destroy(error));
  });
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  context.after(async () => {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => {
      server.close((error) => error ? reject(error) : resolve());
    });
  });
  const address = server.address();
  assert.ok(address && typeof address === "object");
  return `http://127.0.0.1:${address.port}`;
}

function backend(context: TestContext, upstream: string) {
  const app = buildApp({
    config: readConfig({ AI_SERVICE_URL: upstream }),
    logger: false,
    aiServiceTimeoutMs: 2_000,
  });
  context.after(async () => {
    app.server.closeAllConnections();
    await app.close();
  });
  return app;
}

function routeBrowserRequests(context: TestContext, backendUrl: string) {
  context.mock.method(globalThis, "fetch", (input: string | URL | Request, init?: RequestInit) => {
    const target = typeof input === "string" && input.startsWith("/")
      ? new URL(input, backendUrl)
      : input;
    return nativeFetch(target, init);
  });
}

test("SYS04 SSE preserves replay cursor, request identity and original event bytes", async (context) => {
  const body = `: heartbeat\r\n\r\n${frame("2", "status", "running")}${frame("3", "done", cancelled)}`;
  const upstream = await stub(context, (request, response) => {
    assert.equal(request.url, `/internal/v1/runs/${runId}/events`);
    assert.equal(request.headers["last-event-id"], "1");
    assert.equal(request.headers["x-request-id"], "sse-request-04");
    response.writeHead(200, { "content-type": "text/event-stream; charset=utf-8" });
    response.write(body.slice(0, 33));
    response.end(body.slice(33));
  });
  const app = backend(context, upstream);
  const response = await app.inject({
    url: `/api/v1/runs/${runId}/events`,
    headers: { "last-event-id": "1", "x-request-id": "sse-request-04" },
  });
  assert.equal(response.statusCode, 200);
  assert.match(response.headers["content-type"] ?? "", /^text\/event-stream/);
  assert.equal(response.headers["x-request-id"], "sse-request-04");
  assert.equal(response.body, body);
});

test("SYS04 SSE rejects HTML success and forwards sanitized upstream errors before streaming", async (context) => {
  const scenarios = [
    { status: 200, contentType: "text/html", body: "<html>private upstream path</html>", expected: 502 },
    {
      status: 409,
      contentType: "application/json",
      body: JSON.stringify({
        request_id: "internal-id",
        error: { code: "EVENT_CURSOR_INVALID", message: "Cursor không hợp lệ.", retryable: false },
      }),
      expected: 409,
    },
    { status: 500, contentType: "text/plain", body: "private upstream path", expected: 502 },
  ];
  for (const scenario of scenarios) {
    await context.test(`${scenario.status} ${scenario.contentType}`, async (subtest) => {
      const upstream = await stub(subtest, (_request, response) => {
        response.writeHead(scenario.status, { "content-type": scenario.contentType });
        response.end(scenario.body);
      });
      const response = await backend(subtest, upstream).inject({
        url: `/api/v1/runs/${runId}/events`,
        headers: { "x-request-id": "caller-04" },
      });
      assert.equal(response.statusCode, scenario.expected);
      assert.equal(response.json().request_id, "caller-04");
      assert.doesNotMatch(response.body, /private upstream path|internal-id/);
      if (scenario.expected === 409) {
        assert.equal(response.json().error.code, "EVENT_CURSOR_INVALID");
      }
    });
  }
});

test("SYS04 closing the browser stream releases upstream without cancelling the run", async (context) => {
  const paths: string[] = [];
  let notifyClosed: (() => void) | undefined;
  const closed = new Promise<void>((resolve) => { notifyClosed = resolve; });
  const upstream = await stub(context, (request, response) => {
    paths.push(request.url ?? "");
    response.on("close", () => notifyClosed?.());
    response.writeHead(200, { "content-type": "text/event-stream" });
    response.write(frame("1", "status", "running"));
  });
  const app = backend(context, upstream);
  const appUrl = await app.listen({ host: "127.0.0.1", port: 0 });
  const controller = new AbortController();
  const response = await nativeFetch(`${appUrl}/api/v1/runs/${runId}/events`, {
    signal: controller.signal,
  });
  const reader = response.body!.getReader();
  assert.ok((await reader.read()).value?.length);
  controller.abort();
  await reader.cancel().catch(() => undefined);
  await Promise.race([
    closed,
    new Promise<never>((_resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("SSE upstream was not released")), 2_000);
      timer.unref();
    }),
  ]);
  assert.deepEqual(paths, [`/internal/v1/runs/${runId}/events`]);
});

test("SYS04 cancellation remains running at acceptance and only final state confirms cancellation", async (context) => {
  const requests: { path: string; key: string | string[] | undefined; body: string }[] = [];
  const upstream = await stub(context, async (request, response) => {
    requests.push({
      path: request.url ?? "",
      key: request.headers["idempotency-key"],
      body: await readBody(request),
    });
    json(response, requests.length === 1 ? running : cancelled, requests.length === 1 ? 202 : 200);
  });
  const app = backend(context, upstream);
  const appUrl = await app.listen({ host: "127.0.0.1", port: 0 });
  routeBrowserRequests(context, appUrl);
  const options = { idempotencyKey: "cancel-request-04" };
  assert.equal((await cancelRun(runId, options)).status, "running");
  assert.equal((await cancelRun(runId, options)).status, "cancelled");
  assert.deepEqual(requests, [
    { path: `/internal/v1/runs/${runId}/cancel`, key: options.idempotencyKey, body: "" },
    { path: `/internal/v1/runs/${runId}/cancel`, key: options.idempotencyKey, body: "" },
  ]);
});

test("SYS04 answers preserve run and idempotency identity and surface question conflicts", async (context) => {
  const answer = { question_id: "question-04", answer: "Cột mục tiêu là churn." };
  const upstream = await stub(context, async (request, response) => {
    assert.equal(request.url, `/internal/v1/runs/${runId}/input`);
    assert.equal(request.headers["idempotency-key"], "answer-request-04");
    assert.deepEqual(JSON.parse(await readBody(request)), answer);
    json(response, accepted, 202);
  });
  const app = backend(context, upstream);
  const appUrl = await app.listen({ host: "127.0.0.1", port: 0 });
  routeBrowserRequests(context, appUrl);
  assert.deepEqual(await submitRunInput(runId, answer, { idempotencyKey: "answer-request-04" }), accepted);

  const conflictUpstream = await stub(context, (_request, response) => json(response, {
    request_id: "upstream-question",
    error: { code: "QUESTION_CONFLICT", message: "Câu hỏi đã thay đổi.", retryable: false },
  }, 409));
  const conflict = await backend(context, conflictUpstream).inject({
    method: "POST",
    url: `/api/v1/runs/${runId}/input`,
    headers: { "idempotency-key": "another-answer", "x-request-id": "answer-caller" },
    payload: answer,
  });
  assert.equal(conflict.statusCode, 409);
  assert.equal(conflict.json().error.code, "QUESTION_CONFLICT");
  assert.equal(conflict.json().request_id, "answer-caller");
});

test("SYS04 invalid mutation requests are rejected before reaching AI Service", async (context) => {
  let requests = 0;
  const upstream = await stub(context, (_request, response) => {
    requests += 1;
    json(response, accepted, 202);
  });
  const app = backend(context, upstream);
  const message = {
    text: "Thống kê dữ liệu",
    dataset_id: "dataset-04",
    input_version_id: "version-04",
    expected_revision: 1,
    mode: "analysis",
  };
  for (const input of [
    { url: `/runs/${runId}/input`, payload: { question_id: "q", answer: " " } },
    { url: `/runs/${runId}/input`, payload: { question_id: "q", answer: 123 } },
    { url: `/runs/${runId}/input`, payload: { question_id: "q", answer: ["churn"] } },
    { url: `/runs/${runId}/input`, payload: { question_id: "", answer: "churn" } },
    { url: `/runs/${runId}/input`, payload: { question_id: "q", answer: "churn", extra: true } },
    { url: `/runs/${runId}/cancel`, payload: { force: true } },
    { url: `/sessions/${sessionId}/messages`, payload: { ...message, expected_revision: -1 } },
    { url: `/sessions/${sessionId}/messages`, payload: { ...message, expected_revision: "1" } },
    { url: `/sessions/${sessionId}/messages`, payload: { ...message, text: ["Thống kê"] } },
    { url: `/sessions/${sessionId}/messages`, payload: { ...message, mode: "unknown" } },
    { url: `/sessions/${sessionId}/messages`, payload: { ...message, extra: true } },
  ]) {
    const response = await app.inject({
      method: "POST",
      url: `/api/v1${input.url}`,
      headers: { "idempotency-key": "invalid-request" },
      payload: input.payload,
    });
    assert.equal(response.statusCode, 400, input.url);
  }
  const missingKey = await app.inject({ method: "POST", url: `/api/v1/runs/${runId}/cancel` });
  assert.equal(missingKey.statusCode, 400);
  assert.equal(requests, 0);
});

test("SYS04 message submission returns acceptance without claiming Agent completion", async (context) => {
  const body = {
    text: "Thống kê dữ liệu",
    dataset_id: "dataset-04",
    input_version_id: "version-04",
    expected_revision: 1,
    mode: "analysis",
  };
  const upstream = await stub(context, async (request, response) => {
    assert.equal(request.url, `/internal/v1/sessions/${sessionId}/messages`);
    assert.deepEqual(JSON.parse(await readBody(request)), body);
    json(response, accepted, 202);
  });
  const response = await backend(context, upstream).inject({
    method: "POST",
    url: `/api/v1/sessions/${sessionId}/messages`,
    headers: { "idempotency-key": "message-request-04" },
    payload: body,
  });
  assert.equal(response.statusCode, 202);
  assert.deepEqual(response.json(), accepted);
  assert.equal(response.json().result, undefined);
});

test("SYS04 event parser rejects mismatched envelope identity and ignores heartbeat", () => {
  const event = parseRunEventFrame(frame("1", "status", "running"), runId);
  assert.equal(event?.type, "status");
  assert.equal(parseRunEventFrame(": heartbeat\r\n\r\n", runId), null);
  assert.throws(() => parseRunEventFrame(frame("1", "status", "running"), "another-run"));
  assert.throws(() => parseRunEventFrame(frame("1", "status", "running").replace("id: 1", "id: 2"), runId));
  assert.throws(() => parseRunEventFrame(frame("1", "status", "running").replace("event: status", "event: done"), runId));
});

test("SYS04 frontend stream handles fragmented UTF-8, removes replay duplicates and sends its cursor", async (context) => {
  const pending = { question_id: "question-04", question: "Cột mục tiêu là gì?" };
  const text = `${frame("1", "status", "running")}${frame("2", "input_required", pending)}`
    + `${frame("2", "input_required", pending)}${frame("3", "done", cancelled)}`;
  const bytes = new TextEncoder().encode(text);
  let cursor: string | null = null;
  context.mock.method(globalThis, "fetch", async (input: string, init?: RequestInit) => {
    assert.equal(input, `/api/v1/runs/${runId}/events`);
    cursor = new Headers(init?.headers).get("Last-Event-ID");
    let offset = 0;
    const body = new ReadableStream<Uint8Array>({
      pull(controller) {
        if (offset === bytes.length) {
          controller.close();
          return;
        }
        controller.enqueue(bytes.slice(offset, offset + 7));
        offset = Math.min(offset + 7, bytes.length);
      },
    });
    return new Response(body, { headers: { "content-type": "text/event-stream" } });
  });
  const events = [];
  for await (const event of streamRunEvents(runId, {
    signal: new AbortController().signal,
    lastEventId: "1",
  })) {
    events.push(event);
  }
  assert.equal(cursor, "1");
  assert.deepEqual(events.map((event) => event.event_id), ["2", "3"]);
  assert.deepEqual(events[0].payload, pending);
  assert.equal(events[1].type, "done");
});
