import { useEffect, useState } from "react";
import { checkConnection } from "./api/health";
import { Icon } from "./components/Icon";
import { FuturePage, Workspace, type WorkspacePage } from "./components/Workspace";
import { DatasetPage } from "./features/dataset/DatasetPage";
import { validateCsvFile } from "./features/upload";
import { useCsvImport } from "./features/upload/useCsvImport";
import { useAnalysis } from "./features/chat/useAnalysis";
import { AnalysisPage } from "./features/chat/AnalysisPage";
import { analysisResultFromHash, analysisResultHash } from "./features/chat/navigation";

function pageFromHash(hash: string): WorkspacePage {
  const page = hash.slice(1).split("/")[0];
  return page === "analysis" || page === "preparation" || page === "version" ? page : "dataset";
}

export default function App() {
  const [navigation, setNavigation] = useState(() => ({ hash: window.location.hash, key: 0 }));
  const page = pageFromHash(navigation.hash);
  const [projectName, setProjectName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [message, setMessage] = useState("Chưa kiểm tra kết nối.");
  const [loading, setLoading] = useState(false);
  const importer = useCsvImport();
  const analysis = useAnalysis(importer.session?.session_id, importer.dataset);
  const busy = ["creating", "uploading", "importing"].includes(importer.phase) || !!analysis.active;

  useEffect(() => {
    const updatePage = () => {
      const hash = window.location.hash;
      setNavigation((current) => current.hash === hash ? current : { hash, key: current.key + 1 });
    };
    window.addEventListener("hashchange", updatePage);
    window.addEventListener("popstate", updatePage);
    return () => {
      window.removeEventListener("hashchange", updatePage);
      window.removeEventListener("popstate", updatePage);
    };
  }, []);

  function navigate(hash: string) {
    if (window.location.hash !== hash) {
      window.history.pushState(null, "", hash);
    }

    setNavigation((current) => ({ hash, key: current.key + 1 }));
  }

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
    navigate("#dataset");
    requestAnimationFrame(() => document.getElementById("project-name")?.focus());
  }

  const context = importer.phase === "ready"
    ? "Đã nhập CSV hợp lệ. Metadata, schema và preview đã có trong Dataset."
    : importer.accepted
      ? importer.phase === "cancelled" ? "Tác vụ nhập CSV đã được hủy." : importer.phase === "failed" ? "Nhập CSV chưa thành công. Xem lỗi trong Dataset." : "CSV đã được tiếp nhận. Dataset chỉ sẵn sàng khi kiểm tra hoàn tất."
      : "CSV tối đa 10 MB, 50.000 dòng và 100 cột.";

  return (
    <Workspace page={page} onPageChange={(next) => navigate(`#${next}`)}
      onOpenResult={(turnId) => navigate(analysisResultHash(turnId))} projectName={projectName}
      filename={importer.dataset?.filename ?? file?.name} sessionId={importer.session?.session_id}
      onNewProject={newProject} busy={busy} importMessage={context} analysis={analysis}
      connectionControl={<><button className="button button-subtle" type="button" onClick={handleCheck} disabled={loading}>
        <Icon name="link" size={16} />{loading ? "Đang kiểm tra..." : "Kiểm tra kết nối"}</button>
        <p className="connection-message" role="status" aria-live="polite">{message}</p></>}>
      {page === "dataset" ? <DatasetPage projectName={projectName} onProjectNameChange={setProjectName}
        file={file} onSelectFile={selectFile} fileError={fileError} importer={importer} />
        : page === "analysis" ? <AnalysisPage turns={analysis.turns} ready={analysis.ready}
          targetId={analysisResultFromHash(navigation.hash)} navigationKey={navigation.key} /> : <FuturePage page={page} />}
    </Workspace>
  );
}
