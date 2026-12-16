import { motion } from "motion/react";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";

export function Dim({ className }: { className?: string }) {
  return (
    <motion.div
      aria-hidden
      initial={{ opacity: 0 }}
      animate={{ opacity: 1, transition: { ...tween(duration.slow), delay: duration.fast } }}
      className={cn("absolute inset-x-0 top-11 bottom-0 z-10 touch-none bg-linear-to-b from-transparent to-bg/50 to-[64px]", className)}
    />
  );
}
