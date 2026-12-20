import { useI18n } from "@/i18n";
import { intent } from "@/lib/intent";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import type { Developer } from "@/lib/types";
import { nav } from "@/nav/store";
import { Badge } from "@/ui/Badge";
import { Pressable } from "@/ui/Pressable";

type Review = Developer["reviews"][number];

const tones = { accepted: "good", rejected: "bad", pending: "neutral", deciding: "warn" } as const;

export function ReviewCard({ review }: { review: Review }) {
  const { s, ago } = useI18n();
  const name = review.name ?? review.path.split("/").pop()!.replace(/\.py$/, "");
  const admin = useMe((me) => me.admin).data;
  const body = (
    <>
      <div className="flex items-center gap-2">
        <Badge tone={tones[review.status]}>{s.cabinet[review.status]}</Badge>
        <span className="ml-auto shrink-0 text-meta text-fg-3 tabular-nums">{ago(review.decided_at ?? review.created_at)}</span>
      </div>
      <p className="mt-2 text-subhead font-medium wrap-anywhere">{review.author ? s.cabinet.by(name, review.author) : name}</p>
      {review.reason && (
        <div className="mt-2 rounded-sm bg-surface-2 px-3 py-2 text-subhead text-fg-2 wrap-anywhere whitespace-pre-line">
          <span className="font-semibold text-fg">{review.status === "accepted" ? s.cabinet.note : s.cabinet.reason}:</span> {review.reason}
        </div>
      )}
    </>
  );
  if (!admin) return <div className="rounded-xl bg-surface p-3 surface-ring">{body}</div>;
  return (
    <Pressable
      {...intent(() => void nav.prepare({ name: "review", id: review.id }), 90, () => nav.discard({ name: "review", id: review.id }))}
      onClick={() => {
        haptic("light");
        nav.push({ name: "review", id: review.id });
      }}
      className="block w-full rounded-xl bg-surface p-3 text-left surface-ring"
    >
      {body}
    </Pressable>
  );
}
