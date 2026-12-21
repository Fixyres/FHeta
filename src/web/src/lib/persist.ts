import type { InfiniteData } from "@tanstack/react-query";
import { type PersistedClient, type Persister, removeOldestQuery } from "@tanstack/react-query-persist-client";
import { calmIn, idle } from "@/lib/idle";
import { preload } from "@/lib/images";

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
      const plan = () => {
        const wait = calmIn();
        timer = wait > 0 ? window.setTimeout(plan, wait + 30) : 0;
        if (!timer) cancel = idle(save, 2000);
      };
      timer = window.setTimeout(plan, 1500);
    },
    restoreClient: async () => {
      const saved = localStorage.getItem(key);
      if (!saved) return undefined;
      const client = JSON.parse(saved) as PersistedClient;
      const images: unknown[] = [];
      for (const query of client.clientState.queries) {
        const data = query.state.data;
        if (query.queryKey[0] === "feed") images.push(...((data as InfiniteData<{ icon?: string | null }[]>).pages[0] ?? []).slice(0, 8).map((item) => item.icon));
        else if (query.queryKey[0] === "collections" && Array.isArray(data)) images.push(...data.slice(0, 6).map((item: { avatar?: string | null }) => item.avatar));
      }
      await preload(images.filter((src): src is string => typeof src === "string"), 250);
      return client;
    },
    removeClient: () => localStorage.removeItem(key),
  };
}
