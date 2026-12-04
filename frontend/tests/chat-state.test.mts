import assert from "node:assert/strict";
import test from "node:test";
import type { RunResponse } from "@data-agent/contracts";
import { applyEvent, applyRun, restoreTurns, type Turn } from "../src/features/chat/state.ts";

function turn(overrides: Partial<Turn> = {}): Turn {
  return { id: "request-1", question: "Phân tích tuổi", request: {
    text: "Phân tích tuổi", dataset_id: "dataset-1", input_version_id: "version-1", expected_revision: 0, mode: "analysis",
  }, runId: "run-1", status: "running", finished: false, draft: "", tools: [], charts: [], artifacts: [],
  pending: null, result: null, error: null, ...overrides };
}

test("SSE replay skips duplicate and older deltas and rejects another run", () => {
  const first = applyEvent(turn(), { event_id: "run-1:2", run_id: "run-1", type: "text_delta", payload: { text: "Dữ liệu" } });
  assert.equal(applyEvent(first, { event_id: "run-1:2", run_id: "run-1", type: "text_delta", payload: { text: "lặp" } }), first);
  assert.equal(applyEvent(first, { event_id: "run-1:1", run_id: "run-1", type: "text_delta", payload: { text: "cũ" } }), first);
  assert.equal(applyEvent(first, { event_id: "run-2:9", run_id: "run-2", type: "text_delta", payload: { text: "khác" } }), first);
  assert.equal(first.draft, "Dữ liệu");
});

test("terminal status waits for done, then canonical result replaces the draft", () => {
  const status = applyEvent(turn({ draft: "bản nháp " }), { event_id: "run-1:3", run_id: "run-1", type: "status", payload: "succeeded" });
  assert.equal(status.finished, false);
  const run: RunResponse = { session_id: "session-1", run_id: "run-1", status: "succeeded",
    input_version_id: "version-1", output_version_id: null, readiness: "not_applicable", pending_input: null, error: null,
    result: { text: "Kết quả cuối", metrics: { rows: 12 }, tables: [], charts: [], artifacts: [], warnings: [], suggested_next_steps: [] } };
  const done = applyEvent(status, { event_id: "run-1:4", run_id: "run-1", type: "done", payload: run });
  assert.equal(done.draft, "Kết quả cuối");
  assert.equal(done.finished, true);
  assert.equal(done.result?.metrics.rows, 12);
  assert.equal(applyEvent(done, { event_id: "run-1:5", run_id: "run-1", type: "text_delta", payload: { text: "muộn" } }), done);
});

test("waiting input remains resumable in the same run", () => {
  const waiting = applyEvent(turn(), { event_id: "run-1:4", run_id: "run-1", type: "input_required",
    payload: { question_id: "question-1", question: "Bạn muốn phân tích cột nào?" } });
  assert.equal(waiting.finished, false);
  assert.equal(waiting.pending?.question_id, "question-1");
  const resumed = applyRun(waiting, { session_id: "session-1", run_id: "run-1", status: "queued",
    input_version_id: "version-1", output_version_id: null, readiness: "not_applicable", result: null, error: null, pending_input: null });
  assert.equal(resumed.runId, "run-1");
  assert.equal(resumed.pending, null);
  assert.equal(resumed.cursor, "run-1:4");
});

test("local restore is scoped to dataset/version and keeps uncertain request ID", () => {
  const scope = "session-1:dataset-1:version-1:0";
  const items = new Map([[`data-agent.chat.${scope}`, JSON.stringify([turn({ status: "sending", runId: undefined })])]]);
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (key: string) => items.get(key) ?? null } });
  const restored = restoreTurns(scope);
  assert.equal(restored[0].status, "unknown");
  assert.equal(restored[0].id, "request-1");
  assert.deepEqual(restoreTurns("session-2:dataset-2:version-2:0"), []);
  items.set(`data-agent.chat.${scope}`, JSON.stringify([turn({ request: { ...turn().request, dataset_id: "wrong-dataset" } })]));
  assert.deepEqual(restoreTurns(scope), []);
  items.set(`data-agent.chat.${scope}`, "invalid JSON");
  assert.deepEqual(restoreTurns(scope), []);
});
