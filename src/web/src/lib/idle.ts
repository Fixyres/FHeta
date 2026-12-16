import { useEffect, useState } from "react";
import { duration } from "@/lib/motion";
import { useForeground } from "@/nav/layer";

export function idle(run: () => void, timeout: number) {
  if (typeof requestIdleCallback === "function") {
    const handle = requestIdleCallback(run, { timeout });
    return () => cancelIdleCallback(handle);
  }
  const handle = setTimeout(run, 16);
  return () => clearTimeout(handle);
}

export function useSettled(timeout = 1500) {
  const foreground = useForeground();
  const [settled, setSettled] = useState(false);
  useEffect(() => {
    if (!foreground || settled) return;
    let cancel = () => {};
    const timer = setTimeout(() => {
      cancel = idle(() => setSettled(true), timeout);
    }, duration.slow * 1000 + 120);
    return () => {
      clearTimeout(timer);
      cancel();
    };
  }, [foreground, settled, timeout]);
  return settled;
}
