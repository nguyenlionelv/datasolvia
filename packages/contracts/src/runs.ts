import type { components } from "./generated.js";
import { isRunResponse, isToolError } from "./ingestion.js";

type Schemas = components["schemas"];

export type RunAccepted = Schemas["RunAccepted"];
export type SubmitInputRequest = Schemas["SubmitInputRequest"];
export type CreateMessageRequest = Schemas["CreateMessageRequest"];
export type RunEvent = Schemas["SSEEvent_ToolOutput_"];

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function identifier(value: unknown): value is string {
  return typeof value === "string" && value.length <= 128 && value.trim().length > 0;
}

export function isRunAccepted(value: unknown): value is RunAccepted {
  return record(value) && identifier(value.session_id) && identifier(value.run_id);
}

export function isSSEEvent(value: unknown): value is RunEvent {
  if (!record(value) || !identifier(value.event_id) || !identifier(value.run_id)) {
    return false;
  }

  const payload = value.payload;

  switch (value.type) {
    case "status":
      return typeof payload === "string"
        && ["queued", "running", "waiting_input", "succeeded", "failed", "cancelled"].includes(payload);
    case "input_required":
      return record(payload) && identifier(payload.question_id)
        && typeof payload.question === "string" && payload.question.trim().length > 0;
    case "text_delta":
      return record(payload) && typeof payload.text === "string";
    case "error":
      return isToolError(payload);
    case "done":
      return isRunResponse(payload) && payload.run_id === value.run_id
        && ["succeeded", "failed", "cancelled"].includes(payload.status);
    case "chart_ready":
    case "artifact_ready": {
      const result = {
        text: "", metrics: {}, tables: [], warnings: [], suggested_next_steps: [],
        charts: value.type === "chart_ready" ? [payload] : [],
        artifacts: value.type === "artifact_ready" ? [payload] : [],
      };
      return isRunResponse({
        session_id: "event-validation", run_id: value.run_id, status: "succeeded",
        input_version_id: null, output_version_id: null, readiness: "not_applicable",
        result, error: null, pending_input: null,
      }) && (value.type !== "artifact_ready" || (record(payload) && payload.run_id === value.run_id));
    }
    case "tool_result":
      return record(payload) && identifier(payload.tool_name) && identifier(payload.tool_call_id)
        && ((payload.status === "error" && isToolError(payload.error))
          || (payload.status === "success" && record(payload.data)));
    default:
      return false;
  }
}
