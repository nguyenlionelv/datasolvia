import { isAIServiceHealth } from "@data-agent/contracts";

export async function pingAIService(
  aiServiceUrl: string,
  requestId: string,
  timeoutMs = 5000,
): Promise<boolean> {
  try {
    const response = await fetch(`${aiServiceUrl}/internal/v1/health`, {
      headers: { "X-Request-ID": requestId },
      signal: AbortSignal.timeout(timeoutMs),
      redirect: "error",
    });

    if (!response.ok) {
      await response.body?.cancel();
      return false;
    }

    const health: unknown = await response.json();
    return isAIServiceHealth(health);
  } catch {
    return false;
  }
}
