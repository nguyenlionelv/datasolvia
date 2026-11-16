export async function checkConnection(): Promise<string> {
  const response = await fetch("/api/v1/health", { signal: AbortSignal.timeout(8000) });
  if (!response.ok) throw new Error("Health check failed.");
  return "Đã kết nối React → Node.js → FastAPI.";
}
