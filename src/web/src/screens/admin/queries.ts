import { infiniteQueryOptions, type QueryClient, queryOptions } from "@tanstack/react-query";
import { admin } from "@/lib/api";
import { preload } from "@/lib/images";
import type { Voters } from "@/lib/types";
import { crawl } from "@/lib/crawl";
import { useShown } from "@/nav/store";

type State = "pending" | "decided";

export const summaryOptions = () => queryOptions({ queryKey: ["admin", "summary"], queryFn: admin.summary });

export const reviewsOptions = (state: State) => queryOptions({ queryKey: ["admin", "reviews", state], queryFn: () => admin.reviews(state) });

export const reviewOptions = (id: number) =>
  queryOptions({
    queryKey: ["admin", "review", id],
    queryFn: async () => {
      const review = await admin.review(id);
      await preload([review.owner?.photo, ...(review.coauthors ?? []).map((author) => author.photo)]);
      return review;
    },
  });

export const diffOptions = (id: number, settled: boolean) =>
  queryOptions({ queryKey: ["admin", "diff", id, settled], queryFn: () => admin.diff(id), staleTime: settled ? 10 * 60_000 : 30_000, gcTime: 120_000 });

export const bindsOptions = (state: State) => queryOptions({ queryKey: ["admin", "binds", state], queryFn: () => admin.binds(state) });

export const reposOptions = () => queryOptions({ queryKey: ["admin", "repos"], queryFn: admin.repos });

export const userOptions = (query: number | string) =>
  queryOptions({
    queryKey: ["admin", "user", String(query)],
    staleTime: 15_000,
    queryFn: async () => {
      const user = await admin.user(String(query));
      if (user.known) await preload([user.photo]);
      return user;
    },
  });

export const bansOptions = () => queryOptions({ queryKey: ["admin", "bans"], queryFn: admin.bans });

export const logOptions = (actor: number | null) =>
  infiniteQueryOptions({
    queryKey: ["admin", "log", actor],
    queryFn: ({ pageParam }) => admin.log({ before: pageParam || undefined, actor: actor ?? undefined, limit: 50 }),
    initialPageParam: 0,
    getNextPageParam: (last) => (last.length < 50 ? undefined : last.at(-1)?.id),
  });

async function voters(request: Promise<Voters>) {
  const data = await request;
  await preload([data.likes, data.dislikes].flatMap((list) => list.slice(0, 10).map((person) => person.photo)));
  return data;
}

export const moduleStatsOptions = (id: string) => queryOptions({ queryKey: ["admin", "module", id], staleTime: 15_000, queryFn: () => voters(admin.moduleStats(id)) });

export const collectionStatsOptions = (id: string) => queryOptions({ queryKey: ["admin", "collection", id], staleTime: 15_000, queryFn: () => voters(admin.collectionStats(id)) });

export function useLive(every: number, on = true) {
  const shown = useShown();
  return { staleTime: every, refetchInterval: shown && on ? every : false, refetchOnWindowFocus: shown && on } as const;
}

export const refresh = (client: QueryClient) => client.invalidateQueries({ queryKey: ["admin"] });

export function warmAdmin(client: QueryClient) {
  void import("@/screens/admin/ReviewScreen");
  void import("@/screens/admin/UserScreen");
  void client.prefetchQuery(summaryOptions());
  void client.prefetchQuery(reviewsOptions("pending"));
  void client.prefetchQuery(reviewsOptions("decided"));
  for (const state of ["pending", "decided"] as const) {
    crawl(`admin-review-${state}`, async () => {
      const [review] = await client.ensureQueryData(reviewsOptions(state));
      if (!review) return;
      client.setQueryData(reviewOptions(review.id).queryKey, review);
      await client.prefetchQuery(diffOptions(review.id, state === "decided"));
    });
  }
  void client.prefetchQuery(bindsOptions("pending"));
  void client.prefetchQuery(bindsOptions("decided"));
  void client.prefetchQuery(reposOptions());
  void client.prefetchQuery(bansOptions());
  void client.prefetchInfiniteQuery(logOptions(null));
}
