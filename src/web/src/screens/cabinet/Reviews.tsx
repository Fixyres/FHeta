import { useI18n } from "@/i18n";
import type { Developer } from "@/lib/types";
import { Badge } from "@/ui/Badge";

type Review = Developer["reviews"][number];

const tones = { accepted: "good", rejected: "bad", pending: "neutral", deciding: "neutral" } as const;

export function ReviewCard({ review }: { review: Review }) {
  const { s, ago } = useI18n();
  const name = review.name ?? review.path.split("/").pop()!.replace(/\.py$/, "");
  return (
    <div className="rounded-xl bg-surface p-3 surface-ring">
      <div className="flex items-center gap-2">
        <Badge tone={tones[review.status]}>{s.cabinet[review.status]}</Badge>
        <span className="ml-auto shrink-0 text-meta text-fg-3 tabular-nums">{ago(review.decided_at ?? review.created_at)}</span>
      </div>
      <p className="mt-2 text-subhead font-medium wrap-anywhere">{review.author ? s.cabinet.by(name, review.author) : name}</p>
      {review.reason && (
        <div className="mt-2 rounded-sm bg-surface-2 px-3 py-2 text-subhead text-fg-2 wrap-anywhere whitespace-pre-line">
          <span className="font-medium text-fg">{s.cabinet.reason}</span> {review.reason}
        </div>
      )}
    </div>
  );
}
