import { PresenceContext, type Transition, usePresence } from "motion/react";
import { useContext, useEffectEvent, useLayoutEffect, useRef, useSyncExternalStore } from "react";

const ease = [0.22, 1, 0.36, 1] as const;
export const easing = `cubic-bezier(${ease.join(", ")})`;

const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
const subscribe = (update: () => void) => {
  reduced.addEventListener("change", update);
  return () => reduced.removeEventListener("change", update);
};
const useReducedMotion = () => useSyncExternalStore(subscribe, () => reduced.matches);

export const prefersReduced = () => reduced.matches;

export const duration = { fast: 0.12, base: 0.2, slow: 0.36 } as const;

export const eased = (x: number) => {
  const at = (a: number, b: number, t: number) => 3 * a * t * (1 - t) ** 2 + 3 * b * (1 - t) * t * t + t ** 3;
  let low = 0;
  let high = 1;
  for (let step = 0; step < 24; step++) {
    const middle = (low + high) / 2;
    if (at(ease[0], ease[2], middle) < x) low = middle;
    else high = middle;
  }
  return at(ease[1], ease[3], (low + high) / 2);
};

export const tween = (seconds: number = duration.base): Transition => ({ type: "tween", duration: seconds, ease });

export const spring = { type: "spring", bounce: 0, visualDuration: 0.32 } as const satisfies Transition;

export const press = { scale: 0.97 } as const;

export function useSlide<T extends HTMLElement>(to: string, { from, leave = duration.slow }: { from?: string; leave?: number } = {}) {
  const ref = useRef<T>(null);
  const running = useRef<Animation | null>(null);
  const previous = useRef<string | undefined>(undefined);
  const [present, remove] = usePresence();
  const still = useReducedMotion();
  const instant = useContext(PresenceContext)?.initial === false;
  const target = present ? to : (from ?? to);
  const finish = useEffectEvent(() => {
    if (!present) remove?.();
  });

  useLayoutEffect(() => () => {
    running.current?.cancel();
    running.current = null;
    previous.current = undefined;
  }, []);

  useLayoutEffect(() => {
    const node = ref.current;
    if (!node) return;
    const active = running.current;
    const start = active && !still ? getComputedStyle(node).transform : previous.current ?? (instant ? undefined : from);
    active?.cancel();
    running.current = null;
    previous.current = target;
    node.style.transform = target;
    if (still || start === undefined || start === target) {
      if (!present) {
        const frame = requestAnimationFrame(() => finish());
        return () => cancelAnimationFrame(frame);
      }
      return;
    }
    const animation = node.animate([{ transform: start }, { transform: target }], {
      duration: (present ? duration.slow : leave) * 1000,
      easing,
    });
    running.current = animation;
    animation.onfinish = () => {
      if (running.current !== animation) return;
      running.current = null;
      finish();
    };
  }, [target, present, still]);

  return ref;
}
