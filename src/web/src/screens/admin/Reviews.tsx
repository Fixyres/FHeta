import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, ChevronRight, ClipboardCheck } from "lucide-react";
import { memo } from "react";
import { Failure } from "@/blocks/Failure";
import { Faces, useByline } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { useTarget } from "@/screens/admin/Link";
import type { AdminReview } from "@/lib/types";
import { reviewsOptions, useLive } from "@/screens/admin/queries";
import { Tally } from "@/screens/admin/Tally";
import { Badge } from "@/ui/Badge";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { Queues, type QueueProps, useQueue } from "@/screens/admin/Queues";

export const tone = (status: AdminReview["status"]) => ({ accepted: "good", rejected: "bad", pending: "neutral", deciding: "warn" } as const)[status];

export function useKind() {
  const { s } = useI18n();
  return (kind: AdminReview["kind"]) => ({ new: s.admin.kindNew, update: s.admin.kindUpdate, remove: s.admin.kindRemove })[kind];
}

export const reviewName = (review: Pick<AdminReview, "name" | "path">) => review.name ?? review.path.split("/").pop()!.replace(/\.(py|hmod|atx)$/, "");

const Row = memo(function Row({ review }: { review: AdminReview }) {
  const { s, ago } = useI18n();
  const kind = useKind();
  const link = useTarget({ kind: "review", id: review.id });
  const byline = useByline(review);
  return (
    <Pressable
      {...link}
      className="flex w-full items-center gap-3 rounded-xl bg-surface p-3 text-left surface-ring [contain-intrinsic-size:auto_96px] nth-[n+9]:[content-visibility:auto]"
    >
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-center gap-1.5">
          <span className="truncate text-body font-semibold">{reviewName(review)}</span>
          {review.official && <BadgeCheck size={16} strokeWidth={2} role="img" aria-label={s.common.official} className="shrink-0 text-fg-2" />}
          <span className="ml-auto shrink-0 pl-2 text-meta text-fg-3 tabular-nums">{ago(review.decided_at ?? review.created_at)}</span>
        </div>
        {byline && (
          <p className="flex min-w-0 items-center gap-1.5 text-meta text-fg-3">
            <Faces module={review} />
            <span className="truncate">{byline}</span>
          </p>
        )}
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <Badge>{kind(review.kind)}</Badge>
          {review.status !== "pending" && <Badge tone={tone(review.status)}>{s.admin.status(review.status)}</Badge>}
          {review.mine && <Badge tone={review.mine === "accept" ? "good" : "bad"}>{review.mine === "accept" ? s.admin.youSigned : s.admin.youRejected}</Badge>}
        </div>
        {review.signed && (
          <div className="mt-2 flex items-center gap-3">
            <Tally review={review} className="flex-1" />
            <span className="shrink-0 text-footnote text-fg-3 tabular-nums">
              {review.accepts}/{review.needed} · {review.rejects}/{review.blocking}
            </span>
          </div>
        )}
      </div>
      <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
    </Pressable>
  );
});

export const Reviews = memo(function Reviews({ active }: { active: boolean }) {
  const queue = useQueue();
  return <Queues active={active} list={List} {...queue} />;
});

const List = memo(function List({ state, active }: QueueProps) {
  const { s } = useI18n();
  const list = useQuery({ ...reviewsOptions(state), ...useLive(state === "pending" ? 5000 : 15_000, active) });
  return (
    <>
      {list.isPending && <Pending />}
      {list.isError && <Failure error={list.error} onRetry={() => list.refetch()} />}
      {list.data && !list.data.length && <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" icon={ClipboardCheck} title={s.admin.noReviews} />}
      {list.data && list.data.length > 0 && (
        <div className="grid grid-cols-1 gap-2">
          {list.data.map((review) => (
            <Row key={review.id} review={review} />
          ))}
        </div>
      )}
    </>
  );
});
