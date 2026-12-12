import { AnimatePresence, motion } from "motion/react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";

export function Dim({ busy, snap, className, children }: { busy: boolean; snap?: boolean; className?: string; children: ReactNode }) {
  return (
    <div aria-busy={busy || undefined} className={cn("relative", className)}>
      {children}
      <AnimatePresence initial={false}>
        {busy && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1, transition: { ...tween(duration.slow), delay: duration.fast } }}
            exit={{ opacity: 0, transition: tween(snap ? 0 : duration.slow) }}
            className="absolute inset-0 z-10 bg-bg/50 [mask-image:linear-gradient(to_bottom,transparent,black_32px,black_calc(100%-160px),transparent)]"
          />
        )}
      </AnimatePresence>
    </div>
  );
}
