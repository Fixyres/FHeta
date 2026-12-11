export type Reply = { status: number; body: unknown };

export async function exchange(url: string, init: RequestInit, patience: number): Promise<Reply> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), patience);
  try {
    const response = await fetch(url, { ...init, signal: controller.signal });
    clearTimeout(timer);
    if (response.status === 204) return { status: 204, body: null };
    if (!response.ok) return { status: response.status, body: await response.json().catch(() => null) };
    return { status: response.status, body: await response.json() };
  } catch {
    return { status: 0, body: null };
  } finally {
    clearTimeout(timer);
  }
}
