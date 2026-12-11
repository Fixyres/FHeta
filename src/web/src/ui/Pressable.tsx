import { type HTMLMotionProps, motion } from "motion/react";
import { cn } from "@/lib/cn";
import { duration, press, tween } from "@/lib/motion";

export function Pressable({ className, type = "button", disabled, ...props }: HTMLMotionProps<"button">) {
  return (
    <motion.button
      type={type}
      disabled={disabled}
      whileTap={disabled ? undefined : press}
      transition={tween(duration.fast)}
      className={cn("touch-manipulation select-none disabled:opacity-50", className)}
      {...props}
    />
  );
}
