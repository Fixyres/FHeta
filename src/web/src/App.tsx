import { MutationCache, QueryClient, useQueryClient } from "@tanstack/react-query";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { MotionConfig } from "motion/react";
import { startTransition, useEffect, useState } from "react";
import { ApiError } from "@/lib/api";
import { useBan } from "@/lib/banned";
import { tween } from "@/lib/motion";
import { persister } from "@/lib/persist";
import { useMe, warmCabinet } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import { useBackButton } from "@/nav/back";
import { Navigator } from "@/nav/Navigator";
import { nav } from "@/nav/store";
import { TabBar } from "@/nav/TabBar";
import { warmAdmin } from "@/screens/admin/queries";
import { Banned } from "@/screens/banned/Banned";

declare const __BUILD__: string;

const client = new QueryClient({
  mutationCache: new MutationCache({
    onError: (_error, _variables, _result, mutation) => {
      if (mutation.meta?.quiet !== true) haptic("error");
    },
  }),
  defaultOptions: {
    queries: {
      staleTime: 5 * 60_000,
      gcTime: 24 * 60 * 60_000,
      refetchOnWindowFocus: false,
      retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status < 500),
      networkMode: "always",
    },
    mutations: { networkMode: "always" },
  },
});

const saved = persister(`fheta.cache.${telegramUser()?.id ?? 0}`);

const heavy = new Set(["source", "diff", "search", "bind-review", "binds", "admin", "bind", "developer", "stats"]);

function Background() {
  useBackButton();
  useMe();
  return null;
}

function Shell() {
  const client = useQueryClient();
  const flag = useMe((me) => me.admin);
  const repo = useMe((me) => me.repo).data;
  const [late, setLate] = useState(false);
  const admin = flag.data;
  const known = admin !== undefined || flag.isError || late;
  useEffect(() => {
    if (known) return;
    const timer = setTimeout(() => setLate(true), 2500);
    return () => clearTimeout(timer);
  }, [known]);
  useEffect(() => {
    if (!admin) return;
    warmAdmin(client);
    startTransition(() => nav.warm("admin"));
  }, [client, admin]);
  useEffect(() => {
    if (!known) return;
    warmCabinet(client, repo ?? null);
    startTransition(() => nav.warm("modules", "cabinet"));
  }, [client, known, repo]);
  return (
    <>
      <Background />
      {known && <Navigator />}
      {known && <TabBar />}
    </>
  );
}

export function App() {
  const ban = useBan();
  useEffect(() => {
    if (!ban) return;
    client.clear();
    saved.removeClient();
  }, [ban]);
  if (ban) return <Banned ban={ban} />;
  return (
    <PersistQueryClientProvider
      client={client}
      persistOptions={{
        persister: saved,
        maxAge: 24 * 60 * 60_000,
        buster: __BUILD__,
        dehydrateOptions: {
          shouldDehydrateQuery: (query) => query.state.status === "success" && !heavy.has(String(query.queryKey[0])),
        },
      }}
      onSuccess={() => client.invalidateQueries({ queryKey: ["me"] })}
    >
      <MotionConfig reducedMotion="user" transition={tween()}>
        <Shell />
      </MotionConfig>
    </PersistQueryClientProvider>
  );
}
