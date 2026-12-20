import { cn } from "@/lib/cn";
import type { AdminReview } from "@/lib/types";

function Bar({ label, value, total, tone }: { label?: string; value: number; total: number; tone: "good" | "bad" }) {
  return (
    <div className="min-w-0 flex-1">
      {label && (
        <div className="mb-1.5 flex items-baseline justify-between gap-2 text-meta">
          <span className="truncate text-fg-2">{label}</span>
          <span className="shrink-0 font-medium tabular-nums">
            {value}/{total}
          </span>
        </div>
      )}
      <div className="h-1.5 overflow-hidden rounded-full bg-surface-3">
        <div
          className={cn("h-full rounded-full transition-[width] duration-500", tone === "good" ? "bg-good" : "bg-bad")}
          style={{ width: `${Math.min(100, (value / Math.max(1, total)) * 100)}%` }}
        />
      </div>
    </div>
  );
}

type Props = { review: Pick<AdminReview, "accepts" | "needed" | "rejects" | "blocking">; labels?: { accepts: string; rejects: string }; className?: string };

export function Tally({ review, labels, className }: Props) {
  return (
    <div className={cn("flex gap-4", className)}>
      <Bar label={labels?.accepts} value={review.accepts} total={review.needed} tone="good" />
      <Bar label={labels?.rejects} value={review.rejects} total={review.blocking} tone="bad" />
    </div>
  );
}
