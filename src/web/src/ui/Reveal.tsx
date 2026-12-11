import { motion } from "motion/react";
import { type ReactNode, useEffect, useState } from "react";
import { duration, tween } from "@/lib/motion";

const revealed = new Set<string>();

export function useReveal(key: string) {
  const [first] = useState(() => !revealed.has(key));
  useEffect(() => {
    revealed.add(key);
  }, [key]);
  return first;
}

export function RevealItem({ active, index, children }: { active: boolean; index: number; children: ReactNode }) {
  if (!active || index > 11) return children;
  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ ...tween(duration.slow), delay: index * 0.03 }}>
      {children}
    </motion.div>
  );
}
