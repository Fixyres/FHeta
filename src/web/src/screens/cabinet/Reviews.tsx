import { ChevronRight } from "lucide-react";
import { useI18n } from "@/i18n";
import { useMe } from "@/lib/queries";
import type { Developer } from "@/lib/types";
import { useTarget } from "@/screens/admin/Link";
import { useKind } from "@/screens/admin/Reviews";
import { Moderator, ReviewTally } from "@/screens/admin/Tally";
import { Badge } from "@/ui/Badge";
import { Pressable } from "@/ui/Pressable";

type Review = Developer["reviews"][number];

const tones = { accepted: "good", rejected: "bad", pending: "neutral", deciding: "warn" } as const;

export function ReviewCard({ review }: { review: Review }) {
  const { s, ago } = useI18n();
  const kind = useKind();
  const name = review.name ?? review.path.split("/").pop()!.replace(/\.py$/, "");
  const admin = useMe((me) => me.admin).data;
  const link = useTarget(admin ? { kind: "review", id: review.id } : null);
  const lone = !review.votes.length && review.decided_by ? { voter: review.decided_by, verdict: review.status === "accepted" ? ("accept" as const) : ("reject" as const) } : null;
  const head = (
    <>
      <div className="flex min-w-0 items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="truncate text-body font-semibold">{name}</p>
          {review.author && <p className="truncate text-meta text-fg-3">{review.author}</p>}
        </div>
        <span className="shrink-0 pt-0.5 text-meta text-fg-3 tabular-nums">{ago(review.decided_at ?? review.created_at)}</span>
        {admin && <ChevronRight size={18} strokeWidth={1.75} aria-hidden className="mt-0.5 shrink-0 text-fg-3" />}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <Badge>{kind(review.kind)}</Badge>
        <Badge tone={tones[review.status]}>{s.cabinet[review.status]}</Badge>
      </div>
    </>
  );
  return (
    <div className="rounded-xl bg-surface p-3 surface-ring">
      {admin ? (
        <Pressable flat {...link} className="block w-full text-left">
          {head}
        </Pressable>
      ) : (
        head
      )}
      {review.reason && !lone && !review.votes.some((vote) => vote.reason === review.reason) && (
        <p className="mt-3 rounded-sm bg-surface-2 px-3 py-2 text-meta text-fg-2 wrap-anywhere whitespace-pre-line">
          <span className="font-semibold text-fg">{review.status === "accepted" ? s.cabinet.note : s.cabinet.reason}:</span> <span className="font-mono">{review.reason}</span>
        </p>
      )}
      {review.signed && !lone && <ReviewTally review={review} inset />}
      {lone && (
        <div className="mt-3 border-t border-hair pt-3">
          <Moderator admin={lone.voter} verdict={lone.verdict} reason={review.reason} at={review.decided_at} />
        </div>
      )}
    </div>
  );
}
