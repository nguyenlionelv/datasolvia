import json

from ai_service.schemas.artifacts import Artifact
from ai_service.schemas.charts import TableData
from ai_service.schemas.runs import RunResult


def merge_items(previous, incoming, key):
    return list({item[key]: item for item in [*previous, *incoming]}.values())


async def collect_result(state, result, store, context):
    payload = result.model_dump(mode="json")
    if result.status == "error":
        state["warnings"].append({"code": result.error.code, "message": result.error.message, "columns": []})
        return payload, []
    artifacts = []
    tables = []
    for reference in result.artifact_refs:
        resource = await store.artifact(reference, context)
        artifact = Artifact.model_validate(resource["artifact"]).model_dump(mode="json")
        artifacts.append(artifact)
        if resource["kind"] == "table":
            preview = resource["metadata"].get("preview")
            if preview is not None:
                tables.append(TableData.model_validate(preview).model_dump(mode="json"))
    data = payload["data"]
    charts = data.get("charts", [])
    if "chart" in data:
        charts = [data["chart"], *charts]
    tables = merge_items(tables, data.get("tables", []), "table_id")
    state["tables"] = merge_items(state["tables"], tables, "table_id")
    state["charts"] = merge_items(state["charts"], charts, "chart_id")
    state["artifacts"] = merge_items(state["artifacts"], artifacts, "artifact_id")
    state["metrics"].update({f"{result.tool_name}.{name}": value for name, value in result.metrics.items()})
    state["warnings"] = merge_items(state["warnings"], payload["warnings"], "code")
    # Model chỉ nhận preview và tham chiếu, không nhận toàn bộ bảng hoặc figure JSON
    model_payload = {**payload, "tables": [{**table, "rows": table["rows"][:5]} for table in tables]}
    events = [("chart_ready", chart) for chart in charts]
    events.extend(("artifact_ready", artifact) for artifact in artifacts)
    return model_payload, events


def final_result(state):
    return RunResult(text=state["text"], metrics=state["metrics"], tables=state["tables"],
                     charts=state["charts"], artifacts=state["artifacts"],
                     warnings=state["warnings"], suggested_next_steps=[])


def bounded_json(value, limit=7000):
    def encode(payload):
        return json.dumps(payload, ensure_ascii=False, allow_nan=False)

    def fits(encoded):
        return len(encoded.encode("utf-8")) <= limit

    encoded = encode(value)
    if fits(encoded):
        return encoded

    compact = {key: value[key] for key in ("tool_name", "status") if key in value}
    compact["preview_omitted"] = True
    if "error" in value:
        # Giữ mã lỗi và cờ retry để model còn căn cứ sửa tham số
        compact["error"] = {**value["error"], "message": ""}
    if not fits(encode(compact)):
        raise ValueError("Giới hạn JSON quá nhỏ để giữ thông tin tool và mã lỗi")

    for key in ("metrics", "warnings", "artifact_refs"):
        if key in value:
            candidate = {**compact, key: value[key]}
            if fits(encode(candidate)):
                compact = candidate

    if "error" in compact:
        message = value["error"]["message"]
        start, end = 0, len(message)
        # Đo sau JSON encode vì Unicode và ký tự escape có độ dài byte khác nhau
        while start < end:
            middle = (start + end + 1) // 2
            compact["error"]["message"] = message[:middle]
            if fits(encode(compact)):
                start = middle
            else:
                end = middle - 1
        compact["error"]["message"] = message[:start]
    return encode(compact)
