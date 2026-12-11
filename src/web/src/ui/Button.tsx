import { LoaderCircle, type LucideIcon } from "lucide-react";
import type { HTMLMotionProps } from "motion/react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { Pressable } from "@/ui/Pressable";

const variants = {
  primary: "bg-accent text-ink",
  secondary: "bg-surface-2 text-fg surface-ring",
  ghost: "text-fg-2",
  danger: "bg-surface-2 text-bad surface-ring",
  good: "bg-good text-bg",
};

const sizes = {
  md: { box: "h-11 gap-2 rounded-md px-4 text-body font-medium", square: "w-11 px-0", icon: 20 },
  sm: { box: "h-8 gap-1 rounded-sm px-3 text-subhead font-medium", square: "w-8 px-0", icon: 16 },
};

type Props = Omit<HTMLMotionProps<"button">, "children"> & {
  variant?: keyof typeof variants;
  size?: keyof typeof sizes;
  icon?: LucideIcon;
  block?: boolean;
  busy?: boolean;
  children?: ReactNode;
};

export function Button({ variant = "secondary", size = "md", icon, block, busy, disabled, className, children, ...props }: Props) {
  const scale = sizes[size];
  const Icon = busy ? LoaderCircle : icon;
  return (
    <Pressable
      className={cn(
        "inline-flex shrink-0 items-center justify-center whitespace-nowrap",
        variants[variant],
        scale.box,
        !children && scale.square,
        block && "flex w-full",
        busy && "disabled:opacity-100",
        disabled && !busy && variant === "primary" && "bg-surface-2 text-fg-3 disabled:opacity-100",
        className,
      )}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      {...props}
    >
      {Icon && <Icon size={scale.icon} strokeWidth={1.75} aria-hidden className={cn("shrink-0", busy && "animate-spin")} />}
      {children && <span className="min-w-0 truncate">{children}</span>}
    </Pressable>
  );
}
