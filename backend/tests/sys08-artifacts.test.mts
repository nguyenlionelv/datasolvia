import assert from "node:assert/strict";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import test, { type TestContext } from "node:test";
import { buildApp } from "../src/app.ts";
import { readConfig } from "../src/config.ts";

async function setup(
  context: TestContext,
  handler: (request: IncomingMessage, response: ServerResponse) => void,
) {
  const server = createServer(handler);
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  assert.ok(address && typeof address === "object");
  const app = buildApp({
    config: readConfig({ AI_SERVICE_URL: `http://127.0.0.1:${address.port}` }),
    logger: false,
    aiServiceTimeoutMs: 1_000,
  });
  context.after(async () => {
    app.server.closeAllConnections();
    await app.close();
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
  });
  return app;
}

test("SYS08 artifact relay preserves bytes, MIME and request identity", async (context) => {
  const fixtures = [
    { mime: "application/json", body: Buffer.from('{"data":[{"x":[1],"y":[2]}],"layout":{}}'), disposition: "inline" },
    { mime: "image/png", body: Buffer.from([137, 80, 78, 71, 13, 10, 26, 10, 0, 255]), disposition: "inline" },
    { mime: "image/svg+xml", body: Buffer.from('<svg xmlns="http://www.w3.org/2000/svg"/>'), disposition: "attachment" },
    { mime: "text/csv; charset=utf-8", body: Buffer.from("tuổi,nhãn\n23,1\n"), disposition: "attachment" },
  ];
  for (const fixture of fixtures) {
    await context.test(fixture.mime, async (subtest) => {
      const app = await setup(subtest, (request, response) => {
        assert.equal(request.url, "/internal/v1/artifacts/artifact-unit");
        assert.equal(request.headers["x-request-id"], "download-unit");
        response.writeHead(200, {
          "content-type": fixture.mime,
          "content-disposition": `${fixture.mime === "image/svg+xml" ? "inline" : fixture.disposition}; filename="result"`,
          "content-length": fixture.body.length,
          "x-private-path": "host-only",
        });
        response.write(fixture.body.subarray(0, 4));
        response.end(fixture.body.subarray(4));
      });
      const result = await app.inject({
        url: "/api/v1/artifacts/artifact-unit",
        headers: { "x-request-id": "download-unit" },
      });
      assert.equal(result.statusCode, 200);
      assert.deepEqual(result.rawPayload, fixture.body);
      assert.equal(result.headers["content-type"], fixture.mime);
      assert.equal(result.headers["content-length"], String(fixture.body.length));
      assert.match(result.headers["content-disposition"] ?? "", new RegExp(`^${fixture.disposition}`));
      assert.equal(result.headers["x-content-type-options"], "nosniff");
      assert.equal(result.headers["x-private-path"], undefined);
    });
  }
});

test("SYS08 artifact relay rejects invalid MIME and returns contract errors with caller identity", async (context) => {
  for (const fixture of [
    { status: 200, mime: "text/html", body: "<html>host-only</html>", expected: 502, code: "UPSTREAM_INVALID_RESPONSE" },
    { status: 500, mime: "text/plain", body: "host-only", expected: 502, code: "UPSTREAM_INVALID_RESPONSE" },
    { status: 404, mime: "application/json", body: JSON.stringify({
      request_id: "upstream-private-id",
      error: { code: "ARTIFACT_NOT_FOUND", message: "Không tìm thấy file.", retryable: false },
    }), expected: 404, code: "ARTIFACT_NOT_FOUND" },
  ]) {
    await context.test(`${fixture.status} ${fixture.mime}`, async (subtest) => {
      const app = await setup(subtest, (_request, response) => {
        response.writeHead(fixture.status, { "content-type": fixture.mime });
        response.end(fixture.body);
      });
      const result = await app.inject({
        url: "/api/v1/artifacts/missing-unit",
        headers: { "x-request-id": "caller-unit" },
      });
      assert.equal(result.statusCode, fixture.expected);
      assert.equal(result.json().error.code, fixture.code);
      assert.equal(result.json().request_id, "caller-unit");
      assert.doesNotMatch(result.body, /host-only|upstream-private-id/);
    });
  }
});

test("SYS08 artifact relay streams before download completes and releases upstream on browser disconnect", async (context) => {
  let release: (() => void) | undefined;
  const released = new Promise<void>((resolve) => { release = resolve; });
  const app = await setup(context, (_request, response) => {
    response.once("close", () => release?.());
    response.writeHead(200, { "content-type": "application/json", "content-disposition": "inline" });
    response.write('{"data":[');
  });
  const address = await app.listen({ host: "127.0.0.1", port: 0 });
  const controller = new AbortController();
  const response = await fetch(`${address}/api/v1/artifacts/figure-unit`, { signal: controller.signal });
  const reader = response.body!.getReader();
  const first = await reader.read();
  assert.equal(new TextDecoder().decode(first.value), '{"data":[');
  controller.abort();
  await reader.cancel().catch(() => undefined);
  await Promise.race([
    released,
    new Promise<never>((_resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("Artifact upstream was not released")), 1_000);
      timer.unref();
    }),
  ]);
});

test("SYS08 artifact rejects unexpected query parameters before reaching upstream", async (context) => {
  let requests = 0;
  const app = await setup(context, (_request, response) => {
    requests += 1;
    response.end();
  });
  const response = await app.inject({ url: "/api/v1/artifacts/id?path=private" });
  assert.equal(response.statusCode, 400);
  assert.equal(requests, 0);
});
