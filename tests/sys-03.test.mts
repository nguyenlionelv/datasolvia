import assert from "node:assert/strict";
import { createServer, request as httpRequest, type IncomingMessage, type ServerResponse } from "node:http";
import { Readable } from "node:stream";
import test, { type TestContext } from "node:test";
import { buildApp } from "../backend/src/app.ts";
import { readConfig } from "../backend/src/config.ts";
import { ApiError, createSession, getDataset, getRun, uploadDataset } from "../frontend/src/api/client.ts";
import { validateCsvFile } from "../frontend/src/features/upload/index.ts";

const nativeFetch = globalThis.fetch;
const maxBytes = 10_000_000;
const csv = "customer_id,age,churn\r\nC001,32,0\r\nC002,48,1\r\nC003,25,0\r\n";
const session = { session_id: "session-03", dataset_id: null };
const accepted = { session_id: session.session_id, dataset_id: "dataset-03", run_id: "run-03" };
const columns = [
  { name: "customer_id", dtype: "string" },
  { name: "age", dtype: "integer" },
  { name: "churn", dtype: "integer" },
];
const importing = {
  dataset_id: accepted.dataset_id,
  import_run_id: accepted.run_id,
  status: "importing",
  filename: "customers.csv",
  size_bytes: Buffer.byteLength(csv),
  current_version_id: null,
  revision: 0,
  row_count: null,
  column_count: null,
  columns: [],
  preview: null,
  error: null,
};
const ready = {
  ...importing,
  status: "ready",
  current_version_id: "version-03",
  revision: 1,
  row_count: 3,
  column_count: 3,
  columns,
  preview: {
    table_id: "preview-03",
    dataset_version_id: "version-03",
    title: "Preview customers.csv",
    columns,
    rows: [
      { customer_id: "C001", age: 32, churn: 0 },
      { customer_id: "C002", age: 48, churn: 1 },
      { customer_id: "C003", age: 25, churn: 0 },
    ],
    total_rows: 3,
    artifact_ref: null,
    sampling: { mode: "full" },
    offset: 0,
    limit: 20,
  },
};
const queued = {
  session_id: session.session_id,
  run_id: accepted.run_id,
  status: "queued",
  input_version_id: null,
  output_version_id: null,
  readiness: "not_applicable",
  result: null,
  error: null,
  pending_input: null,
};
const succeeded = {
  ...queued,
  status: "succeeded",
  output_version_id: ready.current_version_id,
  result: {
    text: "CSV đã được kiểm tra và công bố phiên bản đầu tiên.",
    metrics: {},
    tables: [],
    charts: [],
    artifacts: [],
    warnings: [],
    suggested_next_steps: [],
  },
};

function json(response: ServerResponse, body: unknown, status = 200) {
  response.writeHead(status, { "content-type": "application/json" });
  response.end(JSON.stringify(body));
}

async function stub(context: TestContext,
  handler: (request: IncomingMessage, response: ServerResponse) => void | Promise<void>) {
  const server = createServer((request, response) => {
    Promise.resolve(handler(request, response)).catch((error) => {
      response.destroy(error instanceof Error ? error : new Error(String(error)));
    });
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

function backend(context: TestContext, aiServiceUrl: string, timeoutMs = 2_000) {
  const app = buildApp({
    config: readConfig({ AI_SERVICE_URL: aiServiceUrl }),
    logger: false,
    aiServiceTimeoutMs: timeoutMs,
  });
  context.after(() => app.close());
  return app;
}

async function readBody(request: IncomingMessage) {
  const chunks: Buffer[] = [];
  for await (const chunk of request) {
    chunks.push(Buffer.from(chunk));
  }
  return Buffer.concat(chunks);
}

function multipart(options: {
  filename?: string;
  content?: string | Buffer;
  sessionId?: string | null;
  extra?: string;
  includeFile?: boolean;
} = {}) {
  const boundary = "sys03-fixture-boundary";
  const parts: Buffer[] = [];
  if (options.sessionId !== null) {
    parts.push(Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="session_id"\r\n\r\n${options.sessionId ?? session.session_id}\r\n`));
  }
  if (options.includeFile !== false) {
    parts.push(Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${options.filename ?? "customers.csv"}"\r\nContent-Type: text/csv\r\n\r\n`));
    parts.push(Buffer.from(options.content ?? csv));
    parts.push(Buffer.from("\r\n"));
  }
  if (options.extra) {
    parts.push(Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="unexpected"\r\n\r\n${options.extra}\r\n`));
  }
  parts.push(Buffer.from(`--${boundary}--\r\n`));
  return {
    headers: {
      "content-type": `multipart/form-data; boundary=${boundary}`,
      "idempotency-key": "upload-sys03",
      "x-request-id": "request-sys03",
    },
    payload: Buffer.concat(parts),
  };
}

test("SYS03 sessions validate requests and preserve caller identity", async (context) => {
  const requests: { method?: string; url?: string; headers: IncomingMessage["headers"]; body: string }[] = [];
  const url = await stub(context, async (request, response) => {
    requests.push({ method: request.method, url: request.url, headers: request.headers, body: (await readBody(request)).toString() });
    json(response, session, request.method === "POST" ? 201 : 200);
  });
  const app = backend(context, url);
  const response = await app.inject({
    method: "POST", url: "/api/v1/sessions", payload: {},
    headers: { "idempotency-key": "create-sys03", "x-request-id": "session-request-03" },
  });
  assert.equal(response.statusCode, 201);
  assert.deepEqual(response.json(), session);
  assert.equal(requests[0].url, "/internal/v1/sessions");
  assert.equal(requests[0].headers["idempotency-key"], "create-sys03");
  assert.equal(requests[0].headers["x-request-id"], "session-request-03");
  assert.deepEqual(JSON.parse(requests[0].body), {});
  assert.equal(response.headers["x-request-id"], "session-request-03");
  const loaded = await app.inject(`/api/v1/sessions/${session.session_id}`);
  assert.equal(loaded.statusCode, 200);
  assert.deepEqual(loaded.json(), session);

  for (const input of [
    { payload: {}, headers: {} },
    { payload: { dataset_id: "" }, headers: { "idempotency-key": "valid" } },
    { payload: { project_name: "Unagreed field" }, headers: { "idempotency-key": "valid" } },
  ]) {
    const invalid = await app.inject({ method: "POST", url: "/api/v1/sessions", ...input });
    assert.equal(invalid.statusCode, 400);
    assert.equal(invalid.json().error.code, "INVALID_REQUEST");
  }
  assert.equal(requests.length, 2, "invalid session requests must not reach AI Service");
});

test("SYS03 upload streams CSV with the same multipart boundary and returns only acceptance", async (context) => {
  let body = Buffer.alloc(0);
  let headers: IncomingMessage["headers"] = {};
  const url = await stub(context, async (request, response) => {
    assert.equal(request.url, "/internal/v1/datasets");
    headers = request.headers;
    body = await readBody(request);
    json(response, accepted, 202);
  });
  const app = backend(context, url);
  const input = multipart({ filename: "Customers.CSV" });
  const response = await app.inject({ method: "POST", url: "/api/v1/datasets", ...input });
  assert.equal(response.statusCode, 202);
  assert.deepEqual(response.json(), accepted);
  assert.equal(response.json().status, undefined, "202 does not imply dataset readiness");
  assert.equal(headers["content-type"], input.headers["content-type"]);
  assert.equal(headers["x-request-id"], "request-sys03");
  assert.equal(headers["idempotency-key"], "upload-sys03");
  assert.ok(body.includes(Buffer.from(csv)), "CSV bytes must arrive unchanged");
  assert.match(body.toString(), /name="session_id"\r\n\r\nsession-03/);
});

test("SYS03 upload allows exactly 10,000,000 file bytes and rejects one more", async (context) => {
  const url = await stub(context, async (request, response) => {
    await readBody(request);
    json(response, accepted, 202);
  });
  const app = backend(context, url, 5_000);
  const exact = await app.inject({ method: "POST", url: "/api/v1/datasets", ...multipart({ content: Buffer.alloc(maxBytes, 65) }) });
  assert.equal(exact.statusCode, 202);
  const excess = multipart({ content: Buffer.alloc(maxBytes + 1, 65) });
  const oversized = await app.inject({ method: "POST", url: "/api/v1/datasets", headers: excess.headers, payload: Readable.from([excess.payload]) });
  assert.equal(oversized.statusCode, 413);
  assert.equal(oversized.json().error.code, "FILE_TOO_LARGE");
});

test("SYS03 invalid multipart and file input never returns accepted", async (context) => {
  const url = await stub(context, async (request, response) => {
    await readBody(request);
    json(response, accepted, 202);
  });
  const app = backend(context, url);
  const cases = [
    { name: "wrong extension", input: multipart({ filename: "customers.xlsx" }), status: 415 },
    { name: "empty file", input: multipart({ content: "" }), status: 400 },
    { name: "missing session", input: multipart({ sessionId: null }), status: 400 },
    { name: "missing file", input: multipart({ includeFile: false }), status: 400 },
    { name: "invalid session", input: multipart({ sessionId: " " }), status: 400 },
    { name: "extra field", input: multipart({ extra: "not allowed" }), status: 400 },
  ];
  for (const scenario of cases) {
    await context.test(scenario.name, async () => {
      const response = await app.inject({ method: "POST", url: "/api/v1/datasets", ...scenario.input });
      assert.equal(response.statusCode, scenario.status);
      assert.ok(response.json().error.code);
    });
  }
});

test("SYS03 pending dataset and run remain pending without fabricated metadata", async (context) => {
  const url = await stub(context, (request, response) => {
    json(response, request.url?.includes("/runs/") ? queued : importing);
  });
  const app = backend(context, url);
  const run = await app.inject(`/api/v1/runs/${accepted.run_id}`);
  assert.equal(run.statusCode, 200);
  assert.deepEqual(run.json(), queued);
  const dataset = await app.inject(`/api/v1/datasets/${accepted.dataset_id}`);
  assert.equal(dataset.statusCode, 200);
  assert.deepEqual(dataset.json(), importing);
  assert.equal(dataset.json().preview, null);
  assert.equal(dataset.json().current_version_id, null);
});

test("SYS03 ready dataset returns upstream schema and preview unchanged", async (context) => {
  const url = await stub(context, (_request, response) => json(response, ready));
  const app = backend(context, url);
  const response = await app.inject(`/api/v1/datasets/${accepted.dataset_id}`);
  assert.equal(response.statusCode, 200);
  assert.deepEqual(response.json(), ready);
});

test("SYS03 rejects inconsistent upstream resource identity and readiness", async (context) => {
  const cases = [
    { path: `/sessions/${session.session_id}`, body: { ...session, session_id: "other" } },
    { path: `/datasets/${accepted.dataset_id}`, body: { ...ready, dataset_id: "other" } },
    { path: `/datasets/${accepted.dataset_id}`, body: { ...ready, current_version_id: null } },
    { path: `/datasets/${accepted.dataset_id}`, body: { ...ready, row_count: 50_001 } },
    { path: `/datasets/${accepted.dataset_id}`, body: { ...ready, column_count: 100 } },
    { path: `/datasets/${accepted.dataset_id}`, body: { ...ready, preview: { ...ready.preview, dataset_version_id: "other" } } },
    { path: `/datasets/${accepted.dataset_id}`, body: { ...importing, preview: ready.preview } },
    { path: `/runs/${accepted.run_id}`, body: { ...queued, run_id: "other" } },
    { path: `/runs/${accepted.run_id}`, body: { ...queued, result: succeeded.result } },
    { path: `/runs/${accepted.run_id}`, body: { ...queued, status: ["running"] } },
    { path: `/runs/${accepted.run_id}`, body: { ...succeeded, readiness: ["ready"] } },
  ];
  for (const [index, scenario] of cases.entries()) {
    await context.test(`inconsistent upstream ${index + 1}`, async (subtest) => {
      const url = await stub(subtest, (_request, response) => json(response, scenario.body));
      const app = backend(subtest, url);
      const response = await app.inject(`/api/v1${scenario.path}`);
      assert.equal(response.statusCode, 502);
      assert.equal(response.json().error.code, "UPSTREAM_INVALID_RESPONSE");
    });
  }
});

test("SYS03 upload rejects an inconsistent accepted response or wrong HTTP status", async (context) => {
  for (const scenario of [
    { status: 200, body: accepted },
    { status: 202, body: { ...accepted, session_id: "wrong-session" } },
    { status: 202, body: { session_id: session.session_id, dataset_id: accepted.dataset_id } },
  ]) {
    await context.test(JSON.stringify(scenario), async (subtest) => {
      const url = await stub(subtest, async (request, response) => {
        await readBody(request);
        json(response, scenario.body, scenario.status);
      });
      const app = backend(subtest, url);
      const response = await app.inject({ method: "POST", url: "/api/v1/datasets", ...multipart() });
      assert.equal(response.statusCode, 502);
      assert.equal(response.json().error.code, "UPSTREAM_INVALID_RESPONSE");
    });
  }
});

test("SYS03 upstream errors preserve safe error details and caller request ID", async (context) => {
  const url = await stub(context, (_request, response) => json(response, {
    request_id: "upstream-internal-request",
    error: { code: "SESSION_BUSY", message: "Session còn tác vụ chưa kết thúc.", retryable: false },
  }, 409));
  const app = backend(context, url);
  const response = await app.inject({
    method: "POST", url: "/api/v1/sessions", payload: {},
    headers: { "idempotency-key": "busy-session", "x-request-id": "caller-request-03" },
  });
  assert.equal(response.statusCode, 409);
  assert.deepEqual(response.json(), {
    request_id: "caller-request-03",
    error: { code: "SESSION_BUSY", message: "Session còn tác vụ chưa kết thúc.", retryable: false },
  });
});

test("SYS03 failed CSV import remains a failed run with no published version", async (context) => {
  const error = { code: "CSV_ROW_LIMIT", message: "CSV vượt giới hạn 50.000 dòng.", retryable: false };
  const failed = { ...queued, status: "failed", error };
  const failedDataset = { ...importing, status: "failed", error };
  const url = await stub(context, (request, response) => {
    json(response, request.url?.includes("/runs/") ? failed : failedDataset);
  });
  const app = backend(context, url);
  const run = await app.inject(`/api/v1/runs/${accepted.run_id}`);
  assert.equal(run.statusCode, 200, "background import errors belong to run state, not a failed GET request");
  assert.deepEqual(run.json(), failed);
  const dataset = await app.inject(`/api/v1/datasets/${accepted.dataset_id}`);
  assert.equal(dataset.statusCode, 200);
  assert.equal(dataset.json().status, "failed");
  assert.equal(dataset.json().current_version_id, null);
  assert.equal(dataset.json().preview, null);
});

test("SYS03 early upload rejection is returned without waiting for upstream to consume the file", async (context) => {
  const url = await stub(context, (_request, response) => json(response, {
    request_id: "early-rejection",
    error: { code: "DATASET_LIMIT", message: "Không thể tiếp nhận file.", retryable: false },
  }, 413));
  const app = backend(context, url, 300);
  const response = await app.inject({
    method: "POST", url: "/api/v1/datasets", ...multipart({ content: Buffer.alloc(2_000_000, 65) }),
  });
  assert.equal(response.statusCode, 413);
  assert.equal(response.json().error.code, "DATASET_LIMIT");
});

test("SYS03 rejects invalid JSON, HTML success and unstructured upstream errors", async (context) => {
  for (const scenario of [
    { status: 200, contentType: "application/json", body: "{" },
    { status: 200, contentType: "text/html", body: "<html>secret upstream error</html>" },
    { status: 503, contentType: "application/json", body: JSON.stringify({ message: "secret host path" }) },
  ]) {
    await context.test(`${scenario.status} ${scenario.contentType} ${scenario.body.slice(0, 8)}`, async (subtest) => {
      const url = await stub(subtest, (_request, response) => {
        response.writeHead(scenario.status, { "content-type": scenario.contentType });
        response.end(scenario.body);
      });
      const app = backend(subtest, url);
      const response = await app.inject(`/api/v1/datasets/${accepted.dataset_id}`);
      assert.equal(response.statusCode, scenario.status === 503 ? 503 : 502);
      assert.doesNotMatch(response.body, /secret/);
    });
  }
});

test("SYS03 timeout covers both missing headers and an unfinished response body", async (context) => {
  for (const partialBody of [false, true]) {
    await context.test(partialBody ? "partial body" : "no response", async (subtest) => {
      const url = await stub(subtest, (_request, response) => {
        if (partialBody) {
          response.writeHead(200, { "content-type": "application/json" });
          response.write("{");
        }
      });
      const app = backend(subtest, url, 80);
      const response = await app.inject(`/api/v1/runs/${accepted.run_id}`);
      assert.equal(response.statusCode, 504);
      assert.equal(response.json().error.code, "UPSTREAM_TIMEOUT");
      assert.equal(response.json().error.retryable, true);
    });
  }
});

test("SYS03 disconnected upstream is reported without fabricated success", async (context) => {
  const url = await stub(context, (request) => { request.socket.destroy(); });
  const app = backend(context, url);
  const response = await app.inject(`/api/v1/datasets/${accepted.dataset_id}`);
  assert.equal(response.statusCode, 503);
  assert.equal(response.json().error.code, "UPSTREAM_UNAVAILABLE");
});

test("SYS03 upload forwards bytes before the browser finishes its file stream", async (context) => {
  let sawFile: (() => void) | undefined;
  const upstreamSawFile = new Promise<void>((resolve) => { sawFile = resolve; });
  const marker = "STREAMED_CSV_".repeat(6_000);
  const url = await stub(context, (request, response) => {
    request.on("data", (chunk) => {
      if (chunk.toString().includes("STREAMED_CSV_")) {
        sawFile?.();
      }
    });
    request.on("end", () => json(response, accepted, 202));
  });
  const app = backend(context, url);
  const appUrl = await app.listen({ host: "127.0.0.1", port: 0 });
  const form = multipart({ content: marker });
  const trailer = Buffer.from("\r\n--sys03-fixture-boundary--\r\n");
  const response = new Promise<{ status: number | undefined; body: string }>((resolve, reject) => {
    const request = httpRequest(new URL("/api/v1/datasets", appUrl), {
      method: "POST", headers: form.headers,
    }, (incoming) => {
      readBody(incoming).then((body) => resolve({ status: incoming.statusCode, body: body.toString() }), reject);
    });
    request.on("error", reject);
    request.write(form.payload.subarray(0, form.payload.length - trailer.length));
    Promise.race([
      upstreamSawFile,
      new Promise<never>((_resolve, rejectTimeout) => {
        const timer = setTimeout(() => rejectTimeout(new Error("Gateway buffered the complete CSV before forwarding")), 1_000);
        timer.unref();
      }),
    ]).then(() => request.end(trailer), (error) => request.destroy(error));
  });
  const result = await response;
  assert.equal(result.status, 202);
  assert.deepEqual(JSON.parse(result.body), accepted);
});

test("SYS03 frontend API traverses Backend and preserves the asynchronous import sequence", async (context) => {
  let completed = false;
  const upstreamPaths: string[] = [];
  const url = await stub(context, async (request, response) => {
    upstreamPaths.push(request.url ?? "");
    if (request.url === "/internal/v1/sessions") {
      await readBody(request);
      json(response, session, 201);
    } else if (request.url === "/internal/v1/datasets") {
      const body = (await readBody(request)).toString();
      assert.match(body, /customers.csv/);
      assert.ok(body.includes(csv));
      json(response, accepted, 202);
    } else if (request.url === `/internal/v1/runs/${accepted.run_id}`) {
      json(response, completed ? succeeded : queued);
    } else {
      json(response, completed ? ready : importing);
    }
  });
  const app = backend(context, url);
  const appUrl = await app.listen({ host: "127.0.0.1", port: 0 });
  const browserPaths: string[] = [];
  context.mock.method(globalThis, "fetch", (input: string | URL | Request, init?: RequestInit) => {
    if (typeof input === "string" && input.startsWith("/")) {
      browserPaths.push(input);
      return nativeFetch(new URL(input, appUrl), init);
    }
    return nativeFetch(input, init);
  });
  const created = await createSession({}, { idempotencyKey: "frontend-session-03" });
  const upload = await uploadDataset(new File([csv], "customers.csv", { type: "text/csv" }), created.session_id,
    { idempotencyKey: "frontend-upload-03" });
  assert.deepEqual(upload, accepted);
  assert.equal((await getRun(upload.run_id)).status, "queued");
  assert.equal((await getDataset(upload.dataset_id)).preview, null);
  completed = true;
  assert.equal((await getRun(upload.run_id)).output_version_id, "version-03");
  const dataset = await getDataset(upload.dataset_id);
  assert.equal(dataset.status, "ready");
  assert.deepEqual(dataset.preview?.rows, ready.preview.rows);
  assert.ok(browserPaths.every((path) => path.startsWith("/api/v1/")));
  assert.ok(upstreamPaths.every((path) => path.startsWith("/internal/v1/")));
  assert.equal(browserPaths.length, 6);
  assert.equal(upstreamPaths.length, 6);
});

test("SYS03 frontend validates file selection at exact decimal byte boundary", () => {
  assert.equal(validateCsvFile(new File([csv], "CUSTOMERS.CSV")), null);
  assert.match(validateCsvFile(new File([csv], "customers.xlsx")) ?? "", /csv/i);
  assert.ok(validateCsvFile(new File([], "empty.csv")));
  assert.equal(validateCsvFile(new File([new Uint8Array(maxBytes)], "limit.csv")), null);
  assert.ok(validateCsvFile(new File([new Uint8Array(maxBytes + 1)], "too-large.csv")));
});

test("SYS03 frontend surfaces upstream errors without substituting fixture data", async (context) => {
  context.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({
    request_id: "failed-request-03",
    error: { code: "UPSTREAM_UNAVAILABLE", message: "AI Service chưa sẵn sàng.", retryable: true },
  }), { status: 503, headers: { "content-type": "application/json" } }));
  await assert.rejects(getDataset(accepted.dataset_id), (error: unknown) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.code, "UPSTREAM_UNAVAILABLE");
    assert.equal(error.requestId, "failed-request-03");
    return true;
  });
});
