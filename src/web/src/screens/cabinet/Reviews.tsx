import { Check, ChevronRight, X } from "lucide-react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { useMe } from "@/lib/queries";
import type { Developer } from "@/lib/types";
import { useProfile, useTarget } from "@/screens/admin/Link";
import { useKind } from "@/screens/admin/Reviews";
import { Tally } from "@/screens/admin/Tally";
import { Badge } from "@/ui/Badge";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";

type Review = Developer["reviews"][number];
type Voter = Review["votes"][number]["admin"];

const tones = { accepted: "good", rejected: "bad", pending: "neutral", deciding: "warn" } as const;

const label = (voter: Voter) => (voter.name && /[\p{L}\p{N}]/u.test(voter.name) ? voter.name : voter.username ? `@${voter.username}` : "FHeta");

function Moderator({ voter, verdict, reason, at }: { voter: Voter; verdict: "accept" | "reject"; reason: string | null; at: string | null }) {
  const { s, ago } = useI18n();
  const profile = useProfile(voter.repo, voter.username, voter.key);
  const good = verdict === "accept";
  const Icon = good ? Check : X;
  return (
    <div className="py-3 first:pt-0 last:pb-0">
      <Pressable flat {...profile} className="flex w-full items-center gap-3 text-left">
        <span className="relative shrink-0">
          <Avatar src={voter.photo} name={label(voter)} size={40} />
          <span className={cn("absolute -right-1 -bottom-1 grid size-[18px] place-items-center rounded-full ring-2 ring-card text-ink", good ? "bg-good" : "bg-bad")}>
            <Icon size={11} strokeWidth={3} aria-hidden />
          </span>
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-subhead font-medium">{label(voter)}</span>
          <span className="block truncate text-footnote tabular-nums">
            <span className={good ? "text-good" : "text-bad"}>{good ? s.cabinet.voteAccept : s.cabinet.voteReject}</span>
            {at && <span className="text-fg-3"> · {ago(at)}</span>}
          </span>
        </span>
        <ChevronRight size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
      </Pressable>
      {reason && (
        <p className="mt-2 ml-[52px] rounded-sm bg-surface-2 px-3 py-2 text-meta text-fg-2 wrap-anywhere whitespace-pre-line">
          <span className="font-semibold text-fg">{good ? s.cabinet.note : s.cabinet.reason}:</span> <span className="font-mono">{reason}</span>
        </p>
      )}
    </div>
  );
}

export function ReviewCard({ review }: { review: Review }) {
  const { s, ago } = useI18n();
  const kind = useKind();
  const name = review.name ?? review.path.split("/").pop()!.replace(/\.py$/, "");
  const admin = useMe((me) => me.admin).data;
  const link = useTarget(admin ? { kind: "review", id: review.id } : null);
  const decided = review.status === "accepted" || review.status === "rejected";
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
      {review.signed && !lone && <Tally review={review} labels={{ accepts: s.admin.signatures, rejects: s.admin.rejections }} className="mt-3" />}
      {review.reason && !lone && !review.votes.some((vote) => vote.reason === review.reason) && (
        <p className="mt-3 rounded-sm bg-surface-2 px-3 py-2 text-meta text-fg-2 wrap-anywhere whitespace-pre-line">
          <span className="font-semibold text-fg">{review.status === "accepted" ? s.cabinet.note : s.cabinet.reason}:</span> <span className="font-mono">{review.reason}</span>
        </p>
      )}
      {(review.votes.length > 0 || lone) && (
        <div className={cn("mt-3 divide-y divide-hair border-t border-hair pt-3", !decided && "pb-0.5")}>
          {review.votes.map((vote) => (
            <Moderator key={vote.admin.key} voter={vote.admin} verdict={vote.verdict} reason={vote.reason} at={vote.at} />
          ))}
          {lone && <Moderator voter={lone.voter} verdict={lone.verdict} reason={review.reason} at={review.decided_at} />}
        </div>
      )}
    </div>
  );
}
