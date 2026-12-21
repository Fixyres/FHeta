import { Check, ChevronRight, X } from "lucide-react";
import type { ComponentProps } from "react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";

type Props = {
  name: string;
  photo: string | null;
  profile: ComponentProps<typeof Pressable>;
  verdict: "accept" | "reject";
  reason: string | null;
  at: string | null;
  mono?: boolean;
};

export function VoteRow({ name, photo, profile, verdict, reason, at, mono }: Props) {
  const { s, ago } = useI18n();
  const good = verdict === "accept";
  const Icon = good ? Check : X;
  return (
    <div className="py-3 first:pt-0 last:pb-0">
      <Pressable flat {...profile} className="flex w-full items-center gap-3 text-left active:opacity-70">
        <span className="relative shrink-0">
          <Avatar src={photo} name={name} size={40} />
          <span className={cn("absolute -right-1 -bottom-1 grid size-[18px] place-items-center rounded-full ring-2 ring-card text-ink", good ? "bg-good" : "bg-bad")}>
            <Icon size={11} strokeWidth={3} aria-hidden />
          </span>
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-subhead font-medium">{name}</span>
          <span className="block truncate text-footnote tabular-nums">
            <span className={good ? "text-good" : "text-bad"}>{good ? s.cabinet.voteAccept : s.cabinet.voteReject}</span>
            {at && <span className="text-fg-3"> · {ago(at)}</span>}
          </span>
        </span>
        <ChevronRight size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
      </Pressable>
      {reason && (
        <p className="mt-2 ml-[52px] rounded-sm bg-surface-2 px-3 py-2 text-meta text-fg-2 wrap-anywhere whitespace-pre-line">
          <span className="font-semibold text-fg">{good ? s.cabinet.note : s.cabinet.reason}:</span> <span className={mono ? "font-mono" : undefined}>{reason}</span>
        </p>
      )}
    </div>
  );
}
