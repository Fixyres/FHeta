import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, ChevronRight, ClipboardCheck, Send } from "lucide-react";
import { type FormEvent, memo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin } from "@/lib/api";
import { cn } from "@/lib/cn";
import { problem } from "@/lib/problem";
import { haptic } from "@/lib/telegram";
import type { AdminReview } from "@/lib/types";
import { nav } from "@/nav/store";
import { refresh, reviewsOptions, useLive } from "@/screens/admin/queries";
import { Tally } from "@/screens/admin/Tally";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { TextField } from "@/ui/Field";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { Segmented } from "@/ui/Segmented";

export const tone = (status: AdminReview["status"]) => ({ accepted: "good", rejected: "bad", pending: "neutral", deciding: "warn" } as const)[status];

export function useKind() {
  const { s } = useI18n();
  return (kind: AdminReview["kind"]) => ({ new: s.admin.kindNew, update: s.admin.kindUpdate, remove: s.admin.kindRemove })[kind];
}

export const reviewName = (review: Pick<AdminReview, "name" | "path">) => review.name ?? review.path.split("/").pop()!.replace(/\.py$/, "");

function Queue() {
  const { s } = useI18n();
  const client = useQueryClient();
  const [url, setUrl] = useState("");
  const queue = useMutation({
    mutationFn: admin.queue,
    onSuccess: (review) => {
      haptic("success");
      setUrl("");
      client.setQueryData(["admin", "review", review.id], review);
      void refresh(client);
      nav.push({ name: "review", id: review.id });
    },
  });
  const error = problem(queue.error, {
    already_current: s.admin.alreadyCurrent,
    already_queued: s.admin.alreadyQueued,
    not_a_module: s.admin.notModule,
    invalid_link: s.admin.invalidLink,
    repo_ignored: s.admin.repoIgnored,
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (url.trim() && !queue.isPending) queue.mutate(url.trim());
  };
  return (
    <div className="mb-3 rounded-2xl bg-surface p-3 surface-ring">
      <p className="mb-2 flex items-center gap-2 px-1 text-subhead font-semibold">
        <Send size={16} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-2" />
        {s.admin.queueTitle}
      </p>
      <form onSubmit={submit} className="flex gap-2">
        <TextField
          className="min-w-0 flex-1"
          value={url}
          onChange={(next) => {
            setUrl(next);
            if (queue.isError) queue.reset();
          }}
          invalid={Boolean(error)}
          placeholder={s.admin.queuePlaceholder}
          aria-label={s.admin.queuePlaceholder}
          inputMode="url"
          autoCapitalize="off"
          maxLength={500}
        />
        <Button type="submit" variant="primary" icon={Send} aria-label={s.admin.send} busy={queue.isPending} disabled={!url.trim()} />
      </form>
      <p role={error ? "alert" : undefined} className={cn("mt-2 px-1 text-meta", error ? "text-bad" : "text-fg-3")}>
        {error ?? s.admin.queueHint}
      </p>
    </div>
  );
}

const Row = memo(function Row({ review }: { review: AdminReview }) {
  const { s, ago } = useI18n();
  const kind = useKind();
  const client = useQueryClient();
  return (
    <Pressable
      onClick={() => {
        haptic("light");
        client.setQueryData(["admin", "review", review.id], review);
        nav.push({ name: "review", id: review.id });
      }}
      className="flex w-full items-center gap-3 rounded-xl bg-surface p-3 text-left surface-ring [contain-intrinsic-size:auto_96px] [content-visibility:auto]"
    >
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-center gap-1.5">
          <span className="truncate text-body font-semibold">{reviewName(review)}</span>
          {review.official && <BadgeCheck size={16} strokeWidth={2} role="img" aria-label={s.common.official} className="shrink-0 text-fg-2" />}
        </div>
        <p className="truncate text-meta text-fg-3">{[review.author, review.repo].filter(Boolean).join(" · ")}</p>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <Badge>{kind(review.kind)}</Badge>
          <Badge tone={tone(review.status)}>{s.admin.status(review.status)}</Badge>
          {review.mine && <Badge tone={review.mine === "accept" ? "good" : "bad"}>{review.mine === "accept" ? s.admin.youSigned : s.admin.youRejected}</Badge>}
          <span className="ml-auto shrink-0 text-meta text-fg-3 tabular-nums">{ago(review.decided_at ?? review.created_at)}</span>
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
  const { s } = useI18n();
  const [state, setState] = useState<"pending" | "decided">("pending");
  const list = useQuery({ ...reviewsOptions(state), ...useLive(state === "pending" ? 5000 : 15_000, active) });
  return (
    <>
      <Queue />
      <Segmented
        block
        value={state}
        onChange={setState}
        options={[
          { value: "pending", label: s.admin.pending },
          { value: "decided", label: s.admin.decided },
        ]}
      />
      <div className="mt-3">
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
      </div>
    </>
  );
});
