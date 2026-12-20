import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowUpRight, BadgeCheck, Check, ChevronRight, FileCode, FileX, FolderGit2, GitCompare, type LucideIcon, Package, PenLine, SearchX, Trash2, X } from "lucide-react";
import { memo, useLayoutEffect, useRef, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { ConnectSheet } from "@/blocks/ConnectSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { ApiError, admin } from "@/lib/api";
import { cn } from "@/lib/cn";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic, tg } from "@/lib/telegram";
import type { AdminReview } from "@/lib/types";
import { useScroller } from "@/nav/layer";
import { Screen } from "@/nav/Screen";
import { PersonLink, type Target, UserChip, useBound, useTarget } from "@/screens/admin/Link";
import { refresh, reviewOptions, useLive } from "@/screens/admin/queries";
import { reviewName, tone, useKind } from "@/screens/admin/Reviews";
import { Tally } from "@/screens/admin/Tally";
import { tints } from "@/screens/module/Code";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Group, GroupRow } from "@/ui/Group";
import { TextArea } from "@/ui/Field";
import { Pending } from "@/ui/Pending";
import { Section } from "@/ui/Section";

const Lines = memo(function Lines({ lines, offset }: { lines: string[]; offset: number }) {
  return lines.slice(offset, offset + 48).map((line, index) => {
    const head = line.startsWith("+++") || line.startsWith("---") || line.startsWith("diff ") || line.startsWith("index ");
    const kind = head ? "head" : line.startsWith("@@") ? "hunk" : line.startsWith("+") ? "added" : line.startsWith("-") ? "removed" : "context";
    return (
      <div
        key={index}
        className={cn(
          "h-5 px-3 whitespace-pre",
          kind === "head" && "text-fg-3",
          kind === "hunk" && "bg-surface-2 text-fg-3",
          (kind === "added" || kind === "removed" || kind === "context") && [tints[kind], "bg-(--tint) text-fg"],
        )}
      >
        {line || " "}
      </div>
    );
  });
});

function Table({ lines }: { lines: string[] }) {
  const scroller = useScroller();
  const frame = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const [margin, setMargin] = useState(0);
  useLayoutEffect(() => {
    const element = scroller.current;
    const node = frame.current;
    const body = content.current;
    if (!element || !node || !body) return;
    const measure = () => setMargin(node.getBoundingClientRect().top - element.getBoundingClientRect().top + element.scrollTop);
    measure();
    const observer = new ResizeObserver(measure);
    if (element.firstElementChild) observer.observe(element.firstElementChild, { box: "border-box" });
    const widen = new ResizeObserver(([entry]) => {
      const width = entry?.contentRect.width ?? 0;
      if (width > node.clientWidth) body.style.minWidth = `max(100%, ${width}px)`;
    });
    widen.observe(body);
    return () => {
      observer.disconnect();
      widen.disconnect();
    };
  }, [scroller]);
  const rows = useVirtualizer({
    count: Math.ceil(lines.length / 48),
    getScrollElement: () => scroller.current,
    initialRect: { width: window.innerWidth, height: window.innerHeight },
    estimateSize: (index) => Math.min(48, lines.length - index * 48) * 20,
    scrollMargin: margin,
    overscan: 1,
  });
  const visible = rows.getVirtualItems();
  return (
    <div ref={frame} className="relative rounded-lg [overflow-anchor:none] after:pointer-events-none after:absolute after:inset-0 after:z-10 after:rounded-[inherit] after:shadow-[inset_0_1px_0_var(--shine),inset_0_0_0_1px_var(--hair)] after:content-['']">
      <div className="code selectable no-scrollbar overflow-x-auto overscroll-x-contain rounded-lg bg-surface">
        <div
          ref={content}
          className="w-max min-w-full font-mono text-footnote leading-5 [text-rendering:optimizeSpeed]"
          style={{ height: rows.getTotalSize(), paddingTop: (visible[0]?.start ?? margin) - margin }}
        >
          {visible.map(({ index }) => (
            <Lines key={index} lines={lines} offset={index * 48} />
          ))}
        </div>
      </div>
    </div>
  );
}

function Changes({ id, settled }: { id: number; settled: boolean }) {
  const { s } = useI18n();
  const diff = useQuery({ queryKey: ["admin", "diff", id, settled], queryFn: () => admin.diff(id), staleTime: settled ? 10 * 60_000 : 30_000 });
  if (diff.isPending) return <Pending className="min-h-40" />;
  if (diff.isError) {
    if (diff.error instanceof ApiError && diff.error.status === 404) return <EmptyState icon={FileCode} title={s.admin.noChanges} className="min-h-40" />;
    return <Failure error={diff.error} onRetry={() => diff.refetch()} />;
  }
  const { available, lines, added, removed, truncated } = diff.data;
  if (available === false) return <EmptyState icon={FileX} title={s.admin.noDiff} hint={s.admin.noDiffHint} className="min-h-40 rounded-2xl bg-surface surface-ring" />;
  if (!lines.length) return <EmptyState icon={GitCompare} title={s.admin.noChanges} className="min-h-40" />;
  return (
    <>
      <div className="mb-2 flex items-center gap-3 px-1 text-meta tabular-nums">
        <span className="text-good">+{added}</span>
        <span className="text-bad">−{removed}</span>
        {truncated && <span className="ml-auto min-w-0 truncate text-fg-3">{s.admin.truncated}</span>}
      </div>
      <Table lines={lines} />
    </>
  );
}

function Sign({ review }: { review: AdminReview }) {
  const { s } = useI18n();
  const bot = useMe((me) => me.userbot?.bot ?? null).data;
  const [connecting, setConnecting] = useState(false);
  const [missing, setMissing] = useState(false);
  const request = useMutation({
    mutationFn: () => admin.signRequest(review.id),
    onSuccess: () => {
      haptic("success");
      if (bot) tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/${bot}`);
    },
  });
  const error = problem(request.error, { no_key: s.admin.keyMissing, not_signable: s.admin.notSignable, own_module: s.admin.ownReview });
  const start = () => {
    if (!bot) {
      haptic("warning");
      setMissing(true);
      setConnecting(true);
      return;
    }
    setMissing(false);
    request.mutate();
  };
  return (
    <div className="rounded-2xl bg-surface p-4 surface-ring">
      <Button variant="primary" block icon={PenLine} busy={request.isPending} onClick={start}>
        {s.admin.sign}
      </Button>
      {(error || missing) && (
        <p role="alert" className="mt-3 text-center text-meta text-bad text-balance">
          {missing ? s.admin.noUserbot : error}
        </p>
      )}
      <p className="mt-3 text-center text-footnote text-fg-3 text-balance">{s.admin.signHint}</p>
      <ConnectSheet open={connecting} onClose={() => setConnecting(false)} />
    </div>
  );
}

function Removal({ review }: { review: AdminReview }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [reason, setReason] = useState("");
  const [confirming, setConfirming] = useState(false);
  const decide = useMutation({
    mutationFn: (accept: boolean) => admin.decide(review.id, { accept, reason: reason.trim() || undefined }),
    onSuccess: (next) => {
      haptic("success");
      setConfirming(false);
      client.setQueryData(["admin", "review", review.id], next);
      void refresh(client);
      void client.invalidateQueries({ queryKey: ["module", review.module_id] });
      void client.invalidateQueries({ queryKey: ["feed"] });
    },
  });
  const error = problem(decide.error, { own_module: s.admin.ownReview });
  return (
    <div className="rounded-2xl bg-surface p-4 surface-ring">
      <p className="text-subhead text-fg-2">{s.admin.removeHint}</p>
      <TextArea className="mt-3" value={reason} onChange={setReason} placeholder={s.admin.reasonOptional} aria-label={s.admin.reasonOptional} maxLength={500} rows={2} />
      {error && !confirming && (
        <p role="alert" className="mt-3 text-center text-meta text-bad">
          {error}
        </p>
      )}
      <div className="mt-3 grid grid-cols-2 gap-2">
        <Button variant="danger" icon={Trash2} disabled={decide.isPending} onClick={() => setConfirming(true)}>
          {s.admin.deleteModule}
        </Button>
        <Button icon={X} busy={decide.isPending && decide.variables === false} disabled={decide.isPending} onClick={() => decide.mutate(false)}>
          {s.admin.keep}
        </Button>
      </div>
      <ConfirmSheet
        open={confirming}
        onClose={() => setConfirming(false)}
        title={s.admin.confirmModule(reviewName(review))}
        text={s.admin.forever}
        action={s.admin.deleteModule}
        busy={decide.isPending}
        error={error}
        onConfirm={() => decide.mutate(true)}
      />
    </div>
  );
}

type PlaceProps = { icon: LucideIcon; label: string; mono?: boolean; target?: Target; url?: string };

function Place({ icon: Icon, label, mono, target, url }: PlaceProps) {
  const link = useTarget(target ?? null);
  const bound = useBound(target?.kind === "repo" ? target.repo : null);
  const external = Boolean(url) || (target?.kind === "repo" && !bound);
  return (
    <GroupRow
      {...link}
      onClick={
        url
          ? () => {
              haptic("light");
              tg.openLink(url);
            }
          : link.onClick
      }
      className="min-h-12 px-4 py-3"
    >
      <Icon size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-2" />
      <span className={cn("min-w-0 flex-1 text-subhead wrap-anywhere", mono && "font-mono text-meta")}>{label}</span>
      {external ? (
        <ArrowUpRight size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
      ) : (
        <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
      )}
    </GroupRow>
  );
}

export function ReviewScreen({ id }: { id: number }) {
  const { s, ago } = useI18n();
  const kind = useKind();
  const allowed = useMe((me) => me.admin).data;
  const live = useLive(5000);
  const review = useQuery({
    ...reviewOptions(id),
    ...live,
    enabled: Boolean(allowed),
    refetchInterval: (query) => (query.state.data?.status === "pending" || query.state.data?.status === "deciding" ? live.refetchInterval : 30_000),
  });
  const data = review.data;

  if (!data) {
    if (!review.isError) return <Screen />;
    const gone = review.error instanceof ApiError && review.error.status === 404;
    return <Screen>{gone ? <EmptyState fill icon={SearchX} title={s.common.nothing} /> : <Failure fill error={review.error} onRetry={() => review.refetch()} />}</Screen>;
  }

  const open = data.status === "pending";
  const exists = data.current !== null || (data.status === "accepted" && data.kind !== "remove");

  return (
    <Screen>
      <div className="rounded-2xl bg-surface p-4 surface-ring">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge>{kind(data.kind)}</Badge>
          <Badge tone={tone(data.status)}>{s.admin.status(data.status)}</Badge>
          {data.official && <Badge icon={BadgeCheck}>{s.common.official}</Badge>}
          <span className="ml-auto shrink-0 text-meta text-fg-3 tabular-nums">{ago(data.created_at)}</span>
        </div>
        <h1 className="mt-3 text-title font-semibold tracking-tight wrap-anywhere">{reviewName(data)}</h1>
        {data.author && <p className="text-subhead text-fg-2 wrap-anywhere">{data.author}</p>}
        {data.current && (
          <p className="mt-2 text-footnote text-fg-3">
            {s.admin.live} <span className="font-mono">{data.current.slice(0, 10)}</span> → <span className="font-mono">{data.sha256.slice(0, 10)}</span>
          </p>
        )}
      </div>

      <Group className="mt-3">
        {exists && <Place icon={Package} target={{ kind: "module", id: data.module_id }} label={s.admin.modulePage} />}
        <Place icon={FolderGit2} target={{ kind: "repo", repo: data.repo }} label={data.repo} mono />
        <Place icon={FileCode} label={data.path} mono url={data.url} />
      </Group>

      {data.signed && (
        <div className="mt-3 rounded-2xl bg-surface p-4 surface-ring">
          <Tally review={data} labels={{ accepts: s.admin.signatures, rejects: s.admin.rejections }} />
        </div>
      )}

      {(data.decided_by || data.reason) && (
        <div className="mt-3 rounded-2xl bg-surface p-4 text-subhead surface-ring">
          {data.decided_by && (
            <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-fg-2">
              <span className="shrink-0">{s.admin.decidedBy}</span>
              <UserChip person={data.decided_by} className="shrink" />
              {data.decided_at && <span className="shrink-0 text-meta text-fg-3 tabular-nums">{ago(data.decided_at)}</span>}
            </div>
          )}
          {data.reason && (
            <div className={cn("rounded-sm bg-surface-2 px-3 py-2 text-fg-2 wrap-anywhere whitespace-pre-line", data.decided_by && "mt-3")}>
              <span className="font-medium text-fg">{s.admin.reason}</span> {data.reason}
            </div>
          )}
        </div>
      )}

      {open && data.mine && (
        <div className="mt-3 flex items-center justify-center gap-2 rounded-2xl bg-surface p-4 text-subhead surface-ring">
          {data.mine === "accept" ? <Check size={18} strokeWidth={2} aria-hidden className="text-good" /> : <X size={18} strokeWidth={2} aria-hidden className="text-bad" />}
          {data.mine === "accept" ? s.admin.youSigned : s.admin.youRejected}
        </div>
      )}
      {open && data.own && !data.mine && (
        <div className="mt-3 rounded-2xl bg-surface p-4 text-center text-subhead text-fg-2 text-balance surface-ring">{s.admin.ownReview}</div>
      )}
      {open && data.signed && !data.mine && !data.own && (
        <div className="mt-3">
          <Sign review={data} />
        </div>
      )}
      {open && data.kind === "remove" && !data.own && (
        <div className="mt-3">
          <Removal review={data} />
        </div>
      )}

      {data.signed && (
        <Section title={s.admin.votes} className="mt-6">
          {data.votes.length ? (
            <Group>
              {data.votes.map((vote) => (
                <PersonLink
                  key={vote.admin.id}
                  person={vote.admin}
                  className="p-3"
                  trailing={
                    <span className="flex shrink-0 flex-col items-end gap-1">
                      <Badge tone={vote.verdict === "accept" ? "good" : "bad"}>{vote.verdict === "accept" ? s.admin.signed : s.admin.rejected}</Badge>
                      <span className="text-footnote text-fg-3 tabular-nums">{ago(vote.at)}</span>
                    </span>
                  }
                >
                  {vote.reason && (
                    <span className="mt-2 ml-13 block rounded-sm bg-surface-2 px-3 py-2 text-subhead text-fg-2 wrap-anywhere whitespace-pre-line">
                      <span className="font-medium text-fg">{s.admin.reason}</span> {vote.reason}
                    </span>
                  )}
                </PersonLink>
              ))}
            </Group>
          ) : (
            <EmptyState className="min-h-32 rounded-2xl bg-surface surface-ring" title={s.admin.noVotes} />
          )}
        </Section>
      )}

      <Section title={s.admin.changes} className="mt-6">
        <Changes id={id} settled={data.status === "accepted" || data.status === "rejected"} />
      </Section>
    </Screen>
  );
}
