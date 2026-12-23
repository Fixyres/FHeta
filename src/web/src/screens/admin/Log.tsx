import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, ClipboardCheck, Copy, FolderGit2, Layers, type LucideIcon, Package, ScrollText, ShieldCheck } from "lucide-react";
import { memo, startTransition, useEffect, useMemo, useRef, useState } from "react";
import { DecisionNote } from "@/blocks/DecisionNote";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { copy } from "@/lib/clipboard";
import { cn } from "@/lib/cn";
import { calmIn, idle } from "@/lib/idle";
import { haptic } from "@/lib/telegram";
import type { LogEntry, Who } from "@/lib/types";
import { type Target, useTarget } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { logOptions, summaryOptions, useLive } from "@/screens/admin/queries";
import { NextPage } from "@/screens/feed/Feed";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Avatar } from "@/ui/Img";
import { Panes } from "@/ui/Panes";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";

type OpenBind = (id: number | undefined, decided: boolean) => void;
type EntryProps = { entry: LogEntry; self?: number; onBind?: OpenBind };

function Destination({ target, label, icon: Icon, user }: { target: Target; label: string; icon?: LucideIcon; user?: Who }) {
  const link = useTarget(target);
  return (
    <Pressable flat {...link} className="flex min-h-11 w-full items-center gap-2.5 px-3 py-2.5 text-left transition-colors duration-150 active:bg-surface-3">
      {user && <Avatar src={user.photo} name={label} size={24} />}
      {Icon && <span className="grid size-6 shrink-0 place-items-center text-fg-2"><Icon size={18} strokeWidth={1.75} aria-hidden /></span>}
      <span className="min-w-0 flex-1 text-subhead font-medium wrap-anywhere">{label}</span>
      <ChevronRight size={16} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
    </Pressable>
  );
}

const Entry = memo(function Entry({ entry, self, onBind }: EntryProps) {
  const { s, ago } = useI18n();
  const { action, details, target } = entry;
  const person = details.user ?? details.owner;
  const actor = entry.actor ?? (action === "bind_new" ? person : null);
  const author = actor && actor.id !== self ? { kind: "user" as const, id: actor.id } : null;
  const profile = useTarget(author);
  const title = s.admin.event(action, Boolean(details.purge), Boolean(details.coauthor));
  const repo = details.repo ?? (action.includes("repo") ? target : null);
  const subject = person && person.id !== actor?.id && person.id !== self ? person : null;
  const review = details.review;
  const module = details.module && /^[a-z2-7]{12}$/.test(details.module) &&
    ["review_accepted", "remove_rejected", "comment_deleted"].includes(action) ? details.module : null;
  const collection = action === "comment_deleted" && details.collection && /^[a-z2-7]{10}$/.test(details.collection) ? details.collection : null;
  const fingerprint = details.fingerprint ?? (action.startsWith("key_") ? target : null);
  const bind = action.startsWith("bind_") && onBind;
  const showTarget = ["module_deleted", "own_module_deleted", "collection_deleted", "review_dropped"].includes(action) || (!person && action.startsWith("user_"));
  const negative = ["bind_rejected", "review_rejected", "review_voted_reject", "user_banned"].includes(action);
  const positive = action === "review_signed" || action === "review_accepted" || action === "bind_approved" || action === "user_unbanned";
  const caption = (
    <span className={cn("text-meta wrap-anywhere", negative ? "text-bad" : positive ? "text-good" : "text-fg-2")}>
      {title}{action === "revisions_signed" && target && ` · ${target}`}
    </span>
  );
  return (
    <article className="rounded-2xl bg-surface p-3 surface-ring [contain-intrinsic-size:auto_164px] nth-[n+9]:[content-visibility:auto]">
      <div className="flex items-start gap-2">
        <Pressable
          flat
          {...profile}
          disabled={!author}
          className="-m-1.5 flex min-w-0 flex-1 items-center gap-3 rounded-lg p-1.5 text-left transition-colors duration-150 enabled:active:bg-surface-2 disabled:opacity-100"
        >
          {actor ? <Avatar src={actor.photo} name={who(actor)} size={40} /> : (
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-surface-2 text-fg-2">
              <ShieldCheck size={20} strokeWidth={1.75} aria-hidden />
            </span>
          )}
          <span className="min-w-0">
            <span className="flex items-center gap-1">
              <span className="truncate text-body font-medium">{who(actor)}</span>
              {author && <ChevronRight size={14} strokeWidth={2} aria-hidden className="shrink-0 text-fg-3" />}
            </span>
            {caption}
          </span>
        </Pressable>
        <time dateTime={entry.at} className="shrink-0 text-footnote text-fg-3 tabular-nums">{ago(entry.at)}</time>
      </div>
      {showTarget && target && <p className="mt-2 text-subhead font-medium wrap-anywhere">{target}</p>}
      {(subject || review || module || collection || repo || fingerprint || bind) && (
        <div className="mt-3 divide-y divide-hair overflow-hidden rounded-xl bg-surface-2 surface-ring">
          {subject && <Destination target={{ kind: "user", id: subject.id }} label={who(subject)} user={subject} />}
          {review && <Destination target={{ kind: "review", id: review }} icon={ClipboardCheck} label={target || s.admin.reviews} />}
          {module && <Destination target={{ kind: "module", id: module }} icon={Package} label={s.admin.modulePage} />}
          {collection && <Destination target={{ kind: "collection", id: collection }} icon={Layers} label={s.common.collections} />}
          {repo && <Destination target={{ kind: "repo", repo }} icon={FolderGit2} label={repo} />}
          {bind && (
            <Pressable
              flat
              className="flex min-h-11 w-full items-center gap-2.5 px-3 py-2.5 text-left transition-colors duration-150 active:bg-surface-3"
              onClick={() => {
                haptic("light");
                bind(details.bind, action !== "bind_new");
              }}
            >
              <ClipboardCheck size={18} strokeWidth={1.75} aria-hidden className="mx-[3px] text-fg-2" />
              <span className="flex-1 text-subhead font-medium">{details.bind ? `${s.admin.bindRequest} #${details.bind}` : s.admin.binds}</span>
              <ChevronRight size={16} strokeWidth={1.75} aria-hidden className="text-fg-3" />
            </Pressable>
          )}
          {fingerprint && (
            <Pressable flat className="flex min-h-11 w-full items-center gap-2 px-3 text-left active:bg-surface-3" onClick={() => void copy(fingerprint).then(() => haptic("success"))}>
              <span className="flex-1 font-mono text-meta wrap-anywhere">{fingerprint}</span>
              <Copy size={16} aria-label={s.common.copy} className="shrink-0 text-fg-2" />
            </Pressable>
          )}
        </div>
      )}
      {details.reason && <DecisionNote accepted={positive} text={details.reason} />}
      {details.body && <p className="mt-2 border-l-2 border-hair pl-3 text-subhead text-fg-2 wrap-anywhere whitespace-pre-wrap">{details.body}</p>}
    </article>
  );
});

const Entries = memo(function Entries({ entries, self, onBind }: { entries: LogEntry[]; self?: number; onBind?: OpenBind }) {
  return (
    <div className="grid grid-cols-1 gap-2">
      {entries.map((entry) => <Entry key={entry.id} entry={entry} self={self} onBind={onBind} />)}
    </div>
  );
});

export const LogList = memo(function LogList({ actor, active, self, onBind, empty }: { actor: number | null; active: boolean; self?: number; onBind?: OpenBind; empty: string }) {
  const { s } = useI18n();
  const live = useLive(10_000, active);
  const log = useInfiniteQuery({ ...logOptions(actor), ...live, refetchInterval: (query) => ((query.state.data?.pages.length ?? 0) > 2 ? false : live.refetchInterval) });
  const pages = log.data?.pages;
  const entries = useMemo(() => pages?.flat() ?? [], [pages]);
  return (
    <>
      {log.isPending && <Pending />}
      {log.isError && !log.isFetchNextPageError && <Failure error={log.error} onRetry={() => log.refetch()} />}
      {log.data && !entries.length && <EmptyState className="min-h-40 rounded-2xl bg-surface surface-ring" icon={ScrollText} title={empty} />}
      {entries.length > 0 && <Entries entries={entries} self={self} onBind={onBind} />}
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

export const Log = memo(function Log({ active, onBind }: { active: boolean; onBind: OpenBind }) {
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
    <LogList actor={key === "all" ? null : Number(key)} active={active && view.pane === key} onBind={onBind} empty={s.admin.noLog} />,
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
      <Panes className="mt-3" order={order} view={{ ...view, visited }} content={content} />
    </>
  );
});
