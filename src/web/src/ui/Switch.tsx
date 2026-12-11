import { motion } from "motion/react";
import { cn } from "@/lib/cn";
import { spring } from "@/lib/motion";
import { haptic } from "@/lib/telegram";

type Props = { checked: boolean; onChange: (checked: boolean) => void; label: string; className?: string };

export function Switch({ checked, onChange, label, className }: Props) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={() => {
        haptic("select");
        onChange(!checked);
      }}
      className={cn(
        "relative h-8 w-13 shrink-0 touch-manipulation rounded-full p-1 transition-colors duration-200",
        checked ? "bg-accent" : "bg-surface-3",
        className,
      )}
    >
      <motion.span
        initial={false}
        animate={{ x: checked ? 20 : 0 }}
        transition={spring}
        className={cn("block size-6 rounded-full shadow-[0_1px_3px_rgb(0_0_0/0.3)] transition-colors duration-200", checked ? "bg-ink" : "bg-fg light:bg-ink")}
      />
    </button>
  );
}
