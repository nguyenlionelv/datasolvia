import type { components } from "./sys-03.generated.js";

type Schemas = components["schemas"];

export type CreateSessionRequest = Schemas["CreateSessionRequest"];
export type SessionResponse = Schemas["SessionResponse"];
export type UploadAccepted = Schemas["UploadAccepted"];
export type DatasetResponse = Schemas["DatasetResponse"];
export type RunResponse = Schemas["RunResponse"];
export type TableData = Schemas["TableData"];
export type TableColumn = Schemas["TableColumn"];
export type ToolError = Schemas["ToolError"];
export type APIErrorResponse = Schemas["APIErrorResponse"];

export const CSV_LIMIT_BYTES = 10_000_000;
export const CSV_MAX_ROWS = 50_000;
export const CSV_MAX_COLUMNS = 100;

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function identifier(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0 && value.length <= 128;
}

function count(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function strings(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}

function scalar(value: unknown): boolean {
  return value === null || typeof value === "string" || typeof value === "boolean"
    || (typeof value === "number" && Number.isFinite(value));
}

function scalarMap(value: unknown): boolean {
  return record(value) && Object.values(value).every(scalar);
}

function columns(value: unknown): value is TableColumn[] {
  return Array.isArray(value) && value.length <= CSV_MAX_COLUMNS && value.every((item) =>
    record(item) && typeof item.name === "string" && item.name.length > 0
    && typeof item.dtype === "string" && item.dtype.length > 0,
  ) && new Set(value.map((item) => item.name)).size === value.length;
}

export function isToolError(value: unknown): value is ToolError {
  return record(value) && identifier(value.code) && typeof value.message === "string"
    && typeof value.retryable === "boolean";
}

export function isAPIErrorResponse(value: unknown): value is APIErrorResponse {
  return record(value) && identifier(value.request_id) && isToolError(value.error);
}

export function isSessionResponse(value: unknown): value is SessionResponse {
  return record(value) && identifier(value.session_id)
    && (value.dataset_id === null || identifier(value.dataset_id));
}

export function isUploadAccepted(value: unknown): value is UploadAccepted {
  return record(value) && identifier(value.session_id)
    && identifier(value.dataset_id) && identifier(value.run_id);
}

export function isTableData(value: unknown): value is TableData {
  if (!record(value) || !identifier(value.table_id) || !identifier(value.dataset_version_id)
    || typeof value.title !== "string" || !columns(value.columns)
    || !Array.isArray(value.rows) || !count(value.total_rows)
    || !(value.artifact_ref === null || identifier(value.artifact_ref))
    || !scalarMap(value.sampling)) {
    return false;
  }

  const names = value.columns.map((column) => column.name);
  const validPagination = (value.offset === null && value.limit === null)
    || (count(value.offset) && count(value.limit) && value.limit > 0);

  return validPagination && value.rows.length <= value.total_rows
    && value.rows.every((row) => record(row)
      && Object.keys(row).length === names.length
      && names.every((name) => Object.hasOwn(row, name) && scalar(row[name])));
}

export function isDatasetResponse(value: unknown): value is DatasetResponse {
  if (!record(value) || !identifier(value.dataset_id) || !identifier(value.import_run_id)
    || typeof value.filename !== "string" || value.filename.length === 0
    || !count(value.size_bytes) || value.size_bytes > CSV_LIMIT_BYTES
    || !count(value.revision) || !columns(value.columns)) {
    return false;
  }

  const datasetColumns = value.columns;

  if (value.status === "ready") {
    return identifier(value.current_version_id) && count(value.row_count)
      && value.row_count <= CSV_MAX_ROWS && count(value.column_count)
      && value.column_count > 0 && value.column_count <= CSV_MAX_COLUMNS
      && value.column_count === value.columns.length && isTableData(value.preview)
      && value.preview.dataset_version_id === value.current_version_id
      && value.preview.total_rows === value.row_count
      && value.preview.columns.length === value.columns.length
      && value.preview.columns.every((column, index) =>
        column.name === datasetColumns[index].name && column.dtype === datasetColumns[index].dtype)
      && value.error === null;
  }

  const pendingData = value.current_version_id === null && value.row_count === null
    && value.column_count === null && value.columns.length === 0 && value.preview === null;

  return pendingData && ((value.status === "importing" && value.error === null)
    || (value.status === "failed" && isToolError(value.error)));
}

function runResult(value: unknown): boolean {
  if (!record(value) || typeof value.text !== "string" || !scalarMap(value.metrics)
    || !Array.isArray(value.tables) || !value.tables.every(isTableData)
    || !Array.isArray(value.charts) || !Array.isArray(value.artifacts)
    || !Array.isArray(value.warnings) || !strings(value.suggested_next_steps)) {
    return false;
  }

  return value.charts.every((chart) => record(chart) && identifier(chart.chart_id)
    && identifier(chart.dataset_version_id) && typeof chart.title === "string"
    && typeof chart.summary === "string" && strings(chart.columns) && strings(chart.group_by)
    && identifier(chart.figure_json_ref) && strings(chart.image_artifact_ids)
    && scalarMap(chart.sampling) && scalarMap(chart.aggregation))
    && value.artifacts.every((artifact) => record(artifact) && identifier(artifact.artifact_id)
      && identifier(artifact.run_id) && identifier(artifact.dataset_version_id)
      && typeof artifact.kind === "string" && typeof artifact.filename === "string"
      && typeof artifact.mime_type === "string" && count(artifact.size_bytes)
      && typeof artifact.sha256 === "string" && typeof artifact.download_url === "string")
    && value.warnings.every((warning) => record(warning) && typeof warning.code === "string"
      && typeof warning.message === "string" && strings(warning.columns));
}

export function isRunResponse(value: unknown): value is RunResponse {
  if (!record(value) || !identifier(value.session_id) || !identifier(value.run_id)
    || !(value.input_version_id === null || identifier(value.input_version_id))
    || !(value.output_version_id === null || identifier(value.output_version_id))
    || typeof value.readiness !== "string"
    || !["ready", "needs_attention", "not_applicable"].includes(value.readiness)) {
    return false;
  }

  if (value.status === "succeeded") {
    return runResult(value.result) && value.error === null && value.pending_input === null;
  }

  if (value.result !== null || value.output_version_id !== null || value.readiness !== "not_applicable") {
    return false;
  }

  if (value.status === "failed") {
    return isToolError(value.error) && value.pending_input === null;
  }

  if (value.error !== null) {
    return false;
  }

  if (value.status === "waiting_input") {
    return record(value.pending_input) && identifier(value.pending_input.question_id)
      && typeof value.pending_input.question === "string" && value.pending_input.question.length > 0;
  }

  return typeof value.status === "string" && ["queued", "running", "cancelled"].includes(value.status)
    && value.pending_input === null;
}
