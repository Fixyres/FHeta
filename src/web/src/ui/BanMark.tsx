import { Ban } from "lucide-react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";

export function BanMark({ className }: { className?: string }) {
  const { s } = useI18n();
  return (
    <span
      className={cn(
        "inline-flex h-[18px] shrink-0 items-center gap-0.5 rounded-full bg-bad pr-1.5 pl-1 text-caption font-semibold tracking-wide text-bg shadow-[0_0_12px_-2px_var(--bad)]",
        className,
      )}
    >
      <Ban size={11} strokeWidth={2.75} aria-hidden />
      {s.common.banned}
    </span>
  );
}
