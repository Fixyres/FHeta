import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { usePrerender } from "@/nav/prerender";
import { intent } from "@/lib/intent";
import { beginOpening, open, personOptions, prepare, profileOptions, useMe, warmCollection, warmModule } from "@/lib/queries";
import { haptic, tg } from "@/lib/telegram";
import type { Who } from "@/lib/types";
import type { Route } from "@/nav/routes";
import { nav } from "@/nav/store";
import { Person, who } from "@/screens/admin/Person";
import { diffOptions, logOptions, reposOptions, reviewOptions, userOptions } from "@/screens/admin/queries";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";

export type Target =
  | { kind: "user"; id: number }
  | { kind: "review"; id: number }
  | { kind: "module"; id: string }
  | { kind: "collection"; id: string }
  | { kind: "repo"; repo: string; bound?: boolean };

function bound(client: QueryClient, repo: string) {
  const name = repo.toLowerCase();
  return client.getQueryData(reposOptions().queryKey)?.some((item) => item.bound && item.name.toLowerCase() === name);
}

function destination(client: QueryClient, target: Target): Route | null {
  switch (target.kind) {
    case "user":
      return { name: "adminUser", id: target.id };
    case "review":
      return { name: "review", id: target.id };
    case "module":
      return { name: "module", id: target.id };
    case "collection":
      return { name: "collection", id: target.id };
    case "repo":
      return (target.bound ?? bound(client, target.repo)) ? { name: "developer", repo: target.repo } : null;
  }
}

async function fill(client: QueryClient, route: Route) {
  if (route.name === "adminUser") {
    const user = await client.ensureQueryData(userOptions(route.id)).catch(() => null);
    if (user?.known && user.admin) await client.prefetchInfiniteQuery(logOptions(route.id));
  }
  if (route.name === "review") {
    const review = await client.ensureQueryData(reviewOptions(route.id)).catch(() => null);
    if (review) await client.prefetchQuery(diffOptions(route.id, review.status === "accepted" || review.status === "rejected"));
  }
  if (route.name === "developer") await client.prefetchQuery(profileOptions(route.repo));
  if (route.name === "person") await client.prefetchQuery(personOptions(route.key));
}

async function warm(client: QueryClient, route: Route) {
  if (route.name === "module" || route.name === "collection") return prepare(client, route);
  await Promise.all([nav.prepare(route), fill(client, route)]);
  await new Promise(requestAnimationFrame);
}

async function go(client: QueryClient, target: Target) {
  const current = beginOpening();
  if (target.kind === "repo" && target.bound === undefined && bound(client, target.repo) === undefined) {
    await client.ensureQueryData(reposOptions()).catch(() => null);
  }
  if (!current()) return;
  const route = destination(client, target);
  if (!route) return tg.openLink(`${import.meta.env.VITE_GITHUB_URL}/${target.kind === "repo" ? target.repo : ""}`);
  if (route.name === "module" || route.name === "collection") return void open(client, route);
  await Promise.race([warm(client, route), new Promise((resolve) => setTimeout(resolve, 1500))]);
  if (current() && nav.prepared(route)) nav.push(route);
}

async function resolveProfile(client: QueryClient, query: string | null, repo: string | null, key: string | null): Promise<Route | null> {
  if (query) {
    const user = await client.ensureQueryData(userOptions(query)).catch(() => null);
    if (user?.known) {
      if (String(user.id) !== query) client.setQueryData(userOptions(user.id).queryKey, user);
      return { name: "adminUser", id: user.id };
    }
  }
  if (repo) return { name: "developer", repo };
  return key ? { name: "person", key } : null;
}

export function useBound(repo: string | null) {
  const name = repo?.toLowerCase();
  return useQuery({ ...reposOptions(), enabled: Boolean(name), select: (list) => list.some((item) => item.bound && item.name.toLowerCase() === name) }).data;
}

export function useTarget(target: Target | null, before?: () => void) {
  const client = useQueryClient();
  const ref = usePrerender(target ? JSON.stringify(target) : "", async () => {
    if (!target) return null;
    if (target.kind === "repo" && target.bound === undefined && bound(client, target.repo) === undefined) {
      await client.ensureQueryData(reposOptions()).catch(() => null);
    }
    const route = destination(client, target);
    if (route?.name === "module") await warmModule(client, route.id);
    else if (route?.name === "collection") await warmCollection(client, route.id);
    else if (route) await fill(client, route);
    return route;
  });
  if (!target) return { onClick: undefined };
  return {
    ref,
    ...intent(
      () => {
        const route = destination(client, target);
        if (route) void warm(client, route);
      },
      90,
      () => {
        const route = destination(client, target);
        if (route) nav.discard(route);
      },
    ),
    onClick: () => {
      haptic("light");
      before?.();
      void go(client, target);
    },
  };
}

export function useProfile(repo: string | null | undefined, username: string | null | undefined, key?: string | null) {
  const client = useQueryClient();
  const admin = useMe((me) => me.admin).data;
  const query = admin ? repo ?? key ?? username ?? null : null;
  const ref = usePrerender(query || repo || key ? JSON.stringify([query, repo, key]) : "", async () => {
    const route = await resolveProfile(client, query, repo ?? null, key ?? null);
    if (route) await fill(client, route);
    return route;
  });
  return {
    ref,
    ...intent(() => {
      if (query) void client.prefetchQuery(userOptions(query));
      else if (repo) void client.prefetchQuery(profileOptions(repo));
      else if (key) void client.prefetchQuery(personOptions(key));
    }),
    onClick: async () => {
      haptic("light");
      const current = beginOpening();
      const route = await resolveProfile(client, query, repo ?? null, key ?? null);
      if (!current()) return;
      if (route?.name === "adminUser") return go(client, { kind: "user", id: route.id });
      if (repo) return go(client, { kind: "repo", repo, bound: true });
      if (route?.name === "person") {
        await Promise.race([warm(client, route), new Promise((resolve) => setTimeout(resolve, 1500))]);
        if (current() && nav.prepared(route)) nav.push(route);
        return;
      }
      if (username) tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/${username}`);
    },
  };
}

type ChipProps = { target: Target | null; label: string; icon?: LucideIcon; person?: Pick<Who, "photo" | "name">; before?: () => void; trailing?: ReactNode; className?: string };

export function Chip({ target, label, icon: Icon, person, before, trailing, className }: ChipProps) {
  const link = useTarget(target, before);
  return (
    <Pressable
      {...link}
      disabled={!target}
      className={cn(
        "inline-flex h-7 max-w-full min-w-0 shrink-0 items-center gap-1.5 rounded-full bg-surface-2 align-middle text-meta font-medium text-fg transition-colors duration-150 active:bg-surface-3 disabled:opacity-100",
        person ? "pr-2.5 pl-0.5" : "px-2.5",
        className,
      )}
    >
      {person && <Avatar src={person.photo} name={person.name} size={24} />}
      {Icon && <Icon size={14} strokeWidth={2} aria-hidden className="shrink-0 text-fg-2" />}
      <span className="min-w-0 truncate">{label}</span>
      {trailing}
    </Pressable>
  );
}

export function UserChip({ person, before, className }: { person: Pick<Who, "id" | "name" | "username"> & { photo?: string | null }; before?: () => void; className?: string }) {
  return <Chip target={{ kind: "user", id: person.id }} label={who(person)} person={{ photo: person.photo ?? null, name: who(person) }} before={before} className={className} />;
}

type RowProps = { person: Who; banned?: boolean; admin?: boolean; inset?: boolean; trailing?: ReactNode; before?: () => void; className?: string; children?: ReactNode };

export function PersonLink({ person, banned, admin, inset, trailing, before, className, children }: RowProps) {
  const link = useTarget({ kind: "user", id: person.id }, before);
  return (
    <Pressable flat {...link} className={cn("block w-full text-left transition-colors duration-150 active:bg-surface-2", inset && "-m-1.5 w-[calc(100%+--spacing(3))] rounded-lg p-1.5", className)}>
      <Person person={person} banned={banned} admin={admin} trailing={trailing} />
      {children}
    </Pressable>
  );
}
