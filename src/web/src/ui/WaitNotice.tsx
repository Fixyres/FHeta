import { Clock3 } from "lucide-react";
import { cn } from "@/lib/cn";

export function WaitNotice({ message, className }: { message: string; className?: string }) {
  return (
    <div role="timer" className={cn("flex items-center justify-center gap-2 text-meta text-fg-2 tabular-nums", className)}>
      <Clock3 size={16} strokeWidth={1.75} className="shrink-0 text-warn" aria-hidden />
      <span className="min-w-0 text-balance wrap-anywhere">{message}</span>
    </div>
  );
}
