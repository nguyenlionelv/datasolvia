import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Icon } from "../../components/Icon";
import { Markdown } from "./Markdown";
import type { AnalysisController } from "./useAnalysis";
import type { Turn } from "./state";
import { analysisResultHash } from "./navigation";

export const statusLabel: Record<Turn["status"], string> = {
  sending: "Đang gửi", unknown: "Chưa xác nhận yêu cầu", queued: "Đang chờ worker", running: "Đang phân tích",
  waiting_input: "Cần bổ sung thông tin", succeeded: "Hoàn tất", failed: "Thất bại", cancelled: "Đã hủy",
};

export function ChatPanel({ analysis, importMessage, onOpenResult }: {
  analysis: AnalysisController; importMessage: string; onOpenResult: (turnId: string) => void;
}) {
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const pending = analysis.active?.pending;

  useLayoutEffect(() => {
    const input = composer.current;
    if (!input) {
      return;
    }

    const resize = () => {
      input.style.height = "0px";
      input.style.height = input.value ? `${input.scrollHeight}px` : "";
    };

    resize();
    let width = input.clientWidth;
    const observer = new ResizeObserver(() => {
      if (input.clientWidth !== width) {
        width = input.clientWidth;
        resize();
      }
    });
    observer.observe(input);
    return () => observer.disconnect();
  }, [text]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" });
  }, [analysis.turns, pending]);

  useEffect(() => setAnswer(""), [pending?.question_id]);

  function submit() {
    if (!text.trim() || analysis.active || !analysis.ready) {
      return;
    }
    void analysis.send(text);
    setText("");
  }

  return <>
    <div className="chat-conversation" role="log" aria-label="Hội thoại phân tích">
      {!analysis.turns.length && <><span className="assistant-avatar"><Icon name="spark" size={20} /></span>
        <div className="assistant-message"><strong>Bạn muốn tìm hiểu điều gì?</strong>
          <p>{analysis.ready ? "Hỏi về dữ liệu thiếu, phân phối, mối quan hệ giữa các cột hoặc yêu cầu vẽ biểu đồ." : "Nhập một file CSV để bắt đầu phân tích."}</p>
          <p className="muted">Phân tích và biểu đồ giữ nguyên dữ liệu đang dùng.</p></div>
        <div className="chat-context-note"><span className="status-dot" /><p>{importMessage}</p></div></>}
      {analysis.turns.map((turn) => <article className="chat-turn" key={turn.id}>
        <div className="user-message">{turn.question}</div>
        <div className="assistant-message"><span className="turn-status">{statusLabel[turn.status]}</span>
          {(turn.result?.text ?? turn.draft) && <Markdown text={turn.result?.text ?? turn.draft} />}
          {turn.tools.length > 0 && <details className="tool-progress"><summary>{turn.tools.length} thao tác phân tích</summary><ul>{turn.tools.map((tool, index) => <li key={index}>{tool}</li>)}</ul></details>}
          {turn.error && <p className="inline-error" role="alert">{turn.error}</p>}
          {turn.finished && (turn.charts.length > 0 || (turn.result?.tables.length ?? 0) > 0) && <a className="result-link" href={analysisResultHash(turn.id)} onClick={(event) => {
            if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
              return;
            }
            event.preventDefault();
            onOpenResult(turn.id);
          }}>Xem bảng và biểu đồ <Icon name="arrow" size={12} /></a>}
        </div>
      </article>)}
      {pending && <form className="clarification" onSubmit={(event) => { event.preventDefault(); void analysis.answer(answer); }}>
        <label htmlFor="clarification-answer">{pending.question}</label>
        <textarea id="clarification-answer" rows={3} value={answer} onChange={(event) => setAnswer(event.target.value)} disabled={analysis.actionPending} required />
        <button className="button button-primary" disabled={!answer.trim() || analysis.actionPending}>Gửi thông tin bổ sung</button>
      </form>}
      {analysis.active?.status === "unknown" && <button className="button button-secondary" onClick={() => void analysis.retrySend()}>Gửi lại cùng yêu cầu</button>}
      {analysis.trackingError && <div className="chat-feedback" role="alert"><p>{analysis.trackingError}</p><button className="button button-secondary" onClick={analysis.reconnect}>Tiếp tục theo dõi</button></div>}
      {analysis.actionError && <p className="inline-error" role="alert">{analysis.actionError}</p>}
      <div ref={bottom} />
    </div>
    <div className="chat-composer-area">
      {analysis.active?.runId && <div className="chat-run-control"><span role="status">{analysis.connection === "reconnecting" ? "Đang kết nối lại…" : statusLabel[analysis.active.status]}</span>
        <button type="button" className="button button-subtle" onClick={() => void analysis.cancel()} disabled={analysis.actionPending}>Hủy tác vụ</button></div>}
      <form className="chat-composer" onSubmit={(event) => { event.preventDefault(); submit(); }}>
        <label className="sr-only" htmlFor="chat-message">Tin nhắn cho Agent</label>
        <textarea ref={composer} id="chat-message" aria-describedby="chat-composer-hint" disabled={!analysis.ready || !!analysis.active} placeholder={analysis.ready ? "Ví dụ: Vẽ phân phối của cột tuổi…" : "Nhập CSV trước khi đặt câu hỏi…"}
          rows={1} value={text} onChange={(event) => setText(event.target.value)} onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && event.nativeEvent.keyCode !== 229) {
              event.preventDefault();
              submit();
            }
          }} />
        <button className="send-button" disabled={!analysis.ready || !!analysis.active || !text.trim()} aria-label="Gửi tin nhắn"><Icon name="send" size={17} /></button>
      </form>
      {/* <p className="composer-hint" id="chat-composer-hint">Enter để gửi · Shift + Enter xuống dòng</p> */}
    </div>
  </>;
}
