import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

const tones = {
  neutral: "bg-accent-soft text-fg",
  good: "bg-surface-2 text-good",
  bad: "bg-surface-2 text-bad",
  warn: "bg-surface-2 text-warn",
};

export function Badge({ icon: Icon, tone = "neutral", children }: { icon?: LucideIcon; tone?: keyof typeof tones; children: ReactNode }) {
  return (
    <span className={cn("inline-flex h-5 shrink-0 items-center gap-1 rounded-full px-2 text-footnote font-medium", tones[tone])}>
      {Icon && <Icon size={12} strokeWidth={2.25} aria-hidden />}
      {children}
    </span>
  );
}
