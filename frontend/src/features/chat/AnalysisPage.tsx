import { lazy, Suspense, useLayoutEffect } from "react";
import { Icon } from "../../components/Icon";
import { Markdown } from "./Markdown";
import { statusLabel } from "./ChatPanel";
import type { Result, Turn } from "./state";
import { analysisResultAnchor } from "./navigation";

const Chart = lazy(() => import("../charts/Chart"));

export function artifactUrl(id: string) {
  return `/api/v1/artifacts/${encodeURIComponent(id)}`;
}

function Table({ table }: { table: Result["tables"][number] }) {
  return <section className="analysis-table"><h3>{table.title || "Kết quả dạng bảng"}</h3>
    <div className="table-scroll" tabIndex={0} role="region" aria-label={table.title || "Bảng kết quả"}><table>
      <thead><tr>{table.columns.map((column) => <th key={column.name} scope="col">{column.name}</th>)}</tr></thead>
      <tbody>{table.rows.map((row, index) => <tr key={index}>{table.columns.map((column) => <td key={column.name}>{row[column.name] === null ? "—" : String(row[column.name])}</td>)}</tr>)}</tbody>
    </table></div>
    <p className="table-caption">Hiển thị {table.rows.length.toLocaleString("vi-VN")} / {table.total_rows.toLocaleString("vi-VN")} dòng
      {Object.keys(table.sampling).length > 0 && <> · Lấy mẫu: {JSON.stringify(table.sampling)}</>}
      {table.artifact_ref && <> · <a href={artifactUrl(table.artifact_ref)} download>Tải bảng đầy đủ</a></>}</p>
  </section>;
}

export function AnalysisPage({ turns, ready, targetId, navigationKey }: {
  turns: Turn[];
  ready: boolean;
  targetId: string | null;
  navigationKey: number;
}) {
  const targetAvailable = turns.some((turn) => turn.id === targetId &&
    ((turn.result?.tables.length ?? 0) > 0 || turn.charts.length > 0));

  useLayoutEffect(() => {
    if (!targetId || !targetAvailable) {
      return;
    }

    const target = document.getElementById(analysisResultAnchor(targetId));
    const container = target?.closest<HTMLElement>(".workspace-scroll");
    if (!target || !container) {
      return;
    }

    target.focus({ preventScroll: true });
    container.scrollTo({
      top: container.scrollTop + target.getBoundingClientRect().top - container.getBoundingClientRect().top - 20,
      behavior: "instant",
    });
  }, [targetId, targetAvailable, navigationKey]);

  return <div className="page-content analysis-page"><div className="page-heading"><div>
    <h1>Analysis</h1><p>Câu trả lời, bằng chứng và biểu đồ từ dữ liệu của bạn.</p></div><span className="badge badge-neutral">UN-01 · Giữ nguyên dữ liệu</span></div>
    {!turns.length && <section className="empty-card future-empty"><div className="empty-icon"><Icon name="analysis" size={28} /></div>
      <h2>{ready ? "Bắt đầu bằng một câu hỏi" : "Dữ liệu là điểm bắt đầu"}</h2><p>{ready ? "Mở Trợ lý và đặt câu hỏi. Các bảng, biểu đồ và kết quả sẽ được giữ tại đây theo từng yêu cầu." : "Nhập CSV trong Dataset, sau đó yêu cầu phân tích hoặc tạo biểu đồ qua Trợ lý."}</p>
      {!ready && <a className="button button-secondary" href="#dataset">Mở Dataset <Icon name="arrow" size={16} /></a>}</section>}
    <div className="analysis-results">{turns.map((turn, index) => <article className="card analysis-result" key={turn.id}>
      <header className="analysis-result-header"><span className="eyebrow">YÊU CẦU {String(index + 1).padStart(2, "0")}</span><span className={`badge ${turn.status === "failed" ? "badge-error" : "badge-neutral"}`}>{statusLabel[turn.status]}</span></header>
      <h2>{turn.question}</h2><p className="analysis-version">Version {turn.request.input_version_id}</p>
      {(turn.result?.text ?? turn.draft) && <Markdown text={turn.result?.text ?? turn.draft} />}
      {turn.error && <p className="inline-error" role="alert">{turn.error}</p>}
      {turn.pending && <p className="analysis-pending"><Icon name="info" size={17} />{turn.pending.question} — Trả lời trong Trợ lý để tiếp tục.</p>}
      {turn.result && <>
        {Object.keys(turn.result.metrics).length > 0 && <dl className="analysis-metrics">{Object.entries(turn.result.metrics).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value === null ? "—" : String(value)}</dd></div>)}</dl>}
      </>}
      {((turn.result?.tables.length ?? 0) > 0 || turn.charts.length > 0) && <section
        id={analysisResultAnchor(turn.id)} className="analysis-output" tabIndex={-1}
        aria-label={`Bảng và biểu đồ: ${turn.question}`}>
        {turn.result?.tables.map((table) => <Table key={table.table_id} table={table} />)}
        {turn.charts.map((chart) => <section className="analysis-chart" key={chart.chart_id} aria-label={chart.title}>
          <h3>{chart.title || "Biểu đồ phân tích"}</h3>
          <div className="chart-figure"><Suspense fallback={<p className="muted" role="status">Đang tải biểu đồ…</p>}><Chart chart={chart} /></Suspense></div>
          <p className="chart-summary">{chart.summary}</p>
          <p className="table-caption">Version {chart.dataset_version_id}{Object.keys(chart.sampling).length > 0 && <> · Lấy mẫu: {JSON.stringify(chart.sampling)}</>}{Object.keys(chart.aggregation).length > 0 && <> · Tổng hợp: {JSON.stringify(chart.aggregation)}</>}</p>
        </section>)}
      </section>}
      {turn.result?.warnings.length ? <div className="analysis-warnings"><h3>Lưu ý từ dữ liệu</h3><ul>{turn.result.warnings.map((warning, warningIndex) => <li key={warningIndex}>{warning.message}{warning.columns.length > 0 && ` (${warning.columns.join(", ")})`}</li>)}</ul></div> : null}
      {turn.artifacts.length > 0 && <div className="analysis-artifacts"><h3>File kết quả</h3>{turn.artifacts.map((artifact) => <a key={artifact.artifact_id} href={artifactUrl(artifact.artifact_id)} download={artifact.filename} className="artifact-link"><Icon name="file" size={17} /><span>{artifact.filename}<small>{(artifact.size_bytes / 1024).toFixed(1)} KB</small></span><Icon name="down" size={16} /></a>)}</div>}
      {turn.result?.suggested_next_steps.length ? <div className="analysis-next"><h3>Gợi ý tiếp theo</h3><ul>{turn.result.suggested_next_steps.map((step, stepIndex) => <li key={stepIndex}>{step}</li>)}</ul></div> : null}
    </article>)}</div>
  </div>;
}
