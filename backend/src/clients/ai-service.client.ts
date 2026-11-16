import { config } from "../config.js";
export async function pingAIService(): Promise<boolean> {
  try {
    const response = await fetch(config.aiServiceUrl + "/internal/v1/health", { signal: AbortSignal.timeout(5000) });
    return response.ok;
  } catch { return false; }
}
// TODO: thêm upload, download, SSE và các API nghiệp vụ.
