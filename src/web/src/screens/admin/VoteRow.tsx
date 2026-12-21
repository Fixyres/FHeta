import { Check, ChevronRight, X } from "lucide-react";
import type { ComponentProps } from "react";
import { DecisionNote } from "@/blocks/DecisionNote";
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
  label?: string;
};

export function VoteRow({ name, photo, profile, verdict, reason, at, label }: Props) {
  const { s, ago } = useI18n();
  const good = verdict === "accept";
  const Icon = good ? Check : X;
  return (
    <div className="py-3 first:pt-0 last:pb-0">
      <Pressable {...profile} className="glass-flat relative flex w-full items-center gap-3 rounded-full py-1.5 pr-3 pl-1.5 text-left transition-colors duration-150 active:bg-surface-3">
        <span className="relative shrink-0">
          <Avatar src={photo} name={name} size={40} />
          <span className={cn("absolute -right-1 -bottom-1 grid size-[18px] place-items-center rounded-full ring-2 ring-card text-ink", good ? "bg-good" : "bg-bad")}>
            <Icon size={11} strokeWidth={3} aria-hidden />
          </span>
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-subhead font-medium">{name}</span>
          <span className="block truncate text-footnote tabular-nums">
            <span className={good ? "text-good" : "text-bad"}>{label ?? (good ? s.cabinet.voteAccept : s.cabinet.voteReject)}</span>
            {at && <span className="text-fg-3"> · {ago(at)}</span>}
          </span>
        </span>
        <ChevronRight size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
      </Pressable>
      {reason && <DecisionNote accepted={good} text={reason} />}
    </div>
  );
}
