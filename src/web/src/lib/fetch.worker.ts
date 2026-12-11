import { exchange } from "@/lib/exchange";

const scope = globalThis as unknown as Worker;

scope.onmessage = async ({ data }: MessageEvent<{ id: number; url: string; headers: Record<string, string> }>) => {
  scope.postMessage({ id: data.id, ...(await exchange(data.url, { headers: data.headers }, Number(import.meta.env.VITE_READ_TIMEOUT))) });
};
