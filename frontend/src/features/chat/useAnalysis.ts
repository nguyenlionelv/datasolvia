import { useEffect, useRef, useState } from "react";
import type { DatasetResponse } from "@data-agent/contracts";
import { ApiError, cancelRun, createMessage, getRun, submitRunInput } from "../../api/client";
import { streamRunEvents } from "../../api/events";
import { applyEvent, applyRun, restoreTurns, type Turn } from "./state";

export function useAnalysis(sessionId: string | undefined, dataset: DatasetResponse | null) {
  const scope = `${sessionId ?? ""}:${dataset?.dataset_id ?? ""}:${dataset?.current_version_id ?? ""}:${dataset?.revision ?? 0}`;
  const [state, setState] = useState(() => ({ scope, turns: restoreTurns(scope) }));
  const [connection, setConnection] = useState("connecting");
  const [trackingError, setTrackingError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionPending, setActionPending] = useState(false);
  const [retry, setRetry] = useState(0);
  const currentScope = useRef(scope);
  currentScope.current = scope;
  const operation = useRef<AbortController | null>(null);
  const locked = useRef(false);
  const turns = state.scope === scope ? state.turns : [];
  const active = turns.find((turn) => !turn.finished);
  const runId = active?.runId;
  // Chờ đủ payload câu hỏi trước khi ngắt SSE, status có thể đến ở chunk trước
  const waiting = active?.status === "waiting_input" && active.pending !== null;
  const cursor = useRef<string | undefined>(undefined);
  const inputKey = useRef({ question: "", answer: "", key: "" });

  function update(id: string, change: (turn: Turn) => Turn) {
    if (currentScope.current === scope) {
      setState((previous) => previous.scope === scope
        ? { ...previous, turns: previous.turns.map((turn) => turn.id === id ? change(turn) : turn) }
        : previous);
    }
  }

  useEffect(() => {
    operation.current?.abort();
    locked.current = false;
    setActionPending(false);
    setActionError(null);
    setTrackingError(null);
    setState({ scope, turns: restoreTurns(scope) });
    return () => operation.current?.abort();
  }, [scope]);

  useEffect(() => {
    if (state.scope === scope) {
      try {
        sessionStorage.setItem(`data-agent.chat.${scope}`, JSON.stringify(state.turns));
      } catch {
        // Hội thoại vẫn dùng được khi trình duyệt hết dung lượng lưu local
      }
    }
  }, [state, scope]);

  useEffect(() => {
    if (!runId || !active || waiting) {
      return;
    }

    const controller = new AbortController();
    const id = active.id;
    cursor.current = active.cursor;
    let timer: ReturnType<typeof setTimeout>;
    let resumeDelay: (() => void) | undefined;

    async function follow() {
      let attempts = 0;
      while (!controller.signal.aborted) {
        setConnection(attempts ? "reconnecting" : "connecting");
        try {
          const run = await getRun(runId!, { signal: controller.signal });
          if (run.session_id !== sessionId || (run.input_version_id !== null && run.input_version_id !== dataset?.current_version_id)) {
            throw new ApiError("Kết quả không thuộc phiên dữ liệu đang mở.", "INVALID_RESPONSE");
          }
          if (controller.signal.aborted) {
            return;
          }
          update(id, (turn) => applyRun(turn, run));
          if (["succeeded", "failed", "cancelled", "waiting_input"].includes(run.status)) {
            setTrackingError(null);
            return;
          }
          setConnection("connected");
          setTrackingError(null);
          for await (const event of streamRunEvents(runId!, { signal: controller.signal, lastEventId: cursor.current })) {
            if (controller.signal.aborted) {
              return;
            }
            cursor.current = event.event_id;
            update(id, (turn) => applyEvent(turn, event));
            attempts = 0;
            if (event.type === "done" || event.type === "input_required") {
              return;
            }
          }
        } catch (error) {
          if (controller.signal.aborted) {
            return;
          }
          setTrackingError(error instanceof Error ? error.message : "Không theo dõi được tác vụ.");
          if (error instanceof ApiError && ([400, 401, 403, 404, 409, 422].includes(error.status) || ["INVALID_EVENT", "INVALID_RESPONSE"].includes(error.code))) {
            setConnection("stopped");
            return;
          }
        }
        attempts += 1;
        if (attempts > 5) {
          setConnection("stopped");
          return;
        }
        await new Promise<void>((resolve) => {
          resumeDelay = resolve;
          timer = setTimeout(resolve, Math.min(1000 * 2 ** (attempts - 1), 10_000));
        });
      }
    }

    void follow();
    return () => {
      controller.abort();
      clearTimeout(timer);
      resumeDelay?.();
    };
  }, [runId, waiting, scope, retry]);

  async function send(question: string, existing?: Turn) {
    const text = question.trim();
    if (locked.current || !sessionId || !dataset?.current_version_id || dataset.status !== "ready" || !text || (active && !existing)) {
      return;
    }
    const controller = new AbortController();
    operation.current = controller;
    locked.current = true;
    setActionError(null);
    const turn: Turn = existing ?? {
      id: crypto.randomUUID(), question: text, request: { text, dataset_id: dataset.dataset_id,
        input_version_id: dataset.current_version_id, expected_revision: dataset.revision, mode: "analysis" },
      status: "sending", finished: false, draft: "", tools: [], charts: [], artifacts: [], pending: null, result: null, error: null,
    };
    if (existing) {
      update(turn.id, (value) => ({ ...value, status: "sending", error: null }));
    } else {
      setState((previous) => ({ scope, turns: [...(previous.scope === scope ? previous.turns : []), turn].slice(-20) }));
    }
    try {
      const accepted = await createMessage(sessionId, turn.request, { signal: controller.signal, idempotencyKey: turn.id });
      if (accepted.session_id !== sessionId) {
        throw new ApiError("Yêu cầu được tiếp nhận sai session.", "INVALID_RESPONSE");
      }
      update(turn.id, (value) => ({ ...value, runId: accepted.run_id, status: "queued" }));
    } catch (error) {
      if (!controller.signal.aborted) {
        const uncertain = !(error instanceof ApiError) || error.status === 0 || error.status >= 500;
        update(turn.id, (value) => ({ ...value, status: uncertain ? "unknown" : "failed", finished: !uncertain,
          error: error instanceof Error ? error.message : "Không gửi được tin nhắn." }));
      }
    } finally {
      if (currentScope.current === scope) {
        locked.current = false;
      }
    }
  }

  async function act(kind: "cancel" | "input", answer = "") {
    if (!active?.runId || locked.current || (kind === "input" && (!active.pending || !answer.trim()))) {
      return;
    }
    const controller = new AbortController();
    operation.current = controller;
    locked.current = true;
    setActionPending(true);
    setActionError(null);
    try {
      if (kind === "cancel") {
        const run = await cancelRun(active.runId, { signal: controller.signal, idempotencyKey: `${active.id}-cancel` });
        update(active.id, (turn) => applyRun(turn, run));
      } else {
        const question = active.pending!.question_id;
        if (inputKey.current.question !== question || inputKey.current.answer !== answer.trim()) {
          inputKey.current = { question, answer: answer.trim(), key: crypto.randomUUID() };
        }
        await submitRunInput(active.runId, { question_id: question, answer: answer.trim() },
          { signal: controller.signal, idempotencyKey: inputKey.current.key });
        update(active.id, (turn) => ({ ...turn, pending: null, status: "queued" }));
      }
      setRetry((value) => value + 1);
    } catch (error) {
      if (!controller.signal.aborted && currentScope.current === scope) {
        setActionError(error instanceof Error ? error.message : "Không thực hiện được yêu cầu.");
      }
    } finally {
      if (currentScope.current === scope) {
        locked.current = false;
        setActionPending(false);
      }
    }
  }

  return { turns, active, connection, trackingError, actionError, actionPending,
    ready: !!sessionId && dataset?.status === "ready", send,
    cancel: () => act("cancel"), answer: (text: string) => act("input", text),
    reconnect: () => setRetry((value) => value + 1),
    retrySend: () => active?.status === "unknown" && send(active.question, active) };
}

export type AnalysisController = ReturnType<typeof useAnalysis>;
