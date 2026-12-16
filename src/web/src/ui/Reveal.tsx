import { motion } from "motion/react";
import { type ReactNode, useEffect, useState } from "react";
import { duration, tween } from "@/lib/motion";

const revealed = new Set<string>();

export function useReveal(key: string, live = true) {
  const [first] = useState(() => !revealed.has(key));
  useEffect(() => {
    if (live) revealed.add(key);
  }, [key, live]);
  return first;
}

export function RevealItem({ active, index, held, children }: { active: boolean; index: number; held?: boolean; children: ReactNode }) {
  if (!active || index > 11) return children;
  return (
    <motion.div initial={{ opacity: 0, transform: "translateY(8px)" }} animate={held ? { opacity: 0, transform: "translateY(8px)" } : { opacity: 1, transform: "translateY(0px)" }} transition={{ ...tween(duration.slow), delay: index * 0.03 }}>
      {children}
    </motion.div>
  );
}
