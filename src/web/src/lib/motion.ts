import { PresenceContext, type Transition, usePresence, useReducedMotion } from "motion/react";
import { useContext, useLayoutEffect, useRef } from "react";

const ease = [0.22, 1, 0.36, 1] as const;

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

export const spring: Transition = { type: "spring", bounce: 0, visualDuration: 0.32 };

export const press = { scale: 0.97 } as const;

export function useSlide<T extends HTMLElement>(to: string, { from, leave = duration.slow }: { from?: string; leave?: number } = {}) {
  const ref = useRef<T>(null);
  const running = useRef<Animation | null | undefined>(undefined);
  const waiting = useRef(0);
  const [present, remove] = usePresence();
  const still = useReducedMotion();
  const instant = useContext(PresenceContext)?.initial === false;
  const target = present ? to : (from ?? to);

  useLayoutEffect(() => {
    const node = ref.current;
    if (!node) return;
    const entering = running.current === undefined;
    const start = entering ? (instant ? undefined : from) : getComputedStyle(node).transform;
    cancelAnimationFrame(waiting.current);
    running.current?.cancel();
    running.current = null;
    if (still || start === undefined) {
      node.style.transform = target;
      if (!present) remove?.();
      return;
    }
    const begin = () => {
      node.style.transform = target;
      const animation = node.animate([{ transform: start }, { transform: target }], {
        duration: (present ? duration.slow : leave) * 1000,
        easing: `cubic-bezier(${ease.join(", ")})`,
      });
      running.current = animation;
      animation.onfinish = () => {
        if (!present) remove?.();
      };
    };
    if (!present || (!entering && target === "none")) return begin();
    node.style.transform = start;
    let frames = 3;
    const tick = () => {
      if (--frames) waiting.current = requestAnimationFrame(tick);
      else begin();
    };
    waiting.current = requestAnimationFrame(tick);
  }, [target]);

  return ref;
}
