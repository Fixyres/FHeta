import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowUpRight, BadgeCheck, Check, ChevronRight, Copy, Download, FileCode, FileX, FolderGit2, GitCompare, type LucideIcon, Package, PenLine, SearchX, Trash2, X } from "lucide-react";
import { memo, useMemo, useRef, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { ConnectSheet } from "@/blocks/ConnectSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { ApiError, admin } from "@/lib/api";
import { copy } from "@/lib/clipboard";
import { cn } from "@/lib/cn";
import { problem } from "@/lib/problem";
import { highlightDiff } from "@/lib/python";
import { useMe } from "@/lib/queries";
import { haptic, tg } from "@/lib/telegram";
import type { AdminReview } from "@/lib/types";
import { Screen } from "@/nav/Screen";
import { type Target, UserChip, useBound, useTarget } from "@/screens/admin/Link";
import { diffOptions, refresh, reviewOptions, useLive } from "@/screens/admin/queries";
import { reviewName, tone, useKind } from "@/screens/admin/Reviews";
import { Tally } from "@/screens/admin/Tally";
import { save, tints } from "@/screens/module/Code";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Group, GroupRow } from "@/ui/Group";
import { TextArea } from "@/ui/Field";
import { Pending } from "@/ui/Pending";
import { Byline } from "@/screens/module/Hero";

function numbered(lines: string[]) {
  let old = 0;
  let next = 0;
  return lines.map((line, index) => {
    const hunk = /^@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(line);
    if (hunk) {
      old = Number(hunk[1]);
      next = Number(hunk[2]);
    }
    if (index < 2 || hunk) return null;
    const kind = line.startsWith("+") ? "added" : line.startsWith("-") ? "removed" : "context";
    const number = kind === "removed" ? old : next;
    if (kind !== "added") old++;
    if (kind !== "removed") next++;
    return { kind, number } as const;
  });
}

const Table = memo(function Table({ lines }: { lines: string[] }) {
  const rowHeight = 20;
  const frame = useRef<HTMLDivElement>(null);
  const numbers = useMemo(() => numbered(lines), [lines]);
  const width = useMemo(() => `${String(numbers.reduce((max, row) => Math.max(max, row?.number ?? 0), 0)).length}ch`, [numbers]);
  const paint = useMemo(() => lines.length <= 3000 ? highlightDiff(lines) : null, [lines]);
  const rows = useVirtualizer({
    count: lines.length,
    getScrollElement: () => frame.current,
    initialRect: { width: window.innerWidth, height: 400 },
    estimateSize: () => rowHeight,
    overscan: 10,
  });
  const visible = rows.getVirtualItems();
  const html = paint?.((visible.at(-1)?.index ?? 0) + 1);
  return (
    <div ref={frame} className="code selectable max-h-[min(52svh,32rem)] overflow-auto rounded-lg bg-surface font-mono text-footnote leading-5 surface-ring [overflow-anchor:none]">
      <div className="w-max min-w-full" style={{ height: rows.getTotalSize(), paddingTop: visible[0]?.start ?? 0 }}>
        {visible.map(({ index }) => {
          const row = numbers[index];
          if (!row) return <div key={index} className="h-5 bg-surface-2 px-2 whitespace-pre text-fg-3">{lines[index]}</div>;
          return (
            <div key={index} className={cn(tints[row.kind], "flex h-5 bg-(--tint) pr-2 whitespace-pre text-fg")}>
              <span style={{ width }} className="ml-1 shrink-0 text-right text-fg-3 tabular-nums select-none">{row.number}</span>
              <span className={cn("w-4 text-center select-none", row.kind === "added" ? "text-good" : "text-bad")}>{lines[index]?.[0]}</span>
              {html ? <span dangerouslySetInnerHTML={{ __html: html[index] || " " }} /> : <span>{lines[index]?.slice(1)}</span>}
            </div>
          );
        })}
      </div>
    </div>
  );
});

function Changes({ id, name, settled }: { id: number; name: string; settled: boolean }) {
  const { s } = useI18n();
  const diff = useQuery(diffOptions(id, settled));
  const download = useMutation({
    mutationFn: async () => {
      const { ticket } = await admin.download(id);
      const url = new URL(`${import.meta.env.VITE_API_BASE}/admin/download.diff`, location.origin);
      url.searchParams.set("ticket", ticket);
      const file = name.replace(/[^a-zA-Z0-9._-]/g, "_").slice(0, 80) || `review-${id}`;
      save(`${file}.diff`, url);
    },
  });
  if (diff.isPending) return <Pending className="min-h-40" />;
  if (diff.isError) {
    if (diff.error instanceof ApiError && diff.error.status === 404) return <EmptyState icon={FileCode} title={s.admin.noChanges} className="min-h-40" />;
    return <Failure error={diff.error} onRetry={() => diff.refetch()} />;
  }
  const { available, lines, added, removed, truncated } = diff.data;
  if (available === false) return <EmptyState icon={FileX} title={s.admin.noDiff} hint={s.admin.noDiffHint} className="min-h-40 rounded-2xl bg-surface surface-ring" />;
  if (!lines.length) return <EmptyState icon={GitCompare} title={s.admin.noChanges} className="min-h-40" />;
  const text = () => `${lines.join("\n")}\n`;
  return (
    <>
      <div className="mb-2 flex items-center gap-3 px-1 text-meta tabular-nums">
        <span className="text-good">+{added}</span>
        <span className="text-bad">−{removed}</span>
        <span className="min-w-0 flex-1 truncate text-fg-3">{truncated && s.admin.truncated}</span>
        <div className="-my-1.5 -mr-2 flex shrink-0">
          <Button variant="ghost" size="sm" icon={Copy} aria-label={s.module.copyDiff} onClick={() => void copy(text()).then(() => haptic("success"))} />
          <Button variant="ghost" size="sm" icon={Download} aria-label={s.module.download} busy={download.isPending} onClick={() => download.mutate()} />
        </div>
      </div>
      {download.isError && <p role="alert" className="mb-2 text-meta text-bad">{problem(download.error)}</p>}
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
    refetchInterval: (query) => {
      if (!live.refetchInterval) return false;
      return query.state.data?.status === "pending" || query.state.data?.status === "deciding" ? live.refetchInterval : 30_000;
    },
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
        <Byline module={data} />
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
              <span className="font-semibold text-fg">{data.status === "accepted" ? s.admin.note : s.admin.reason}:</span> {data.reason}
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

      <div className="mt-5">
        <Changes id={id} name={reviewName(data)} settled={data.status === "accepted" || data.status === "rejected"} />
      </div>
    </Screen>
  );
}
