import { ShieldCheck } from "lucide-react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";

export function AdminMark({ className }: { className?: string }) {
  const { s } = useI18n();
  return (
    <span className={cn("inline-flex h-[18px] shrink-0 items-center gap-0.5 rounded-full bg-accent pr-1.5 pl-1 text-caption font-semibold tracking-wide text-ink", className)}>
      <ShieldCheck size={11} strokeWidth={2.75} aria-hidden />
      {s.admin.adminBadge}
    </span>
  );
}
