import { Clock3 } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import type { useRateLimit } from "@/lib/rateLimit";

const remaining = (until: number) => Math.max(0, Math.ceil((until - Date.now()) / 1000));
const pad = (n: number) => String(n).padStart(2, "0");

function Countdown({ until }: { until: number }) {
  const [seconds, setSeconds] = useState(() => remaining(until));
  useEffect(() => {
    let timer: number | undefined;
    const sync = () => {
      clearTimeout(timer);
      if (document.hidden) return;
      const left = remaining(until);
      setSeconds(left);
      if (left > 0) timer = window.setTimeout(sync, Math.max(1, until - Date.now() - (left - 1) * 1000 + 1));
    };
    sync();
    document.addEventListener("visibilitychange", sync);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [until]);

  return (
    <span dir="ltr" className="inline-block w-[8ch] shrink-0 text-center font-mono font-medium text-fg">
      {pad(Math.floor(seconds / 3600))}:{pad(Math.floor(seconds / 60) % 60)}:{pad(seconds % 60)}
    </span>
  );
}

type Props = { limit: ReturnType<typeof useRateLimit>; className?: string; floating?: boolean };

export function WaitNotice({ limit, className, floating }: Props) {
  const { s, clock } = useI18n();
  const still = useReducedMotion();
  const shift = still ? 0 : 4;
  return (
    <AnimatePresence>
      {limit.visible && (
        <motion.div
          role="timer"
          initial={{ opacity: 0, y: shift }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: shift, transition: tween(duration.fast) }}
          transition={tween(still ? duration.fast : duration.base)}
          className={cn("pointer-events-none absolute inset-x-0 flex items-center justify-center", className)}
        >
          <div className={cn("flex items-center justify-center gap-2 text-center text-meta text-fg-2 tabular-nums", floating && "rounded-full bg-bg px-3 py-2 surface-ring")}>
            <Clock3 size={16} strokeWidth={1.75} className="shrink-0 text-warn" aria-hidden />
            {limit.until ? (
              <>
                <span>{s.common.retryAt(clock(limit.until))}</span>
                <span aria-hidden className="h-3 w-px shrink-0 bg-hair-2" />
                <Countdown until={limit.until} />
              </>
            ) : s.common.slow}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
