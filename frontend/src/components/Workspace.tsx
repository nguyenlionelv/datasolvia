import { useEffect, useRef, useState, type CSSProperties, type PointerEvent, type ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

export type WorkspacePage = "dataset" | "analysis" | "preparation" | "version";

const pages: { id: WorkspacePage; label: string; icon: IconName }[] = [
  { id: "dataset", label: "Dataset", icon: "dataset" },
  { id: "analysis", label: "Analysis", icon: "analysis" },
  { id: "preparation", label: "Preparation", icon: "preparation" },
  { id: "version", label: "Version", icon: "version" },
];

export function Workspace({ children, page, onPageChange, projectName, filename,
  sessionId, onNewProject, busy, connectionControl, importMessage }: {
  children: ReactNode;
  page: WorkspacePage;
  onPageChange: (page: WorkspacePage) => void;
  projectName: string;
  filename?: string;
  sessionId?: string;
  onNewProject: () => void;
  busy: boolean;
  connectionControl: ReactNode;
  importMessage: string;
}) {
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 760);
  const [chatOpen, setChatOpen] = useState(() => window.innerWidth > 1100);
  const [chatWidth, setChatWidth] = useState(340);
  const [narrow, setNarrow] = useState(() => window.innerWidth <= 760);
  const [chatOverlay, setChatOverlay] = useState(() => window.innerWidth <= 1100);
  const shellRef = useRef<HTMLDivElement>(null);
  const sidebarToggle = useRef<HTMLButtonElement>(null);
  const chatToggle = useRef<HTMLButtonElement>(null);
  const sidebarPanel = useRef<HTMLElement>(null);
  const chatPanel = useRef<HTMLElement>(null);
  const currentPage = pages.find((item) => item.id === page)!;

  useEffect(() => {
    const sidebarQuery = window.matchMedia("(max-width: 760px)");
    const chatQuery = window.matchMedia("(max-width: 1100px)");
    function changeSidebar(event: MediaQueryListEvent) {
      setNarrow(event.matches);
      if (event.matches) {
        setSidebarOpen(false);
      }
    }
    function changeChat(event: MediaQueryListEvent) {
      setChatOverlay(event.matches);
      if (event.matches) {
        setChatOpen(false);
      }
    }
    sidebarQuery.addEventListener("change", changeSidebar);
    chatQuery.addEventListener("change", changeChat);
    return () => {
      sidebarQuery.removeEventListener("change", changeSidebar);
      chatQuery.removeEventListener("change", changeChat);
    };
  }, []);

  useEffect(() => {
    if (narrow && sidebarOpen) {
      sidebarPanel.current?.querySelector<HTMLButtonElement>(".sidebar-close")?.focus();
    } else if (chatOverlay && chatOpen) {
      chatPanel.current?.querySelector<HTMLButtonElement>("button:not(:disabled)")?.focus();
    }
  }, [narrow, sidebarOpen, chatOverlay, chatOpen]);

  function closeSidebar() {
    setSidebarOpen(false);
    sidebarToggle.current?.focus();
  }

  function closeChat() {
    setChatOpen(false);
    chatToggle.current?.focus();
  }

  function resizeChat(event: PointerEvent<HTMLDivElement>) {
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
  }

  function moveResize(event: PointerEvent<HTMLDivElement>) {
    if (!event.currentTarget.hasPointerCapture(event.pointerId)) {
      return;
    }

    const bounds = shellRef.current?.getBoundingClientRect();
    if (bounds) {
      setChatWidth(Math.max(280, Math.min(480, bounds.right - event.clientX)));
    }
  }

  function navigate(next: WorkspacePage) {
    onPageChange(next);
    if (window.matchMedia("(max-width: 760px)").matches) {
      setSidebarOpen(false);
    }
  }

  return (
    <div ref={shellRef} className={`app-shell ${sidebarOpen ? "" : "sidebar-closed"} ${chatOpen ? "" : "chat-closed"}`}
      style={{ "--chat-width": `${chatWidth}px` } as CSSProperties}
      onKeyDown={(event) => {
        const overlay = narrow && sidebarOpen ? sidebarPanel.current
          : chatOverlay && chatOpen ? chatPanel.current : null;
        if (event.key === "Tab" && overlay) {
          const focusable = overlay.querySelectorAll<HTMLElement>("a[href], button:not(:disabled), input:not(:disabled), textarea:not(:disabled), [tabindex='0']");
          const first = focusable[0];
          const last = focusable[focusable.length - 1];
          if ((event.shiftKey && (document.activeElement === first || !overlay.contains(document.activeElement))) ||
            (!event.shiftKey && (document.activeElement === last || !overlay.contains(document.activeElement)))) {
            event.preventDefault();
            (event.shiftKey ? last : first)?.focus();
          }
        }

        if (event.key === "Escape") {
          if (narrow && sidebarOpen) {
            closeSidebar();
          } else if (chatOpen) {
            closeChat();
          }
        }
      }}>
      <a className="skip-link" href="#workspace-content">Đến vùng làm việc</a>
      {sidebarOpen && <button className="sidebar-scrim" aria-label="Đóng điều hướng" onClick={closeSidebar} />}
      <aside ref={sidebarPanel} className="project-sidebar" aria-label="Điều hướng Project" inert={!sidebarOpen}
        role={narrow && sidebarOpen ? "dialog" : undefined} aria-modal={narrow && sidebarOpen ? true : undefined}>
        <button className="icon-button sidebar-close" aria-label="Đóng sidebar" onClick={closeSidebar}><Icon name="close" size={18} /></button>
        <a href="#dataset" className="brand" onClick={() => navigate("dataset")}>
          <span className="brand-symbol"><Icon name="analysis" size={23} /></span>
          <span>Data Agent<span className="brand-caption">DATA ANALYSIS WORKSPACE</span></span>
        </a>
        <div className="sidebar-section-label">PROJECT ĐANG LÀM VIỆC</div>
        <div className="project-switcher"><span className="project-initial">{projectName.slice(0, 1).toUpperCase() || "P"}</span>
          <div><strong>{projectName || "Project mới"}</strong><span>1 dataset mỗi Project</span></div>
        </div>
        <button className="button button-subtle new-project" onClick={onNewProject} disabled={busy}>
          <Icon name="plus" size={17} /> Tạo Project mới
        </button>
        <nav className="page-navigation" aria-label="Các trang trong Project">
          {pages.map((item) => <a key={item.id} href={`#${item.id}`} className={`nav-item ${page === item.id ? "active" : ""}`}
            aria-current={page === item.id ? "page" : undefined} onClick={() => navigate(item.id)}>
            <Icon name={item.icon} size={19} /><span>{item.label}</span>
            {item.id === "dataset" && filename && <span className="nav-count">1</span>}
          </a>)}
        </nav>
        <div className="sidebar-dataset"><span className="sidebar-section-label">DATASET</span>
          <div className="sidebar-file"><Icon name="file" size={18} /><span>{filename || "Chưa có dataset"}</span></div>
          <p>File gốc và thông tin dataset.</p>
        </div>
        <div className="sidebar-footer">{connectionControl}<span className="local-label"><span /> Workspace cá nhân</span></div>
      </aside>
      <section className="workspace-main">
        <header className="workspace-header">
          <button ref={sidebarToggle} className="icon-button" onClick={() => setSidebarOpen((value) => !value)}
            aria-expanded={sidebarOpen} aria-label={sidebarOpen ? "Thu gọn điều hướng" : "Mở điều hướng"}><Icon name="menu" /></button>
          <div className="breadcrumb"><span>{projectName || "Project mới"}</span><Icon name="arrow" size={14} /><strong>{currentPage.label}</strong></div>
          <button ref={chatToggle} className={`button button-subtle chat-toggle ${chatOpen ? "selected" : ""}`}
            onClick={() => setChatOpen((value) => !value)} aria-label="Trợ lý" aria-expanded={chatOpen} aria-controls={chatOpen ? "agent-panel" : undefined}>
            <Icon name="chat" size={18} /><span>Trợ lý</span>
          </button>
        </header>
        <main id="workspace-content" className="workspace-scroll" tabIndex={-1}>{children}</main>
      </section>
      {chatOpen && <>
        <div className="chat-resize" role="separator" aria-label="Điều chỉnh chiều rộng chat" aria-orientation="vertical"
          aria-valuenow={chatWidth} aria-valuemin={280} aria-valuemax={480} tabIndex={0}
          onPointerDown={resizeChat} onPointerMove={moveResize}
          onPointerUp={(event) => event.currentTarget.releasePointerCapture(event.pointerId)}
          onKeyDown={(event) => {
            if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
              event.preventDefault();
              setChatWidth((width) => Math.max(280, Math.min(480, width + (event.key === "ArrowLeft" ? 20 : -20))));
            }
          }}><span /></div>
        <aside ref={chatPanel} className="agent-panel" id="agent-panel" aria-label="Chat với Agent"
          role={chatOverlay ? "dialog" : undefined} aria-modal={chatOverlay ? true : undefined}>
          <header className="agent-header"><div><span className="agent-title"><Icon name="spark" size={18} /> Trợ lý dữ liệu</span><span className="muted small">Chat Agent · Chưa triển khai</span></div>
            <button className="icon-button" aria-label="Đóng chat" onClick={closeChat}><Icon name="close" size={18} /></button>
          </header>
          <div className="chat-session"><span className="session-label">SESSION</span><span title={sessionId}>{sessionId ? `${sessionId.slice(0, 18)}${sessionId.length > 18 ? "…" : ""}` : "Chưa tạo session"}</span>
            <button className="icon-button" disabled aria-label="Chọn session (chưa triển khai)"><Icon name="down" size={16} /></button></div>
          <div className="chat-conversation">
            <span className="assistant-avatar"><Icon name="spark" size={20} /></span>
            <div className="assistant-message"><strong>Bắt đầu từ dữ liệu của bạn</strong><p>Chọn một file CSV để xem cấu trúc và những dòng dữ liệu đầu tiên.</p>
              <p className="muted">Khi tính năng chat sẵn sàng, bạn có thể đặt câu hỏi tại đây. Bảng và biểu đồ sẽ xuất hiện trong vùng làm việc.</p>
            </div>
            {importMessage && <div className="chat-context-note"><span className="status-dot" /><p>{importMessage}</p></div>}
          </div>
          <div className="chat-composer-area"><div className="composer-context"><Icon name="file" size={14} /><span>{filename || "Chưa có dữ liệu"}</span></div>
            <div className="chat-composer"><label className="sr-only" htmlFor="chat-message">Tin nhắn cho Agent</label><textarea id="chat-message" disabled placeholder="Chat phân tích sẽ có ở bước tiếp theo…" rows={3} />
              <div className="composer-toolbar"><span>Chưa triển khai</span><button className="send-button" disabled aria-label="Gửi tin nhắn (chưa triển khai)"><Icon name="send" size={17} /></button></div></div>
          </div>
        </aside>
      </>}
    </div>
  );
}

export function FuturePage({ page }: { page: Exclude<WorkspacePage, "dataset"> }) {
  const content = {
    analysis: { title: "Analysis", subtitle: "Khám phá dữ liệu qua câu hỏi, bảng và biểu đồ.", icon: "analysis" as const, detail: "Kết quả của mỗi yêu cầu sẽ được giữ theo thứ tự thời gian trong session đang chọn." },
    preparation: { title: "Preparation", subtitle: "Chuẩn bị dữ liệu, đối chiếu thay đổi và xem điều kiện bàn giao.", icon: "preparation" as const, detail: "Trạng thái xử lý hoàn tất và mức sẵn sàng để train sẽ được hiển thị riêng." },
    version: { title: "Version", subtitle: "Xem CSV gốc và các phiên bản của dataset.", icon: "version" as const, detail: "Lịch sử, xem lại, khôi phục phiên bản và download sẽ được bổ sung trong giai đoạn tiếp theo." },
  }[page];

  return <div className="page-content"><div className="page-heading"><div><span className="eyebrow">WORKSPACE</span><h1>{content.title}</h1><p>{content.subtitle}</p></div><span className="badge badge-neutral">Chưa triển khai</span></div>
    <section className="empty-card future-empty"><div className="empty-icon"><Icon name={content.icon} size={28} /></div><h2>Không gian cho bước tiếp theo</h2><p>{content.detail}</p><a className="button button-secondary" href="#dataset"><Icon name="dataset" size={17} /> Về Dataset</a></section></div>;
}
