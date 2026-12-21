import { infiniteQueryOptions, type QueryClient, queryOptions, useQuery } from "@tanstack/react-query";
import { setLang } from "@/i18n";
import { api } from "@/lib/api";
import { setBan } from "@/lib/banned";
import { preload } from "@/lib/images";
import { crawl } from "@/lib/crawl";
import { collectionStatsOptions, moduleStatsOptions } from "@/screens/admin/queries";
import { nav } from "@/nav/store";
import type { Collection, CommentTarget, Me, ModuleCard, Period, Platform, Sort } from "@/lib/types";

const remembered = localStorage.getItem("fheta.platform");
const cachedPlatform: Platform | null = remembered === "heroku" || remembered === "ataraxia" || remembered === "hikka" ? remembered : null;

export const useMe = <T = Me>(select?: (me: Me) => T) =>
  useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      const me = await api.me();
      setBan(null);
      setLang(me.lang);
      if (me.platform) localStorage.setItem("fheta.platform", me.platform);
      return me;
    },
    staleTime: 5 * 60_000,
    select,
  });

export function usePlatform(): Platform | null {
  const me = useMe();
  if (me.data) return me.data.platform ?? "heroku";
  return cachedPlatform ?? (me.isError ? "heroku" : null);
}

export const feedOptions = (sort: Sort, platform: Platform | null) =>
  infiniteQueryOptions({
    queryKey: ["feed", sort, platform],
    queryFn: async ({ pageParam }) => {
      const items = await api.feed({ sort, userbot: platform ?? "heroku", limit: 20, offset: pageParam });
      await preload(items.slice(0, pageParam === 0 ? 8 : 20).map((item) => item.icon), pageParam === 0 ? 400 : 250);
      return items;
    },
    initialPageParam: 0,
    getNextPageParam: (last, pages) => (last.length < 20 ? undefined : pages.length * 20),
    enabled: platform !== null,
  });

export const popularCollectionsOptions = () =>
  queryOptions({
    queryKey: ["collections", "popular"],
    queryFn: async () => {
      const found = await api.collections();
      await preload(found.slice(0, 6).map((item) => item.avatar));
      return found;
    },
  });

export const moduleOptions = (id: string) =>
  queryOptions({
    queryKey: ["module", id],
    queryFn: async (): Promise<ModuleCard & { updated_at?: string }> => {
      const found = await api.module(id);
      await preload([found.icon, found.banner, found.owner?.photo, ...found.coauthors.map((item) => item.photo)], 600);
      return found;
    },
  });

export const ratingOptions = (id: string) => queryOptions({ queryKey: ["rating", id], queryFn: () => api.rating(id) });

const ahead = new Map<string, ReturnType<typeof api.comments>>();

export function prefetchComments(target: CommentTarget, offset: number) {
  const key = `${target.kind}:${target.id}:${offset}`;
  if (ahead.has(key)) return;
  const page = api.comments(target, { limit: 20, offset });
  ahead.set(key, page);
  page.then(
    (found) => preload(found.items.flatMap((thread) => [thread, ...thread.replies].map((comment) => comment.author?.photo)).slice(0, 16), 300),
    () => ahead.delete(key),
  );
  setTimeout(() => ahead.get(key) === page && ahead.delete(key), 120_000);
}

export const commentsOptions = (target: CommentTarget) =>
  infiniteQueryOptions({
    queryKey: ["comments", target.kind, target.id],
    initialPageParam: 0,
    queryFn: async ({ pageParam }) => {
      const key = `${target.kind}:${target.id}:${pageParam}`;
      const early = ahead.get(key);
      ahead.delete(key);
      const page = await (early ?? api.comments(target, { limit: 20, offset: pageParam }));
      await preload(page.items.flatMap((thread) => [thread, ...thread.replies].map((comment) => comment.author?.photo)).slice(0, 16), 300);
      return page;
    },
    getNextPageParam: (last, pages) => (last.more ? pages.reduce((sum, page) => sum + page.items.length, 0) : undefined),
  });

export const collectionOptions = (id: string) =>
  queryOptions({
    queryKey: ["collection", id],
    queryFn: async () => {
      const found = await api.collection(id);
      await preload([found.avatar, found.owner.photo, ...found.modules.slice(0, 8).map((item) => item.icon)], 600);
      return found;
    },
  });

const isAdmin = (client: QueryClient) => client.getQueryData<Me>(["me"])?.admin === true;

export function warmModule(client: QueryClient, id: string) {
  return Promise.all([
    isAdmin(client) && client.prefetchQuery(moduleStatsOptions(id)),
    client.prefetchQuery(moduleOptions(id)),
    client.prefetchQuery({ queryKey: ["revisions", id], queryFn: () => api.revisions(id) }),
    client.prefetchQuery(ratingOptions(id)),
    client.prefetchInfiniteQuery(commentsOptions({ kind: "module", id })),
  ]);
}

export function warmCollection(client: QueryClient, id: string) {
  return Promise.all([
    isAdmin(client) && client.prefetchQuery(collectionStatsOptions(id)),
    client.prefetchQuery(collectionOptions(id)),
    client.prefetchInfiniteQuery(commentsOptions({ kind: "collection", id })),
    client.prefetchQuery({ queryKey: ["collection", id, "history"], queryFn: () => api.collectionHistory(id) }),
  ]);
}

const fresh = (client: QueryClient, keys: unknown[][]) => keys.every((queryKey) => client.getQueryState(queryKey)?.status === "success");

let opening = 0;

export function beginOpening() {
  const ticket = ++opening;
  return () => ticket === opening;
}

type Openable = { name: "module"; id: string; card?: ModuleCard } | { name: "collection"; id: string; card?: Collection };

const warmRoute = (client: QueryClient, route: Openable) => (route.name === "module" ? warmModule(client, route.id) : warmCollection(client, route.id));

export function prepare(client: QueryClient, route: Openable) {
  void warmRoute(client, route).catch(() => undefined);
  return nav.prepare(route);
}

export async function open(client: QueryClient, route: Openable) {
  const current = beginOpening();
  const shown = nav.prepare(route);
  const ready =
    (!isAdmin(client) || fresh(client, [["admin", route.name, route.id]])) && (
    route.name === "module"
      ? fresh(client, [["module", route.id], ["rating", route.id], ["comments", "module", route.id]])
      : fresh(client, [["collection", route.id], ["comments", "collection", route.id]]));
  await Promise.race([Promise.all([ready ? null : warmRoute(client, route).catch(() => undefined), shown]), new Promise((resolve) => setTimeout(resolve, 700))]);
  if (!current()) return;
  nav.push(route);
}

export const profileOptions = (repo: string) =>
  queryOptions({
    queryKey: ["profile", repo.toLowerCase()],
    queryFn: async () => {
      const found = await api.profile(repo);
      await preload([found.photo, ...found.modules.slice(0, 8).map((item) => item.icon), ...found.collections.slice(0, 4).map((item) => item.avatar)]);
      return found;
    },
  });

export const personOptions = (key: string) =>
  queryOptions({
    queryKey: ["profile", "person", key],
    queryFn: async () => {
      const found = await api.person(key);
      await preload([found.photo, ...found.modules.slice(0, 8).map((item) => item.icon), ...found.collections.slice(0, 4).map((item) => item.avatar)]);
      return found;
    },
  });

export const developerOptions = (repo: string) =>
  queryOptions({
    queryKey: ["developer", repo],
    queryFn: async () => {
      const data = await api.developer();
      await preload(data.modules.slice(0, 8).map((module) => module.icon));
      return data;
    },
  });

export const statsOptions = (repo: string, days: Period) => queryOptions({ queryKey: ["stats", repo, days], queryFn: () => api.stats(days) });

export const myCollectionsOptions = () =>
  queryOptions({
    queryKey: ["collections", "mine"],
    queryFn: async () => {
      const found = await api.myCollections();
      await preload(found.slice(0, 6).map((item) => item.avatar));
      return found;
    },
  });

export const bindOptions = () => queryOptions({ queryKey: ["bind"], queryFn: api.myBind, staleTime: 15_000 });

export function warmCabinet(client: QueryClient, repo: string | null) {
  void client.prefetchQuery(myCollectionsOptions());
  void client.prefetchQuery(bindOptions());
  if (!repo) return;
  void client.prefetchQuery(developerOptions(repo));
  void client.prefetchQuery(statsOptions(repo, "30"));
  for (const days of ["7", "90", "365"] as const) {
    crawl(`stats:${repo}:${days}`, () => client.prefetchQuery(statsOptions(repo, days)));
  }
}

type Reachable = { kind: "module"; module: Pick<ModuleCard, "id" | "owner"> } | { kind: "collection"; collection: Pick<Collection, "id"> };

export function crawlAll(client: QueryClient, items: Reachable[]) {
  for (const item of items) {
    if (item.kind === "module") {
      crawl(`module:${item.module.id}`, () => warmModule(client, item.module.id));
      const repo = item.module.owner?.repo;
      if (repo) crawl(`profile:${repo.toLowerCase()}`, () => client.prefetchQuery(profileOptions(repo)));
    } else crawl(`collection:${item.collection.id}`, () => warmCollection(client, item.collection.id));
  }
}

export const crawlModules = (client: QueryClient, modules: Pick<ModuleCard, "id" | "owner">[]) =>
  crawlAll(
    client,
    modules.map((module) => ({ kind: "module", module })),
  );
