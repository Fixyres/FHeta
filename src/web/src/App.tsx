import { MutationCache, QueryClient } from "@tanstack/react-query";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { MotionConfig } from "motion/react";
import { startTransition, useEffect } from "react";
import { ApiError } from "@/lib/api";
import { useBan } from "@/lib/banned";
import { tween } from "@/lib/motion";
import { idle } from "@/lib/idle";
import { persister } from "@/lib/persist";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import { useBackButton } from "@/nav/back";
import { Navigator } from "@/nav/Navigator";
import { nav } from "@/nav/store";
import { TabBar } from "@/nav/TabBar";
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

const heavy = new Set(["source", "diff", "search", "bind-review", "binds"]);

function Background() {
  useBackButton();
  useMe();
  return null;
}

function Shell() {
  useEffect(() => {
    let cancel = () => {};
    const timer = setTimeout(() => {
      cancel = idle(() => startTransition(() => nav.warm()), 1500);
    }, 900);
    return () => {
      clearTimeout(timer);
      cancel();
    };
  }, []);
  return (
    <>
      <Background />
      <Navigator />
      <TabBar />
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
