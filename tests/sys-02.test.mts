import assert from "node:assert/strict";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { mkdtemp, mkdir, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test, { type TestContext } from "node:test";
import { buildApp } from "../backend/src/app.ts";
import { loadConfig, readConfig } from "../backend/src/config.ts";
import { checkConnection } from "../frontend/src/api/health.ts";

const testsDirectory = path.dirname(fileURLToPath(import.meta.url));
const nativeFetch = globalThis.fetch;
const aiHealth = {
  status: "ok",
  service: "ai-service",
  stage: "scaffold",
};

async function startAIStub(
  context: TestContext,
  handler: (request: IncomingMessage, response: ServerResponse) => void,
) {
  const server = createServer(handler);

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
  return { server, url: `http://127.0.0.1:${address.port}` };
}

function jsonResponse(response: ServerResponse, body: unknown, status = 200) {
  response.writeHead(status, { "content-type": "application/json" });
  response.end(JSON.stringify(body));
}

function backend(context: TestContext, aiServiceUrl: string, options = {}) {
  const app = buildApp({
    config: readConfig({ AI_SERVICE_URL: aiServiceUrl }),
    logger: false,
    ...options,
  });

  context.after(() => app.close());
  return app;
}

test("health checks the AI endpoint and forwards the request ID", async (context) => {
  const observed: { path?: string; requestId?: string | string[] } = {};
  const stub = await startAIStub(context, (request, response) => {
    observed.path = request.url;
    observed.requestId = request.headers["x-request-id"];
    jsonResponse(response, aiHealth);
  });
  const app = backend(context, stub.url);
  const response = await app.inject({
    method: "GET",
    url: "/api/v1/health",
    headers: { "x-request-id": "sys02-health-request" },
  });

  assert.equal(response.statusCode, 200);
  assert.deepEqual(response.json(), {
    status: "ok",
    service: "backend",
    aiService: "reachable",
    stage: "scaffold",
  });
  assert.equal(observed.path, "/internal/v1/health");
  assert.equal(observed.requestId, "sys02-health-request");
  assert.equal(response.headers["x-request-id"], observed.requestId);
});

test("health generates a request ID when the caller omits it", async (context) => {
  let requestId: string | string[] | undefined;
  const stub = await startAIStub(context, (request, response) => {
    requestId = request.headers["x-request-id"];
    jsonResponse(response, aiHealth);
  });
  const app = backend(context, stub.url);
  const response = await app.inject("/api/v1/health");

  assert.equal(response.statusCode, 200);
  assert.equal(typeof requestId, "string");
  assert.ok(requestId);
  assert.equal(response.headers["x-request-id"], requestId);
});

test("health replaces invalid request IDs before forwarding them", async (context) => {
  let requestId: string | string[] | undefined;
  const stub = await startAIStub(context, (request, response) => {
    requestId = request.headers["x-request-id"];
    jsonResponse(response, aiHealth);
  });
  const app = backend(context, stub.url);
  const response = await app.inject({
    method: "GET",
    url: "/api/v1/health",
    headers: { "x-request-id": "invalid request id" },
  });

  assert.equal(response.statusCode, 200);
  assert.equal(typeof requestId, "string");
  assert.notEqual(requestId, "invalid request id");
  assert.equal(response.headers["x-request-id"], requestId);
});

test("health rejects unsuccessful and invalid AI responses", async (context) => {
  const cases = [
    { name: "upstream 503", status: 503, body: JSON.stringify(aiHealth) },
    { name: "upstream 204", status: 204, body: "" },
    {
      name: "HTML returned as success",
      status: 200,
      body: "<html>not health</html>",
    },
    { name: "invalid JSON", status: 200, body: "{" },
    { name: "null JSON", status: 200, body: "null" },
    {
      name: "wrong service",
      status: 200,
      body: JSON.stringify({ ...aiHealth, service: "other" }),
    },
    {
      name: "degraded status",
      status: 200,
      body: JSON.stringify({ ...aiHealth, status: "degraded" }),
    },
    {
      name: "missing stage",
      status: 200,
      body: JSON.stringify({ status: "ok", service: "ai-service" }),
    },
  ];

  for (const scenario of cases) {
    await context.test(scenario.name, async (subtest) => {
      const stub = await startAIStub(subtest, (_request, response) => {
        response.writeHead(scenario.status, { "content-type": "application/json" });
        response.end(scenario.body);
      });
      const app = backend(subtest, stub.url);
      const response = await app.inject("/api/v1/health");

      assert.equal(response.statusCode, 503);
      assert.deepEqual(response.json(), {
        status: "degraded",
        service: "backend",
        aiService: "unreachable",
        stage: "scaffold",
      });
    });
  }
});

test("health reports a disconnected AI service", async (context) => {
  const stub = await startAIStub(context, (request) => {
    request.socket.destroy();
  });
  const app = backend(context, stub.url);
  const response = await app.inject("/api/v1/health");

  assert.equal(response.statusCode, 503);
  assert.equal(response.json().aiService, "unreachable");
});

test("health times out an AI service that never responds", async (context) => {
  const stub = await startAIStub(context, () => {});
  const app = backend(context, stub.url, { aiServiceTimeoutMs: 50 });
  const response = await app.inject("/api/v1/health");

  assert.equal(response.statusCode, 503);
  assert.equal(response.json().aiService, "unreachable");
});

test("health timeout also covers an incomplete response body", async (context) => {
  const stub = await startAIStub(context, (_request, response) => {
    response.writeHead(200, { "content-type": "application/json" });
    response.write("{");
  });
  const app = backend(context, stub.url, { aiServiceTimeoutMs: 50 });
  const response = await app.inject("/api/v1/health");

  assert.equal(response.statusCode, 503);
  assert.equal(response.json().aiService, "unreachable");
});

test("configuration normalizes the AI URL and rejects invalid input", () => {
  assert.equal(
    readConfig({ AI_SERVICE_URL: "http://127.0.0.1:8000/" }).aiServiceUrl,
    "http://127.0.0.1:8000",
  );
  assert.equal(readConfig({ BACKEND_PORT: "3100" }).port, 3100);

  for (const value of ["0", "65536", "3.5", "invalid"]) {
    assert.throws(() => readConfig({ BACKEND_PORT: value }));
  }

  const invalidUrls = [
    "invalid",
    "file:///tmp/ai",
    "http://user:secret@localhost",
    "http://localhost?token=secret",
    "http://localhost#fragment",
  ];

  for (const value of invalidUrls) {
    assert.throws(() => readConfig({ AI_SERVICE_URL: value }));
  }

  assert.throws(() => readConfig({ HOST: " " }));
});

test("local configuration loads backend fields and preserves process overrides", async (context) => {
  const fixtureDirectory = await mkdtemp(path.join(testsDirectory, ".sys02-env-"));
  context.after(() => rm(fixtureDirectory, { recursive: true, force: true }));
  const envFile = path.join(fixtureDirectory, ".env");
  await writeFile(envFile, [
    "BACKEND_PORT=3101",
    "HOST=127.0.0.1",
    "AI_SERVICE_URL=http://127.0.0.1:8101/",
    "OPENAI_API_KEY=test-fixture-only",
  ].join("\n"));
  const backendKeys = ["HOST", "BACKEND_PORT", "AI_SERVICE_URL"] as const;
  const previousEnvironment = Object.fromEntries(
    backendKeys.map((key) => [key, process.env[key]]),
  );
  const previousModelKey = process.env.OPENAI_API_KEY;

  context.after(() => {
    for (const key of backendKeys) {
      if (previousEnvironment[key] === undefined) {
        delete process.env[key];
      } else {
        process.env[key] = previousEnvironment[key];
      }
    }
  });

  for (const key of backendKeys) {
    delete process.env[key];
  }

  assert.deepEqual(loadConfig(envFile), {
    host: "127.0.0.1",
    port: 3101,
    aiServiceUrl: "http://127.0.0.1:8101",
  });
  assert.equal(process.env.OPENAI_API_KEY === previousModelKey, true);
  process.env.BACKEND_PORT = "3201";
  assert.equal(loadConfig(envFile).port, 3201);
});

test("backend serves the React build while preserving API and asset 404s", async (context) => {
  const frontendDist = await mkdtemp(path.join(testsDirectory, ".sys02-static-"));
  context.after(() => rm(frontendDist, { recursive: true, force: true }));
  await mkdir(path.join(frontendDist, "assets"));
  await writeFile(
    path.join(frontendDist, "index.html"),
    "<!doctype html><title>SYS-02 React</title><div id=\"root\"></div>",
  );
  await writeFile(
    path.join(frontendDist, "assets", "app.js"),
    "globalThis.sys02 = true;",
  );
  const app = backend(context, "http://127.0.0.1:8000", { frontendDist });

  const index = await app.inject("/");
  assert.equal(index.statusCode, 200);
  assert.match(index.headers["content-type"] ?? "", /text\/html/);
  assert.match(index.body, /SYS-02 React/);

  const asset = await app.inject("/assets/app.js");
  assert.equal(asset.statusCode, 200);
  assert.match(asset.body, /globalThis\.sys02/);

  for (const url of ["/api", "/api/v1/missing", "/assets/missing.js"]) {
    const response = await app.inject(url);
    assert.equal(response.statusCode, 404, url);
    assert.doesNotMatch(response.body, /SYS-02 React/, url);
  }
});

test("frontend connection uses the backend and reflects changing AI health", async (context) => {
  let aiAvailable = true;
  let upstreamRequests = 0;
  const stub = await startAIStub(context, (_request, response) => {
    upstreamRequests++;
    jsonResponse(response, aiHealth, aiAvailable ? 200 : 503);
  });
  const app = backend(context, stub.url);
  const backendUrl = await app.listen({ host: "127.0.0.1", port: 0 });
  const browserRequests: string[] = [];

  context.mock.method(
    globalThis,
    "fetch",
    (input: string | URL | Request, init?: RequestInit) => {
      if (typeof input === "string" && input.startsWith("/")) {
        browserRequests.push(input);
        return nativeFetch(new URL(input, backendUrl), init);
      }

      return nativeFetch(input, init);
    },
  );

  assert.match(await checkConnection(), /React → Node\.js → FastAPI/);
  aiAvailable = false;
  await assert.rejects(checkConnection());
  aiAvailable = true;
  assert.match(await checkConnection(), /React → Node\.js → FastAPI/);
  assert.deepEqual(browserRequests, [
    "/api/v1/health",
    "/api/v1/health",
    "/api/v1/health",
  ]);
  assert.equal(upstreamRequests, 3);
});

test("frontend rejects success HTTP responses with inconsistent health", async (context) => {
  const cases = [
    {
      status: "ok",
      service: "backend",
      aiService: "unreachable",
      stage: "scaffold",
    },
    {
      status: "degraded",
      service: "backend",
      aiService: "reachable",
      stage: "scaffold",
    },
    { status: "ok", service: "other", aiService: "reachable", stage: "scaffold" },
    null,
  ];

  for (const body of cases) {
    context.mock.method(
      globalThis,
      "fetch",
      async () => new Response(JSON.stringify(body), {
        headers: { "content-type": "application/json" },
      }),
    );
    await assert.rejects(checkConnection());
    context.mock.restoreAll();
  }
});
