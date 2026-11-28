import { useCallback, useEffect, useRef, useState } from "react";
import { isUploadAccepted, type DatasetResponse, type RunResponse, type SessionResponse, type UploadAccepted } from "@data-agent/contracts";
import { ApiError, cancelRun, createSession, getDataset, getRun, getSession, submitRunInput, uploadDataset } from "../../api/client";
import { streamRunEvents } from "../../api/events";

export type ImportPhase = "idle" | "creating" | "uploading" | "importing" | "ready" | "failed" | "cancelled";
export type TrackingConnection = "connecting" | "connected" | "reconnecting" | "stopped";

const storageKey = "data-agent.active-import.v1";

type SavedImport = {
  accepted: UploadAccepted;
  lastEventId?: string;
};

export function useCsvImport() {
  const [saved] = useState(readSavedImport);
  const [phase, setPhase] = useState<ImportPhase>(saved ? "importing" : "idle");
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [accepted, setAccepted] = useState<UploadAccepted | null>(saved?.accepted ?? null);
  const [dataset, setDataset] = useState<DatasetResponse | null>(null);
  const [run, setRun] = useState<RunResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [tracking, setTracking] = useState(!!saved);
  const [connection, setConnection] = useState<TrackingConnection>("connecting");
  const [actionPending, setActionPending] = useState(false);
  const [cancelRequested, setCancelRequested] = useState(false);
  const [actionError, setActionError] = useState<ApiError | null>(null);
  const operation = useRef<AbortController | null>(null);
  const action = useRef<AbortController | null>(null);
  const working = useRef(false);
  const cursor = useRef(saved?.lastEventId);
  const keys = useRef({ session: crypto.randomUUID(), upload: crypto.randomUUID(), cancel: crypto.randomUUID() });
  const inputRequest = useRef<{ questionId: string; answer: string; key: string } | null>(null);

  useEffect(() => () => {
    operation.current?.abort();
    action.current?.abort();
  }, []);

  useEffect(() => {
    if (!accepted || !tracking) {
      return;
    }

    const controller = new AbortController();
    let retryTimer: ReturnType<typeof setTimeout>;
    let stopDelay: (() => void) | undefined;

    async function reconcile(): Promise<boolean> {
      const [nextSession, nextRun, nextDataset] = await Promise.all([
        getSession(accepted!.session_id, { signal: controller.signal }),
        getRun(accepted!.run_id, { signal: controller.signal }),
        getDataset(accepted!.dataset_id, { signal: controller.signal }),
      ]);

      if (controller.signal.aborted) {
        return true;
      }

      if (nextSession.session_id !== accepted!.session_id ||
        (nextSession.dataset_id !== null && nextSession.dataset_id !== accepted!.dataset_id) ||
        nextRun.run_id !== accepted!.run_id || nextRun.session_id !== accepted!.session_id ||
        nextDataset.dataset_id !== accepted!.dataset_id || nextDataset.import_run_id !== accepted!.run_id) {
        throw new ApiError("Phản hồi không thuộc yêu cầu nhập dữ liệu đang theo dõi.", "INVALID_RESPONSE");
      }

      setSession(nextSession);
      setRun(nextRun);
      setDataset(nextDataset);

      if (nextRun.status === "cancelled") {
        setError(null);
        setPhase("cancelled");
      } else if (nextRun.status === "failed" || nextDataset.status === "failed") {
        const failure = nextRun.error ?? nextDataset.error;
        setError(new ApiError(failure?.message ?? "Nhập dữ liệu chưa thành công.",
          failure?.code ?? "IMPORT_FAILED", 0, undefined, failure?.retryable ?? false));
        setPhase("failed");
      } else if (nextRun.status === "succeeded" && nextDataset.status === "ready") {
        if (nextRun.output_version_id !== nextDataset.current_version_id) {
          throw new ApiError("Phiên bản dataset không khớp kết quả nhập dữ liệu.", "INVALID_RESPONSE");
        }

        setError(null);
        setPhase("ready");
      } else {
        setPhase("importing");
        return false;
      }

      setCancelRequested(false);
      setTracking(false);
      setConnection("stopped");
      return true;
    }

    async function follow() {
      let attempts = 0;

      while (!controller.signal.aborted) {
        setConnection(attempts === 0 ? "connecting" : "reconnecting");

        try {
          if (await reconcile()) {
            return;
          }

          setError(null);
          setConnection("connected");

          for await (const event of streamRunEvents(accepted!.run_id, {
            signal: controller.signal,
            lastEventId: cursor.current,
          })) {
            if (controller.signal.aborted) {
              return;
            }

            // The GET snapshot remains authoritative when replaying older status events.
            if (["status", "input_required", "done", "error"].includes(event.type) && await reconcile()) {
              return;
            }

            cursor.current = event.event_id;
            saveImport({ accepted: accepted!, lastEventId: event.event_id });
            attempts = 0;
            setConnection("connected");
          }
        } catch (failure) {
          if (controller.signal.aborted) {
            return;
          }

          const issue = toApiError(failure);
          setError(issue);

          if ([400, 401, 403, 404, 409, 422].includes(issue.status) || issue.code === "INVALID_EVENT" || issue.code === "INVALID_RESPONSE") {
            setTracking(false);
            setConnection("stopped");
            return;
          }
        }

        attempts += 1;
        setConnection("reconnecting");
        await new Promise<void>((resolve) => {
          stopDelay = resolve;
          retryTimer = setTimeout(resolve, Math.min(1000 * 2 ** Math.min(attempts - 1, 4), 10_000));
        });
      }
    }

    void follow();
    return () => {
      controller.abort();
      clearTimeout(retryTimer);
      stopDelay?.();
    };
  }, [accepted, tracking]);

  async function start(file: File) {
    if (working.current || accepted) {
      return;
    }

    working.current = true;
    setError(null);
    const controller = new AbortController();
    operation.current = controller;

    try {
      let activeSession = session;

      if (!activeSession) {
        setPhase("creating");
        activeSession = await createSession({}, { idempotencyKey: keys.current.session, signal: controller.signal });

        if (controller.signal.aborted) {
          return;
        }

        setSession(activeSession);
      }

      setPhase("uploading");
      const result = await uploadDataset(file, activeSession.session_id,
        { idempotencyKey: keys.current.upload, signal: controller.signal });

      if (controller.signal.aborted) {
        return;
      }

      if (result.session_id !== activeSession.session_id) {
        throw new ApiError("Phản hồi upload không thuộc session hiện tại.", "INVALID_RESPONSE");
      }

      cursor.current = undefined;
      keys.current.cancel = crypto.randomUUID();
      saveImport({ accepted: result });
      setAccepted(result);
      setPhase("importing");
      setTracking(true);
    } catch (failure) {
      if (!controller.signal.aborted) {
        setError(toApiError(failure));
        setPhase("idle");
      }
    } finally {
      working.current = false;
    }
  }

  async function cancel() {
    if (!accepted || action.current || ["succeeded", "failed", "cancelled"].includes(run?.status ?? "")) {
      return;
    }

    const controller = new AbortController();
    action.current = controller;
    setActionPending(true);
    setActionError(null);

    try {
      const result = await cancelRun(accepted.run_id, {
        signal: controller.signal,
        idempotencyKey: keys.current.cancel,
      });

      if (controller.signal.aborted) {
        return;
      }

      if (result.run_id !== accepted.run_id || result.session_id !== accepted.session_id) {
        throw new ApiError("Phản hồi hủy không thuộc tác vụ hiện tại.", "INVALID_RESPONSE");
      }

      setRun(result);
      setCancelRequested(result.status === "running");

      if (result.status === "cancelled") {
        setError(null);
        setPhase("cancelled");
        setTracking(false);
        setConnection("stopped");
      } else {
        setTracking(true);
      }
    } catch (failure) {
      if (!controller.signal.aborted) {
        setActionError(toApiError(failure));
      }
    } finally {
      if (action.current === controller) {
        action.current = null;
        setActionPending(false);
      }
    }
  }

  async function answerQuestion(answer: string) {
    const pending = run?.pending_input;

    if (!accepted || !pending || !answer.trim() || action.current || cancelRequested) {
      return;
    }

    const previous = inputRequest.current;

    if (!previous || previous.questionId !== pending.question_id || previous.answer !== answer) {
      inputRequest.current = { questionId: pending.question_id, answer, key: crypto.randomUUID() };
    }

    const controller = new AbortController();
    action.current = controller;
    setActionPending(true);
    setActionError(null);

    try {
      const result = await submitRunInput(accepted.run_id, {
        question_id: pending.question_id,
        answer,
      }, { signal: controller.signal, idempotencyKey: inputRequest.current!.key });

      if (controller.signal.aborted) {
        return;
      }

      if (result.run_id !== accepted.run_id || result.session_id !== accepted.session_id) {
        throw new ApiError("Phản hồi bổ sung thông tin không thuộc tác vụ hiện tại.", "INVALID_RESPONSE");
      }

      setRun((current) => current ? { ...current, status: "queued", pending_input: null } : current);
      setTracking(true);
      setError(null);
    } catch (failure) {
      if (!controller.signal.aborted) {
        setActionError(toApiError(failure));
      }
    } finally {
      if (action.current === controller) {
        action.current = null;
        setActionPending(false);
      }
    }
  }

  const resumeTracking = useCallback(() => {
    setError(null);
    setTracking(true);
  }, []);

  function reset() {
    operation.current?.abort();
    action.current?.abort();
    action.current = null;
    working.current = false;
    cursor.current = undefined;
    inputRequest.current = null;
    saveImport(null);
    setTracking(false);
    setConnection("stopped");
    setAccepted(null);
    setSession(null);
    setDataset(null);
    setRun(null);
    setError(null);
    setActionError(null);
    setActionPending(false);
    setCancelRequested(false);
    setPhase("idle");
    keys.current = { session: crypto.randomUUID(), upload: crypto.randomUUID(), cancel: crypto.randomUUID() };
  }

  function fileChanged() {
    keys.current.upload = crypto.randomUUID();
    setError(null);
  }

  return {
    phase, session, accepted, dataset, run, error, tracking, connection,
    actionPending, cancelRequested, actionError, start, cancel, answerQuestion,
    resumeTracking, reset, fileChanged,
  };
}

function readSavedImport(): SavedImport | null {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey) ?? "null") as unknown;

    if (!value || typeof value !== "object" || !("accepted" in value) || !isUploadAccepted(value.accepted)) {
      return null;
    }

    const candidate = "lastEventId" in value && typeof value.lastEventId === "string" ? value.lastEventId : "";
    const prefix = value.accepted.run_id + ":";
    const lastEventId = candidate.length <= 128 && candidate.startsWith(prefix)
      && /^[1-9]\d*$/.test(candidate.slice(prefix.length)) ? candidate : undefined;
    return { accepted: value.accepted, lastEventId };
  } catch {
    return null;
  }
}

function saveImport(value: SavedImport | null) {
  try {
    if (value) {
      localStorage.setItem(storageKey, JSON.stringify(value));
    } else {
      localStorage.removeItem(storageKey);
    }
  } catch {
    // Tracking still works when the browser disables local storage.
  }
}

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError("Không thể hoàn tất yêu cầu. Hãy kiểm tra kết nối và thử lại.", "REQUEST_FAILED", 0, undefined, true);
}
