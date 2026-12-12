import { infiniteQueryOptions, queryOptions, useQuery } from "@tanstack/react-query";
import { setLang } from "@/i18n";
import { api } from "@/lib/api";
import { setBan } from "@/lib/banned";
import { preload } from "@/lib/images";
import type { CommentTarget, Me, ModuleCard, Platform, Sort } from "@/lib/types";

const remembered = localStorage.getItem("fheta.platform");
const cachedPlatform: Platform | null = remembered === "heroku" || remembered === "ataraxia" ? remembered : null;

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
      if (pageParam === 0) void preload(items.slice(0, 8).map((item) => item.icon));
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
      void preload(found.slice(0, 6).map((item) => item.avatar));
      return found;
    },
  });

export const moduleOptions = (id: string) =>
  queryOptions({
    queryKey: ["module", id],
    queryFn: async (): Promise<ModuleCard & { updated_at?: string }> => {
      const found = await api.module(id);
      void preload([found.icon, found.banner, found.owner?.photo, ...found.coauthors.map((item) => item.photo)], 1200);
      return found;
    },
  });

export const ratingOptions = (id: string) => queryOptions({ queryKey: ["rating", id], queryFn: () => api.rating(id) });

export const commentsOptions = (target: CommentTarget) =>
  infiniteQueryOptions({
    queryKey: ["comments", target.kind, target.id],
    initialPageParam: 0,
    queryFn: async ({ pageParam }) => {
      const page = await api.comments(target, { limit: 20, offset: pageParam });
      void preload(page.items.flatMap((thread) => [thread, ...thread.replies].map((comment) => comment.author?.photo)).slice(0, 16));
      return page;
    },
    getNextPageParam: (last, pages) => (last.more ? pages.reduce((sum, page) => sum + page.items.length, 0) : undefined),
  });

export const collectionOptions = (id: string) =>
  queryOptions({
    queryKey: ["collection", id],
    queryFn: async () => {
      const found = await api.collection(id);
      void preload([found.avatar, found.owner.photo, ...found.modules.slice(0, 8).map((item) => item.icon)], 1200);
      return found;
    },
  });

export const profileOptions = (repo: string) =>
  queryOptions({
    queryKey: ["profile", repo.toLowerCase()],
    queryFn: async () => {
      const found = await api.profile(repo);
      void preload([found.photo, ...found.modules.slice(0, 8).map((item) => item.icon)]);
      return found;
    },
  });
