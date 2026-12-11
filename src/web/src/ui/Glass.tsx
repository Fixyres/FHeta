import { type HTMLMotionProps, motion } from "motion/react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

type Props = Omit<HTMLMotionProps<"div">, "children"> & { strong?: boolean; behind?: ReactNode; children?: ReactNode };

export function Glass({ strong, behind, className, children, ...props }: Props) {
  return (
    <motion.div className={cn("relative", behind ? "glass-edge" : "glass", strong && "glass-strong", className)} {...props}>
      {behind && (
        <div aria-hidden className="pointer-events-none absolute inset-0 -z-10 overflow-hidden rounded-[inherit]">
          <div className="absolute inset-0 bg-bg saturate-160">{behind}</div>
          <div className="glass-fill absolute inset-0" />
        </div>
      )}
      {children}
    </motion.div>
  );
}
