import type { InfiniteData } from "@tanstack/react-query";
import { type PersistedClient, type Persister, removeOldestQuery } from "@tanstack/react-query-persist-client";
import { idle } from "@/lib/idle";

export function persister(key: string): Persister {
  let latest: PersistedClient | null = null;
  let timer = 0;
  let cancel: (() => void) | null = null;

  const save = () => {
    window.clearTimeout(timer);
    timer = 0;
    cancel?.();
    cancel = null;
    let client = latest ?? undefined;
    latest = null;
    if (client) {
      client.clientState.queries = client.clientState.queries.map((query) => {
        if (query.queryKey[0] !== "feed") return query;
        const data = query.state.data as InfiniteData<unknown>;
        if (data.pages.length <= 1) return query;
        const first = { pages: data.pages.slice(0, 1), pageParams: data.pageParams.slice(0, 1) };
        return { ...query, state: { ...query.state, data: first } };
      });
    }
    for (let errorCount = 1; client; errorCount++) {
      try {
        localStorage.setItem(key, JSON.stringify(client));
        return;
      } catch (error) {
        client = removeOldestQuery({ persistedClient: client, error: error as Error, errorCount });
      }
    }
  };

  const flush = () => latest && save();
  addEventListener("pagehide", flush);
  document.addEventListener("visibilitychange", () => document.visibilityState === "hidden" && flush());

  return {
    persistClient: (client) => {
      latest = client;
      if (timer || cancel) return;
      timer = window.setTimeout(() => {
        timer = 0;
        cancel = idle(save, 2000);
      }, 1500);
    },
    restoreClient: () => {
      const saved = localStorage.getItem(key);
      return saved ? (JSON.parse(saved) as PersistedClient) : undefined;
    },
    removeClient: () => localStorage.removeItem(key),
  };
}
