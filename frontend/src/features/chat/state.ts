import { isRunResponse, type CreateMessageRequest, type RunEvent, type RunResponse } from "@data-agent/contracts";

export type Result = NonNullable<RunResponse["result"]>;
export type Turn = {
  id: string;
  question: string;
  request: CreateMessageRequest;
  runId?: string;
  cursor?: string;
  status: RunResponse["status"] | "sending" | "unknown";
  finished: boolean;
  draft: string;
  tools: string[];
  charts: Result["charts"];
  artifacts: Result["artifacts"];
  pending: RunResponse["pending_input"];
  result: Result | null;
  error: string | null;
};

export function applyRun(turn: Turn, run: RunResponse): Turn {
  return { ...turn, runId: run.run_id, status: run.status,
    finished: ["succeeded", "failed", "cancelled"].includes(run.status),
    pending: run.pending_input, result: run.result, error: run.error?.message ?? null,
    draft: run.result?.text ?? turn.draft,
    charts: run.result?.charts ?? turn.charts, artifacts: run.result?.artifacts ?? turn.artifacts };
}

export function applyEvent(turn: Turn, event: RunEvent): Turn {
  if (event.run_id !== turn.runId || turn.finished ||
    (turn.cursor && sequence(event.event_id) <= sequence(turn.cursor))) {
    return turn;
  }

  const next = { ...turn, cursor: event.event_id };
  switch (event.type) {
    case "text_delta":
      return { ...next, draft: turn.draft + event.payload.text };
    case "status":
      return { ...next, status: event.payload };
    case "input_required":
      return { ...next, status: "waiting_input", pending: event.payload };
    case "tool_result":
      return { ...next, tools: [...turn.tools, `${event.payload.tool_name}: ${event.payload.status === "success" ? "hoàn tất" : "lỗi"}`].slice(-20) };
    case "chart_ready":
      return { ...next, charts: [...turn.charts.filter((chart) => chart.chart_id !== event.payload.chart_id), event.payload] };
    case "artifact_ready":
      return { ...next, artifacts: [...turn.artifacts.filter((artifact) => artifact.artifact_id !== event.payload.artifact_id), event.payload] };
    case "error":
      return { ...next, error: event.payload.message };
    case "done":
      return applyRun(next, event.payload);
  }
}

function sequence(id: string): number {
  return Number(id.slice(id.lastIndexOf(":") + 1));
}

export function restoreTurns(scope: string): Turn[] {
  try {
    const values: unknown = JSON.parse(sessionStorage.getItem(`data-agent.chat.${scope}`) ?? "[]");
    if (!Array.isArray(values)) {
      return [];
    }

    return values.filter((turn): turn is Turn => {
      if (!turn || typeof turn !== "object" || typeof turn.id !== "string" ||
          typeof turn.question !== "string" || !turn.request || turn.request.mode !== "analysis" ||
          typeof turn.draft !== "string" || typeof turn.finished !== "boolean" ||
          !["queued", "running", "waiting_input", "succeeded", "failed", "cancelled", "sending", "unknown"].includes(turn.status) ||
          !scope.endsWith(`:${turn.request.dataset_id}:${turn.request.input_version_id}:${turn.request.expected_revision}`) ||
          !Array.isArray(turn.tools) || !turn.tools.every((tool: unknown) => typeof tool === "string") ||
          !Array.isArray(turn.charts) || !Array.isArray(turn.artifacts)) {
        return false;
      }
      return isRunResponse({ session_id: "local", run_id: turn.runId ?? "pending", status: "succeeded",
        input_version_id: null, output_version_id: null, readiness: "not_applicable",
        result: turn.result ?? { text: "", metrics: {}, tables: [], charts: turn.charts, artifacts: turn.artifacts, warnings: [], suggested_next_steps: [] },
        error: null, pending_input: null });
    }).slice(-20).map((turn) => ({ ...turn,
      status: turn.status === "sending" ? "unknown" : turn.status,
      error: turn.status === "sending" ? "Chưa xác nhận được yêu cầu. Gửi lại cùng yêu cầu để kiểm tra." : turn.error }));
  } catch {
    return [];
  }
}
