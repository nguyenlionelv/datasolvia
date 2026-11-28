import { useCallback, useEffect, useRef, useState } from "react";
import type { DatasetResponse, RunResponse, SessionResponse, UploadAccepted } from "@data-agent/contracts";
import { ApiError, createSession, getDataset, getRun, uploadDataset } from "../../api/client";

export type ImportPhase = "idle" | "creating" | "uploading" | "importing" | "ready" | "failed";

export function useCsvImport() {
  const [phase, setPhase] = useState<ImportPhase>("idle");
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [accepted, setAccepted] = useState<UploadAccepted | null>(null);
  const [dataset, setDataset] = useState<DatasetResponse | null>(null);
  const [run, setRun] = useState<RunResponse | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [tracking, setTracking] = useState(false);
  const operation = useRef<AbortController | null>(null);
  const working = useRef(false);
  const keys = useRef({ session: crypto.randomUUID(), upload: crypto.randomUUID() });

  useEffect(() => () => operation.current?.abort(), []);

  useEffect(() => {
    if (!accepted || !tracking) {
      return;
    }

    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const [nextRun, nextDataset] = await Promise.all([
          getRun(accepted!.run_id, { signal: controller.signal }),
          getDataset(accepted!.dataset_id, { signal: controller.signal }),
        ]);
        if (controller.signal.aborted) {
          return;
        }

        if (nextRun.run_id !== accepted!.run_id || nextRun.session_id !== accepted!.session_id ||
          nextDataset.dataset_id !== accepted!.dataset_id || nextDataset.import_run_id !== accepted!.run_id) {
          throw new ApiError("Phản hồi không thuộc yêu cầu nhập dữ liệu đang theo dõi.", "INVALID_RESPONSE");
        }

        setRun(nextRun);
        setDataset(nextDataset);
        if (nextRun.status === "failed" || nextRun.status === "cancelled" || nextDataset.status === "failed") {
          const failure = nextRun.error ?? nextDataset.error;
          setError(new ApiError(failure?.message ?? "Yêu cầu nhập dữ liệu đã dừng, dataset chưa sẵn sàng.",
            failure?.code ?? "IMPORT_STOPPED", 0, undefined, failure?.retryable ?? false));
          setPhase("failed");
          setTracking(false);
          return;
        }

        if (nextRun.status === "succeeded" && nextDataset.status === "ready") {
          if (nextRun.output_version_id !== nextDataset.current_version_id) {
            throw new ApiError("Phiên bản dataset không khớp với kết quả nhập dữ liệu.", "INVALID_RESPONSE");
          }

          setPhase("ready");
          setTracking(false);
          return;
        }

        setPhase("importing");
        timer = setTimeout(poll, 1500);
      } catch (failure) {
        if (!controller.signal.aborted) {
          setError(toApiError(failure));
          setTracking(false);
        }
      }
    }

    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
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

  const resumeTracking = useCallback(() => {
    setError(null);
    setTracking(true);
  }, []);

  function reset() {
    operation.current?.abort();
    working.current = false;
    setTracking(false);
    setAccepted(null);
    setSession(null);
    setDataset(null);
    setRun(null);
    setError(null);
    setPhase("idle");
    keys.current = { session: crypto.randomUUID(), upload: crypto.randomUUID() };
  }

  function fileChanged() {
    keys.current.upload = crypto.randomUUID();
    setError(null);
  }

  return { phase, session, accepted, dataset, run, error, tracking, start, resumeTracking, reset, fileChanged };
}

function toApiError(error: unknown): ApiError {
  return error instanceof ApiError ? error : new ApiError("Không thể hoàn tất yêu cầu. Hãy kiểm tra kết nối và thử lại.", "REQUEST_FAILED");
}
