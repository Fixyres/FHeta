import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { useVirtualizer } from "@tanstack/react-virtual";
import { FolderGit2, Package, ScrollText, ShieldCheck } from "lucide-react";
import { memo, startTransition, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { calmIn, idle } from "@/lib/idle";
import { haptic } from "@/lib/telegram";
import type { LogEntry } from "@/lib/types";
import { useScroller } from "@/nav/layer";
import type { AdminPane } from "@/nav/routes";
import { Chip, type Target, useTarget } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { logOptions, summaryOptions, useLive } from "@/screens/admin/queries";
import { NextPage } from "@/screens/feed/Feed";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Group } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Panes } from "@/ui/Panes";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";

type Extra = { target: Target; label: string; kind: "user" | "module" | "repo" };

function plan(entry: LogEntry, self: number | undefined, panes: boolean) {
  const details = entry.details;
  const person = details.user ?? details.owner ?? null;
  const repoName = details.repo ?? (entry.action.includes("repo") ? entry.target : null);
  const review: Target | null = details.review ? { kind: "review", id: details.review } : null;
  const repo: Extra | null = repoName ? { target: { kind: "repo", repo: repoName }, label: repoName, kind: "repo" } : null;
  const module: Extra | null =
    details.module && /^[a-z2-7]{12}$/.test(details.module) ? { target: { kind: "module", id: details.module }, label: entry.target ?? details.module, kind: "module" } : null;
  const collection: Target | null = details.collection && /^[a-z2-7]{10}$/.test(details.collection) ? { kind: "collection", id: details.collection } : null;
  const whom: Extra | null = person && person.id !== self ? { target: { kind: "user", id: person.id }, label: who(person), kind: "user" } : null;
  const actor: Target | null = entry.actor && entry.actor.id !== self ? { kind: "user", id: entry.actor.id } : null;
  const result = (primary: Target | "binds" | null, extras: (Extra | null)[]) => ({ primary, extras: extras.filter((item): item is Extra => item !== null) });
  switch (entry.action) {
    case "review_accepted":
    case "remove_rejected":
      return result(review, [module, repo]);
    case "review_new":
    case "remove_new":
    case "review_signed":
    case "review_voted_reject":
    case "review_rejected":
    case "remove_accepted":
    case "module_queued":
      return result(review, [repo]);
    case "module_deleted":
    case "own_module_deleted":
    case "own_repo_unlinked":
    case "repo_added":
    case "repo_disabled":
    case "repo_unlinked":
      return result(repo?.target ?? null, [whom]);
    case "collection_deleted":
      return result(whom?.target ?? null, []);
    case "comment_deleted":
      return result(module?.target ?? collection ?? whom?.target ?? null, [module || collection ? whom : null]);
    case "user_banned":
    case "user_unbanned":
      return result(whom?.target ?? null, []);
    case "bind_new":
    case "bind_approved":
    case "bind_rejected":
      return panes ? result("binds", [whom, repo]) : result(whom?.target ?? null, [repo]);
    case "key_registered":
    case "key_revoked":
    case "revisions_signed":
      return result(actor, []);
    default:
      return result(review ?? whom?.target ?? null, [repo]);
  }
}

type EntryProps = { entry: LogEntry; self?: number; onPane?: (pane: AdminPane) => void };

const Entry = memo(function Entry({ entry, self, onPane }: EntryProps) {
  const { s, ago } = useI18n();
  const details = entry.details;
  const subject = details.user ?? details.owner;
  const target = entry.target ?? details.fingerprint ?? "";
  const sentence = s.admin.event(entry.action, who(entry.actor), target, subject ? who(subject) : target, Boolean(details.purge));
  const { primary, extras } = plan(entry, self, Boolean(onPane));
  const meta = [details.repo && details.repo !== target && !extras.some((extra) => extra.kind === "repo") && details.repo, ago(entry.at)].filter(Boolean).join(" · ");
  const main = useTarget(primary === "binds" ? null : primary);
  const author = useTarget(entry.actor && entry.actor.id !== self ? { kind: "user", id: entry.actor.id } : null);
  const icons = { user: undefined, module: Package, repo: FolderGit2 };
  return (
    <div className="relative flex items-start gap-3 p-3">
      {primary && (
        <Pressable
          flat
          aria-label={sentence}
          {...(primary === "binds"
            ? {
                onClick: () => {
                  haptic("light");
                  onPane?.("binds");
                },
              }
            : main)}
          className="absolute inset-0 transition-colors duration-150 active:bg-surface-2"
        />
      )}
      {entry.actor ? (
        <Pressable {...author} disabled={entry.actor.id === self} aria-label={who(entry.actor)} className="relative shrink-0 rounded-full disabled:opacity-100">
          <Avatar src={entry.actor.photo} name={who(entry.actor)} size={32} />
        </Pressable>
      ) : (
        <span aria-hidden className="relative grid size-8 shrink-0 place-items-center rounded-full bg-accent-soft text-fg">
          <ShieldCheck size={16} strokeWidth={2} />
        </span>
      )}
      <div className="pointer-events-none relative min-w-0 flex-1">
        <p className="text-subhead wrap-anywhere">{sentence}</p>
        <p className="mt-0.5 truncate text-footnote text-fg-3 tabular-nums">{meta}</p>
        {details.reason && (
          <p className="mt-2 rounded-sm bg-surface-2 px-3 py-2 text-meta text-fg-2 wrap-anywhere whitespace-pre-line">
            <span className="font-semibold text-fg">{["review_signed", "review_accepted", "bind_approved"].includes(entry.action) ? s.admin.note : s.admin.reason}:</span> <span className="font-mono text-meta">{details.reason}</span>
          </p>
        )}
        {details.body && <p className="mt-2 clamp-2 rounded-sm bg-surface-2 px-3 py-2 text-meta text-fg-2 wrap-anywhere">{details.body}</p>}
        {extras.length > 0 && (
          <div className="mt-2 flex max-w-full flex-wrap gap-1.5">
            {extras.map((extra) => (
              <Chip
                key={`${extra.kind}:${extra.label}`}
                target={extra.target}
                label={extra.label}
                icon={icons[extra.kind]}
                person={extra.kind === "user" ? { photo: null, name: extra.label } : undefined}
                className="pointer-events-auto"
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
});

const Entries = memo(function Entries({ entries, self, onPane }: { entries: LogEntry[]; self?: number; onPane?: (pane: AdminPane) => void }) {
  const scroller = useScroller();
  const list = useRef<HTMLDivElement>(null);
  const [root, setRoot] = useState<HTMLElement | null>(null);
  const [margin, setMargin] = useState(0);

  useLayoutEffect(() => {
    const element = scroller.current;
    const node = list.current;
    if (!element || !node) return;
    setRoot(element);
    const measure = () => setMargin(node.getBoundingClientRect().top - element.getBoundingClientRect().top + element.scrollTop);
    measure();
    const observer = new ResizeObserver(measure);
    if (element.firstElementChild) observer.observe(element.firstElementChild, { box: "border-box" });
    return () => observer.disconnect();
  }, [scroller]);

  const getItemKey = useCallback((index: number) => entries[index]!.id, [entries]);
  const estimateSize = useCallback(
    (index: number) => {
      const entry = entries[index]!;
      return 72 + (entry.details.reason ? 44 : 0) + (entry.details.body ? 44 : 0) + (plan(entry, self, Boolean(onPane)).extras.length ? 36 : 0);
    },
    [entries, self, onPane],
  );
  const rows = useVirtualizer({
    count: entries.length,
    getScrollElement: () => root,
    initialRect: { width: window.innerWidth, height: window.innerHeight },
    getItemKey,
    estimateSize,
    scrollMargin: margin,
    overscan: 3,
  });

  return (
    <Group ref={list} className="divide-y-0" style={{ height: rows.getTotalSize() }}>
      {rows.getVirtualItems().map(({ key, index, start }) => (
        <div
          key={key}
          ref={rows.measureElement}
          data-index={index}
          className={cn("absolute inset-x-0 top-0", index > 0 && "border-t border-hair")}
          style={{ transform: `translateY(${start - margin}px)` }}
        >
          <Entry entry={entries[index]!} self={self} onPane={onPane} />
        </div>
      ))}
    </Group>
  );
});

export const LogList = memo(function LogList({ actor, active, self, onPane, empty }: { actor: number | null; active: boolean; self?: number; onPane?: (pane: AdminPane) => void; empty: string }) {
  const { s } = useI18n();
  const live = useLive(10_000, active);
  const log = useInfiniteQuery({ ...logOptions(actor), ...live, refetchInterval: (query) => ((query.state.data?.pages.length ?? 0) > 2 ? false : live.refetchInterval) });
  const pages = log.data?.pages;
  const entries = useMemo(() => pages?.flat() ?? [], [pages]);
  return (
    <>
      {log.isPending && <Pending />}
      {log.isError && !log.isFetchNextPageError && <Failure error={log.error} onRetry={() => log.refetch()} />}
      {log.data && !entries.length && <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" icon={ScrollText} title={empty} />}
      {entries.length > 0 && <Entries entries={entries} self={self} onPane={onPane} />}
      {active && log.hasNextPage && !log.isFetching && !log.isFetchNextPageError && <NextPage key={log.data?.pages.length} load={log.fetchNextPage} />}
      {log.isFetchingNextPage && <Pending className="min-h-16" />}
      {log.isFetchNextPageError && (
        <div className="flex justify-center py-3">
          <Button size="sm" onClick={() => log.fetchNextPage()}>
            {s.common.retry}
          </Button>
        </div>
      )}
    </>
  );
});

export const Log = memo(function Log({ active, onPane }: { active: boolean; onPane: (pane: AdminPane) => void }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [selected, setSelected] = useState("all");
  const [view, setView] = useState({ pane: "all", previous: "all" });
  const request = useRef(0);
  const select = async (id: number | null) => {
    const pane = String(id ?? "all");
    const ticket = ++request.current;
    setSelected(pane);
    const options = logOptions(id);
    if (!client.getQueryData(options.queryKey)) await client.prefetchInfiniteQuery(options);
    if (ticket === request.current) startTransition(() => setView((old) => ({ pane, previous: old.pane })));
  };
  const team = useQuery({ ...summaryOptions(), ...useLive(15_000, active) }).data?.team ?? [];
  const chips = [{ id: null, label: s.admin.all, photo: null }, ...team.map((member) => ({ id: member.id, label: who(member), photo: member.photo }))];

  const order = chips.map((chip) => String(chip.id ?? "all"));
  const [warmed, setWarmed] = useState(0);
  const next = team[warmed]?.id;
  useEffect(() => {
    if (next === undefined) return;
    let cancelled = false;
    let cancel = () => {};
    const warm = () => {
      const delay = calmIn();
      if (delay) {
        const timer = setTimeout(warm, delay + 30);
        cancel = () => clearTimeout(timer);
        return;
      }
      cancel = idle(async () => {
        await client.prefetchInfiniteQuery(logOptions(next));
        if (!cancelled) startTransition(() => setWarmed((count) => count + 1));
      }, 1200);
    };
    warm();
    return () => {
      cancelled = true;
      cancel();
    };
  }, [client, next]);
  const visited = [...new Set([...order.slice(0, warmed + 1), view.previous, view.pane])];
  const content = Object.fromEntries(visited.map((key) => [
    key,
    <LogList actor={key === "all" ? null : Number(key)} active={active && view.pane === key} onPane={onPane} empty={s.admin.noLog} />,
  ]));
  return (
    <>
      <div className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4">
        {chips.map((chip) => {
          const picked = selected === String(chip.id ?? "all");
          return (
            <Pressable
              key={chip.id ?? "all"}
              aria-pressed={picked}
              onClick={() => {
                if (picked) return;
                haptic("select");
                void select(chip.id);
              }}
              className={cn(
                "flex h-8 shrink-0 items-center gap-1.5 rounded-full text-meta font-medium transition-colors duration-200",
                chip.id === null ? "px-3" : "pr-3 pl-1",
                picked ? "bg-accent text-ink" : "bg-surface text-fg-2 surface-ring",
              )}
            >
              {chip.id !== null && <Avatar src={chip.photo} name={chip.label} size={24} />}
              <span className="max-w-32 truncate">{chip.label}</span>
            </Pressable>
          );
        })}
      </div>
      <Panes animateResize className="mt-3" order={order} view={{ ...view, visited }} content={content} />
    </>
  );
});
