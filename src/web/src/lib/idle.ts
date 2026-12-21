import { startTransition, useEffect, useState } from "react";
import { duration } from "@/lib/motion";
import { useForeground } from "@/nav/layer";

let busy = 0;

export const stir = () => {
  busy = performance.now() + 700;
};

for (const event of ["pointerdown", "touchmove", "wheel", "keydown", "scroll"]) addEventListener(event, stir, { passive: true, capture: true });

export const calmIn = () => Math.max(0, busy - performance.now());

export function idle(run: () => void, timeout: number) {
  if (typeof requestIdleCallback === "function") {
    const handle = requestIdleCallback(run, { timeout });
    return () => cancelIdleCallback(handle);
  }
  const handle = setTimeout(run, 16);
  return () => clearTimeout(handle);
}

export function whenCalm(run: () => void, patience = 5000) {
  const until = performance.now() + patience;
  const attempt = () => {
    const wait = Math.min(calmIn(), until - performance.now());
    if (wait > 0) setTimeout(attempt, wait + 30);
    else idle(() => startTransition(run), 1000);
  };
  attempt();
}

export function useSettled(timeout = 1500, offstage = false) {
  const foreground = useForeground();
  const allowed = foreground || offstage;
  const [settled, setSettled] = useState(false);
  useEffect(() => {
    if (!allowed || settled) return;
    let cancel = () => {};
    const attempt = () => {
      const wait = calmIn();
      if (wait > 0) {
        const timer = window.setTimeout(attempt, wait + 30);
        cancel = () => clearTimeout(timer);
        return;
      }
      cancel = idle(() => setSettled(true), timeout);
    };
    const timer = setTimeout(attempt, duration.slow * 1000 + 120);
    return () => {
      clearTimeout(timer);
      cancel();
    };
  }, [allowed, settled, timeout]);
  return settled;
}

export function useStaged(total: number) {
  const foreground = useForeground();
  const [stage, setStage] = useState(foreground ? total : 0);
  useEffect(() => {
    if (foreground || stage >= total) return;
    let cancel = () => {};
    const step = () => {
      const wait = calmIn();
      if (wait > 0) {
        const timer = window.setTimeout(step, wait + 30);
        cancel = () => clearTimeout(timer);
        return;
      }
      cancel = idle(() => startTransition(() => setStage((value) => value + 1)), 500);
    };
    step();
    return () => cancel();
  }, [foreground, stage, total]);
  return foreground ? total : stage;
}
