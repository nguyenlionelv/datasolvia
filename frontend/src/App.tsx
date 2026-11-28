import { useEffect, useState } from "react";
import { checkConnection } from "./api/health";
import { Icon } from "./components/Icon";
import { FuturePage, Workspace, type WorkspacePage } from "./components/Workspace";
import { DatasetPage } from "./features/dataset/DatasetPage";
import { validateCsvFile } from "./features/upload";
import { useCsvImport } from "./features/upload/useCsvImport";

function pageFromHash(): WorkspacePage {
  const page = window.location.hash.slice(1);
  return page === "analysis" || page === "preparation" || page === "version" ? page : "dataset";
}

export default function App() {
  const [page, setPage] = useState<WorkspacePage>(pageFromHash);
  const [projectName, setProjectName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [message, setMessage] = useState("Chưa kiểm tra kết nối.");
  const [loading, setLoading] = useState(false);
  const importer = useCsvImport();
  const busy = ["creating", "uploading", "importing"].includes(importer.phase);

  useEffect(() => {
    const updatePage = () => setPage(pageFromHash());
    window.addEventListener("hashchange", updatePage);
    return () => window.removeEventListener("hashchange", updatePage);
  }, []);

  async function handleCheck() {
    setLoading(true);
    setMessage("Đang kiểm tra...");
    try {
      setMessage(await checkConnection());
    } catch {
      setMessage("Chưa kết nối được. Kiểm tra backend và AI Service.");
    } finally {
      setLoading(false);
    }
  }

  function selectFile(next: File | null, error?: string) {
    const validationError = error ?? (next ? validateCsvFile(next) : null);
    setFileError(validationError);
    setFile(validationError ? null : next);
    importer.fileChanged();
  }

  function newProject() {
    if ((importer.session || importer.accepted) && !window.confirm("Tạo Project mới? Giao diện sẽ mở workspace trống và bỏ liên kết mở lại tác vụ gần nhất trên trình duyệt này. Dữ liệu đã gửi vẫn được giữ trên hệ thống.")) {
      return;
    }

    importer.reset();
    setProjectName("");
    setFile(null);
    setFileError(null);
    setPage("dataset");
    window.location.hash = "dataset";
    requestAnimationFrame(() => document.getElementById("project-name")?.focus());
  }

  const context = importer.phase === "ready"
    ? "Đã nhập CSV hợp lệ. Metadata, schema và preview đã có trong Dataset."
    : importer.accepted
      ? importer.phase === "cancelled" ? "Tác vụ nhập CSV đã được hủy." : importer.phase === "failed" ? "Nhập CSV chưa thành công. Xem lỗi trong Dataset." : "CSV đã được tiếp nhận. Dataset chỉ sẵn sàng khi kiểm tra hoàn tất."
      : "CSV tối đa 10 MB, 50.000 dòng và 100 cột.";

  return (
    <Workspace page={page} onPageChange={setPage} projectName={projectName}
      filename={importer.dataset?.filename ?? file?.name} sessionId={importer.session?.session_id}
      onNewProject={newProject} busy={busy} importMessage={context}
      connectionControl={<><button className="button button-subtle" type="button" onClick={handleCheck} disabled={loading}>
        <Icon name="link" size={16} />{loading ? "Đang kiểm tra..." : "Kiểm tra kết nối"}</button>
        <p className="connection-message" role="status" aria-live="polite">{message}</p></>}>
      {page === "dataset" ? <DatasetPage projectName={projectName} onProjectNameChange={setProjectName}
        file={file} onSelectFile={selectFile} fileError={fileError} importer={importer} /> : <FuturePage page={page} />}
    </Workspace>
  );
}
