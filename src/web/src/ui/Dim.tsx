import { AnimatePresence, motion } from "motion/react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";

export function Dim({ busy, className, children }: { busy: boolean; className?: string; children: ReactNode }) {
  return (
    <div aria-busy={busy || undefined} className={cn("relative", className)}>
      {children}
      <AnimatePresence initial={false}>
        {busy && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1, transition: { ...tween(duration.base), delay: duration.fast } }}
            exit={{ opacity: 0, transition: tween(duration.fast) }}
            className="absolute inset-0 z-10 bg-bg/40"
          />
        )}
      </AnimatePresence>
    </div>
  );
}
