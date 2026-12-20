import { infiniteQueryOptions, type QueryClient, queryOptions } from "@tanstack/react-query";
import { admin } from "@/lib/api";
import { useShown } from "@/nav/store";

type State = "pending" | "decided";

export const summaryOptions = () => queryOptions({ queryKey: ["admin", "summary"], queryFn: admin.summary });

export const reviewsOptions = (state: State) => queryOptions({ queryKey: ["admin", "reviews", state], queryFn: () => admin.reviews(state) });

export const reviewOptions = (id: number) => queryOptions({ queryKey: ["admin", "review", id], queryFn: () => admin.review(id) });

export const bindsOptions = (state: State) => queryOptions({ queryKey: ["admin", "binds", state], queryFn: () => admin.binds(state) });

export const reposOptions = () => queryOptions({ queryKey: ["admin", "repos"], queryFn: admin.repos });

export const userOptions = (query: number | string) => queryOptions({ queryKey: ["admin", "user", String(query)], queryFn: () => admin.user(String(query)) });

export const bansOptions = () => queryOptions({ queryKey: ["admin", "bans"], queryFn: admin.bans });

export const logOptions = (actor: number | null) =>
  infiniteQueryOptions({
    queryKey: ["admin", "log", actor],
    queryFn: ({ pageParam }) => admin.log({ before: pageParam || undefined, actor: actor ?? undefined, limit: 50 }),
    initialPageParam: 0,
    getNextPageParam: (last) => (last.length < 50 ? undefined : last.at(-1)?.id),
  });

export const moduleStatsOptions = (id: string) => queryOptions({ queryKey: ["admin", "module", id], queryFn: () => admin.moduleStats(id) });

export const collectionStatsOptions = (id: string) => queryOptions({ queryKey: ["admin", "collection", id], queryFn: () => admin.collectionStats(id) });

export function useLive(every: number, on = true) {
  const shown = useShown();
  return { staleTime: every, refetchInterval: every, refetchOnWindowFocus: true, subscribed: shown && on } as const;
}

export const refresh = (client: QueryClient) => client.invalidateQueries({ queryKey: ["admin"] });

export function warmAdmin(client: QueryClient) {
  void client.prefetchQuery(summaryOptions());
  void client.prefetchQuery(reviewsOptions("pending"));
  void client.prefetchQuery(reviewsOptions("decided"));
  void client.prefetchQuery(bindsOptions("pending"));
  void client.prefetchQuery(bindsOptions("decided"));
  void client.prefetchQuery(reposOptions());
  void client.prefetchQuery(bansOptions());
  void client.prefetchInfiniteQuery(logOptions(null));
}
