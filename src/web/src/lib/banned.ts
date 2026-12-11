import { useSyncExternalStore } from "react";

export type Ban = { reason: string | null; at: string };

const listeners = new Set<() => void>();
let current: Ban | null = read();

function read(): Ban | null {
  try {
    return JSON.parse(localStorage.getItem("fheta.banned") ?? "null") as Ban | null;
  } catch {
    return null;
  }
}

export function setBan(ban: Ban | null) {
  if (JSON.stringify(ban) === JSON.stringify(current)) return;
  current = ban;
  if (ban) localStorage.setItem("fheta.banned", JSON.stringify(ban));
  else localStorage.removeItem("fheta.banned");
  for (const listener of listeners) listener();
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

export const useBan = () => useSyncExternalStore(subscribe, () => current);
