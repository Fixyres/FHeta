export type Reply = { status: number; body: unknown; retryAfter?: number };

export async function exchange(url: string, init: RequestInit, patience: number): Promise<Reply> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), patience);
  try {
    const response = await fetch(url, { ...init, signal: controller.signal });
    clearTimeout(timer);
    if (response.status === 204) return { status: 204, body: null };
    if (!response.ok) {
      const header = response.headers.get("Retry-After");
      const seconds = header && /^\d+$/.test(header) ? Number(header) : 0;
      return {
        status: response.status,
        body: await response.json().catch(() => null),
        retryAfter: seconds > 0 && Number.isSafeInteger(seconds * 1000) ? seconds : undefined,
      };
    }
    return { status: response.status, body: await response.json() };
  } catch {
    return { status: 0, body: null };
  } finally {
    clearTimeout(timer);
  }
}
