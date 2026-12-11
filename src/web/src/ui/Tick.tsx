import { Check } from "lucide-react";
import { motion } from "motion/react";
import { cn } from "@/lib/cn";
import { spring } from "@/lib/motion";

export function Tick({ on }: { on: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-6 shrink-0 place-items-center rounded-full transition-colors duration-200",
        on ? "bg-accent text-ink" : "shadow-[inset_0_0_0_1.5px_var(--hair-2)]",
      )}
    >
      <motion.span initial={false} animate={on ? { scale: 1, opacity: 1 } : { scale: 0.5, opacity: 0 }} transition={spring} className="grid">
        <Check size={14} strokeWidth={3} />
      </motion.span>
    </span>
  );
}
