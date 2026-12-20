import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { intent } from "@/lib/intent";
import { developerIntent, open, prepare, profileOptions, useMe } from "@/lib/queries";
import { haptic, tg } from "@/lib/telegram";
import type { Who } from "@/lib/types";
import type { Route } from "@/nav/routes";
import { nav } from "@/nav/store";
import { Person, who } from "@/screens/admin/Person";
import { reposOptions, reviewOptions, userOptions } from "@/screens/admin/queries";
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

function warm(client: QueryClient, route: Route) {
  if (route.name === "module" || route.name === "collection") return void prepare(client, route);
  if (route.name === "adminUser") void client.prefetchQuery(userOptions(route.id));
  if (route.name === "review") void client.prefetchQuery(reviewOptions(route.id));
  if (route.name === "developer") void client.prefetchQuery(profileOptions(route.repo));
  void nav.prepare(route);
}

async function go(client: QueryClient, target: Target) {
  if (target.kind === "repo" && target.bound === undefined && bound(client, target.repo) === undefined) {
    await client.ensureQueryData(reposOptions()).catch(() => null);
  }
  const route = destination(client, target);
  if (!route) return tg.openLink(`${import.meta.env.VITE_GITHUB_URL}/${target.kind === "repo" ? target.repo : ""}`);
  if (route.name === "module" || route.name === "collection") return void open(client, route);
  nav.push(route);
}

export function useBound(repo: string | null) {
  const name = repo?.toLowerCase();
  return useQuery({ ...reposOptions(), enabled: Boolean(name), select: (list) => list.some((item) => item.bound && item.name.toLowerCase() === name) }).data;
}

export function useTarget(target: Target | null, before?: () => void): Partial<ReturnType<typeof intent>> & { onClick?: () => void } {
  const client = useQueryClient();
  if (!target) return {};
  return {
    ...intent(
      () => {
        const route = destination(client, target);
        if (route) warm(client, route);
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

export function useProfile(repo: string | null | undefined, username: string | null | undefined) {
  const client = useQueryClient();
  const admin = useMe((me) => me.admin).data;
  const query = repo ?? username;
  const fallback = () => {
    if (repo) nav.push({ name: "developer", repo });
    else if (username) tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/${username}`);
  };
  if (!admin || !query) {
    return {
      ...developerIntent(client, repo),
      onClick: () => {
        haptic("light");
        fallback();
      },
    };
  }
  return {
    ...intent(() => void client.prefetchQuery(userOptions(query)), 90),
    onClick: () => {
      haptic("light");
      void client.fetchQuery(userOptions(query)).then((user) => {
        if (!user.known) return fallback();
        client.setQueryData(userOptions(user.id).queryKey, user);
        nav.push({ name: "adminUser", id: user.id });
      }, fallback);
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
