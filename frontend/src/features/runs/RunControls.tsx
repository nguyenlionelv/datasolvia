import { useState, type FormEvent } from "react";
import type { RunResponse } from "@data-agent/contracts";
import { Icon } from "../../components/Icon";
import type { ApiError } from "../../api/client";

type RunControlsProps = {
  run: RunResponse | null;
  actionPending: boolean;
  cancelRequested: boolean;
  error: ApiError | null;
  onCancel: () => Promise<void>;
  onAnswer: (answer: string) => Promise<void>;
};

export function RunControls({ run, actionPending, cancelRequested, error, onCancel, onAnswer }: RunControlsProps) {
  const active = run && ["queued", "running", "waiting_input"].includes(run.status);

  return <>
    {error && <div className="feedback feedback-error run-control-error" role="alert">
      <Icon name="warning" size={17} />
      <div>
        <strong>Chưa thực hiện được yêu cầu</strong>
        <p>{error.message}</p>
        {error.requestId && <p>Mã đối chiếu: {error.requestId}</p>}
      </div>
    </div>}

    {run?.status === "waiting_input" && run.pending_input && <InputQuestion
      key={run.pending_input.question_id}
      question={run.pending_input.question}
      disabled={actionPending || cancelRequested}
      onAnswer={onAnswer}
    />}

    {active && <div className="run-actions">
      <p>{cancelRequested
        ? "Đã gửi yêu cầu hủy. Đang chờ worker xác nhận dừng."
        : "Bạn có thể hủy tác vụ khi chưa hoàn tất."}</p>
      <button type="button" className="button button-secondary"
        disabled={actionPending || cancelRequested} onClick={() => void onCancel()}>
        <Icon name="close" size={16} />
        {cancelRequested ? "Đang chờ hủy…" : actionPending ? "Đang gửi…" : "Hủy tác vụ"}
      </button>
    </div>}
  </>;
}

function InputQuestion({ question, disabled, onAnswer }: {
  question: string;
  disabled: boolean;
  onAnswer: (answer: string) => Promise<void>;
}) {
  const [answer, setAnswer] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (answer.trim()) {
      void onAnswer(answer);
    }
  }

  return <form className="run-input-form" onSubmit={submit}>
    <label className="form-label" htmlFor="run-answer">{question}</label>
    <textarea id="run-answer" className="text-input" rows={3} value={answer}
      disabled={disabled} required maxLength={10_000}
      aria-describedby="run-answer-hint" onChange={(event) => setAnswer(event.target.value)} />
    <div className="run-input-footer">
      <p id="run-answer-hint">Bổ sung thông tin để tiếp tục cùng tác vụ.</p>
      <button className="button button-primary" type="submit" disabled={disabled || !answer.trim()}>
        <Icon name="send" size={15} /> Gửi câu trả lời
      </button>
    </div>
  </form>;
}
