import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

type Props = { icon?: LucideIcon; title: string; hint?: string | null; action?: ReactNode; fill?: boolean; className?: string };

export function EmptyState({ icon: Icon, title, hint, action, fill, className }: Props) {
  return (
    <div className={cn("flex min-h-60 flex-col items-center justify-center px-4 py-8 text-center", fill && "-mb-[var(--air,0px)] min-h-[calc(100dvh-var(--head)-var(--foot)-var(--above,0px))]", className)}>
      {Icon && (
        <div className="mb-4 grid size-12 place-items-center rounded-full bg-surface-2 text-fg-2">
          <Icon size={22} strokeWidth={1.75} aria-hidden />
        </div>
      )}
      <p className="text-body font-medium text-fg-2">{title}</p>
      {hint && <p className="mt-1 text-subhead text-fg-3">{hint}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
