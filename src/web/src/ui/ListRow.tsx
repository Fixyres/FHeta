import type { LucideIcon } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Pressable } from "@/ui/Pressable";

type Props = Omit<ComponentProps<"button">, "children"> & {
  icon?: LucideIcon;
  leading?: ReactNode;
  trailing?: ReactNode;
  danger?: boolean;
  children: ReactNode;
};

export function ListRow({ icon: Icon, leading, trailing, danger, className, children, ...props }: Props) {
  return (
    <Pressable
      flat
      className={cn(
        "flex min-h-12 w-full items-center gap-3 rounded-md px-3 py-2 text-left text-body transition-colors duration-150 active:bg-surface",
        danger ? "text-bad" : "text-fg",
        className,
      )}
      {...props}
    >
      {Icon && <Icon size={20} strokeWidth={1.75} aria-hidden className="shrink-0" />}
      {leading}
      <span className="min-w-0 flex-1 truncate">{children}</span>
      {trailing}
    </Pressable>
  );
}
