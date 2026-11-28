import { useRef, useState, type DragEvent, type FormEvent } from "react";
import type { DatasetResponse } from "@data-agent/contracts";
import { Icon } from "../../components/Icon";
import { formatBytes } from "../upload";
import type { useCsvImport } from "../upload/useCsvImport";

type ImportState = ReturnType<typeof useCsvImport>;

export function DatasetPage({ projectName, onProjectNameChange, file, onSelectFile, fileError, importer }: {
  projectName: string;
  onProjectNameChange: (name: string) => void;
  file: File | null;
  onSelectFile: (file: File | null, error?: string) => void;
  fileError: string | null;
  importer: ImportState;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);
  const [nameError, setNameError] = useState(false);
  const dragDepth = useRef(0);
  const busy = ["creating", "uploading", "importing"].includes(importer.phase);
  const showUpload = !importer.accepted;
  const complete = importer.phase === "ready" && importer.dataset;
  const activeStep = importer.phase === "ready" ? 3 : importer.accepted ? 2 : busy ? 1 : 0;

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragActive(false);
    dragDepth.current = 0;
    if (busy) {
      return;
    }

    if (event.dataTransfer.files.length !== 1) {
      onSelectFile(null, "Mỗi Project nhận một file CSV. Hãy chọn đúng một file.");
      return;
    }

    onSelectFile(event.dataTransfer.files[0]);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!projectName.trim()) {
      setNameError(true);
      document.getElementById("project-name")?.focus();
      return;
    }

    setNameError(false);
    if (file && !fileError) {
      void importer.start(file);
    }
  }

  return <div className="page-content">
    <div className="page-heading"><div><span className="eyebrow">DỮ LIỆU CỦA BẠN</span><h1>Dataset</h1><p>{complete ? "Metadata, schema và preview từ dữ liệu đã nhập hợp lệ." : "Bắt đầu với một CSV. Khám phá cấu trúc dữ liệu trước khi phân tích."}</p></div>
      <span className={`badge ${complete ? "badge-success" : importer.accepted ? "badge-info" : "badge-neutral"}`}><span className="status-dot" />{complete ? "Đã nhập hợp lệ" : importer.accepted ? "Đã tiếp nhận" : "Chưa có dữ liệu"}</span></div>

    {fileError && <div className="feedback feedback-error" role="alert"><Icon name="warning" size={18} /><div><strong>Chưa thể chọn file</strong><p>{fileError}</p></div></div>}
    {importer.error && <div className="feedback feedback-error" role="alert"><Icon name="warning" size={18} /><div><strong>{importer.accepted && importer.phase !== "failed" ? "Tạm dừng theo dõi" : "Không thể nhập dữ liệu"}</strong><p>{importer.error.message}</p>
      {importer.error.requestId && <p className="error-reference">Mã đối chiếu: {importer.error.requestId}</p>}
      {importer.accepted && importer.phase !== "failed" && <><p>Yêu cầu đã được tiếp nhận. Lỗi kết nối không đồng nghĩa tác vụ đã dừng.</p><button className="button-link" onClick={importer.resumeTracking}>Tiếp tục theo dõi</button></>}
    </div></div>}

    {showUpload && <form className="card upload-card" onSubmit={submit}>
      <div className="card-heading"><div><h2>Thêm dataset đầu tiên</h2><p>Đặt tên Project và chọn file CSV từ máy của bạn.</p></div><span className="badge badge-info">CSV</span></div>
      <div className="project-name-field"><label className="form-label" htmlFor="project-name">Tên Project</label><input id="project-name" className="text-input" placeholder="Ví dụ: Customer churn" value={projectName}
        maxLength={80} disabled={busy} aria-invalid={nameError} aria-describedby={nameError ? "project-name-error" : "project-name-help"}
        onChange={(event) => { onProjectNameChange(event.target.value); setNameError(false); }} />
        <p id="project-name-help" className="field-hint">Tên chỉ dùng trong giao diện hiện tại, chưa lưu sau khi tải lại.</p>
        {nameError && <p className="field-error" id="project-name-error" role="alert">Nhập tên Project trước khi upload.</p>}
      </div>
      <input ref={fileInput} type="file" accept=".csv,text/csv" className="sr-only" tabIndex={-1} aria-label="File CSV" disabled={busy}
        onChange={(event) => {
          const selected = event.target.files?.[0];
          if (selected) {
            onSelectFile(selected);
          }
          event.target.value = "";
        }} />
      {file ? <div className="file-selection"><span className="file-symbol"><Icon name="file" size={24} /></span><div className="file-info"><strong>{file.name}</strong><span>{formatBytes(file.size)} · CSV</span></div>
        <button type="button" className="icon-button" onClick={() => onSelectFile(null)} disabled={busy} aria-label="Bỏ file đã chọn"><Icon name="close" size={17} /></button></div> :
        <div className={`upload-dropzone ${dragActive ? "drag-active" : ""}`} onDragEnter={(event) => { event.preventDefault(); dragDepth.current += 1; setDragActive(true); }}
          onDragOver={(event) => event.preventDefault()} onDragLeave={(event) => { event.preventDefault(); dragDepth.current -= 1; if (dragDepth.current <= 0) { setDragActive(false); } }} onDrop={handleDrop}>
          <span className="empty-icon"><Icon name="upload" size={26} /></span><h3>Kéo thả file CSV vào đây</h3><p>hoặc chọn file từ máy của bạn</p>
          <button type="button" className="button button-primary" onClick={() => fileInput.current?.click()} disabled={busy}><Icon name="plus" size={16} /> Chọn CSV</button>
          <span className="upload-limits">Tối đa 10 MB · 50.000 dòng · 100 cột</span>
        </div>}
      {file && <><p className="upload-limits">Giới hạn: 10 MB · 50.000 dòng · 100 cột. Cấu trúc, dòng và cột được kiểm tra sau khi tiếp nhận.</p>
        <div className="upload-actions"><button type="button" className="button button-secondary" onClick={() => fileInput.current?.click()} disabled={busy}>Đổi file</button>
          <button type="submit" className="button button-primary" disabled={busy || !!fileError}>{busy ? <><span className="spinner spinner-small" />{importer.phase === "creating" ? "Đang tạo session…" : "Đang upload…"}</> : <><Icon name="upload" size={17} /> Upload CSV</>}</button></div></>}
      <ProgressSteps active={activeStep} />
    </form>}

    {importer.accepted && !complete && <section className="card" aria-label="Theo dõi nhập dữ liệu">
      <div className="card-heading"><div><h2>{file?.name || "CSV đang nhập"}</h2><p>{importer.phase === "failed" ? "Chưa tạo được dataset sẵn sàng sử dụng." : "File đã được tiếp nhận. Dữ liệu đang được kiểm tra."}</p></div><span className={`badge ${importer.phase === "failed" ? "badge-warning" : "badge-info"}`}>{importer.phase === "failed" ? "Nhập thất bại" : "Chưa sẵn sàng"}</span></div>
      <div className="import-activity" role="status" aria-live="polite">{importer.tracking ? <span className="spinner" /> : <Icon name={importer.phase === "failed" ? "warning" : "info"} size={22} />}
        <div><strong>{importer.phase === "failed" ? "Kiểm tra dữ liệu chưa đạt" : !importer.tracking ? "Đang chờ kết nối để theo dõi" : importer.run?.status === "queued" ? "Đang chờ nhập dữ liệu" : importer.run?.status === "waiting_input" ? "Yêu cầu đang chờ thông tin bổ sung" : "Đang kiểm tra CSV"}</strong>
          <p>{importer.run?.status === "waiting_input" ? (importer.run.pending_input?.question || "Cần xử lý thông tin bổ sung tại AI Service.") : "Kiểm tra định dạng, số dòng, số cột và phiên bản ban đầu."}</p></div></div>
      <details className="import-details"><summary>Thông tin yêu cầu</summary>Run: {importer.accepted.run_id}<br />Dataset: {importer.accepted.dataset_id}</details>
      <ProgressSteps active={activeStep} />
      {importer.phase === "failed" && <button className="button button-secondary" type="button" onClick={() => { importer.reset(); onSelectFile(null); }}>Chọn CSV khác</button>}
    </section>}

    {complete && <DatasetDetails dataset={complete} />}
    {!complete && <div className="helper-note"><Icon name="info" size={17} /><div><strong>Một Project, một dataset</strong><p>File CSV gốc được giữ nguyên. Để làm việc với CSV khác, hãy tạo Project mới.</p></div></div>}
  </div>;
}

function ProgressSteps({ active }: { active: number }) {
  return <ol className="progress-steps" aria-label="Các bước nhập dữ liệu">{["Chọn CSV", "Upload", "Kiểm tra dữ liệu"].map((label, index) =>
    <li key={label} className={index < active ? "step-complete" : index === active ? "step-active" : ""} aria-current={index === active ? "step" : undefined}>
      <span>{index < active ? <Icon name="check" size={12} /> : index + 1}</span>{label}</li>)}</ol>;
}

function DatasetDetails({ dataset }: { dataset: DatasetResponse }) {
  const preview = dataset.preview;
  return <>
    <section className="card" aria-label="Metadata">
      <div className="card-heading"><div><h2 className="filename">{dataset.filename}</h2><p>CSV đã kiểm tra hợp lệ</p></div><span className="badge badge-success"><Icon name="check" size={12} /> Bản hiện hành</span></div>
      <div className="metrics-grid"><div><span className="metric-label">SỐ DÒNG</span><strong className="metric-value">{dataset.row_count?.toLocaleString("vi-VN") ?? "—"}</strong></div>
        <div><span className="metric-label">SỐ CỘT</span><strong className="metric-value">{dataset.column_count?.toLocaleString("vi-VN") ?? "—"}</strong></div>
        <div><span className="metric-label">DUNG LƯỢNG CSV</span><strong className="metric-value metric-size">{formatBytes(dataset.size_bytes)}</strong></div></div>
      <p className="metadata-footer">Version: {dataset.current_version_id} · Revision: {dataset.revision}</p>
    </section>
    <section className="card" aria-label="Schema"><div className="card-heading"><div><h2>Schema</h2><p>Kiểu dữ liệu được nhận diện từ CSV đã nhập.</p></div><span className="badge badge-neutral">{dataset.columns.length} cột</span></div>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Bảng schema, cuộn ngang nếu cần"><table><thead><tr><th scope="col">Tên cột</th><th scope="col">Kiểu dữ liệu</th><th scope="col">Vai trò</th></tr></thead><tbody>
        {dataset.columns.map((column) => <tr key={column.name}><td>{column.name}</td><td><span className="column-type">{column.dtype}</span></td><td className="muted">Chưa xác nhận</td></tr>)}
      </tbody></table></div>
    </section>
    <section className="card" aria-label="Preview"><div className="card-heading"><div><h2>Preview dữ liệu</h2><p>Các dòng dữ liệu từ phiên bản đang xem.</p></div><span className="badge badge-info">{preview?.rows.length ?? 0} dòng hiển thị</span></div>
      {preview && preview.rows.length > 0 ? <><div className="table-scroll" tabIndex={0} role="region" aria-label="Bảng preview, cuộn ngang nếu cần"><table><thead><tr>{preview.columns.map((column) => <th key={column.name} scope="col">{column.name}</th>)}</tr></thead>
        <tbody>{preview.rows.map((row, index) => <tr key={`${preview.offset ?? 0}-${index}`}>{preview.columns.map((column) => <td key={column.name} title={row[column.name] == null ? "Giá trị thiếu" : String(row[column.name])}>{row[column.name] == null ? <span className="cell-null">—</span> : String(row[column.name])}</td>)}</tr>)}</tbody></table></div>
        <p className="table-caption">Hiển thị {preview.rows.length.toLocaleString("vi-VN")} / {preview.total_rows.toLocaleString("vi-VN")} dòng{preview.offset !== null ? ` · Bắt đầu từ dòng ${(preview.offset + 1).toLocaleString("vi-VN")}` : ""} · Version {preview.dataset_version_id}</p>
        {Object.keys(preview.sampling).length > 0 && <p className="table-caption">Sampling: {Object.entries(preview.sampling).map(([key, value]) => `${key}: ${String(value)}`).join(" · ")}</p>}</> :
        <p className="table-caption">Chưa có dòng preview trong phản hồi này.</p>}
    </section>
    <div className="feedback feedback-success"><Icon name="check" size={18} /><div><strong>Dataset đã sẵn sàng để xem</strong><p>Nhập CSV thành công chưa xác nhận dữ liệu sẵn sàng để train. Phân tích và chuẩn bị dữ liệu sẽ được bổ sung sau.</p></div></div>
  </>;
}
