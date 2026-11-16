import { useState } from "react";
import { checkConnection } from "./api/health";
export default function App() {
  const [message, setMessage] = useState("Chưa kiểm tra kết nối.");
  const [loading, setLoading] = useState(false);
  async function handleCheck() {
    setLoading(true);
    setMessage("Đang kiểm tra...");
    try { setMessage(await checkConnection()); }
    catch { setMessage("Chưa kết nối được. Kiểm tra backend và AI Service."); }
    finally { setLoading(false); }
  }
  return (
    <main className="container">
      <h1>Data Analysis AI Agent</h1>
      <p>Khung dự án. Upload, chat, xử lý dữ liệu và agent chưa được triển khai.</p>
      <button type="button" onClick={handleCheck} disabled={loading}>
        {loading ? "Đang kiểm tra..." : "Kiểm tra kết nối"}
      </button>
      <p role="status" aria-live="polite">{message}</p>
    </main>
  );
}
