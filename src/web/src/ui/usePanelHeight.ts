import { useReducedMotion } from "motion/react";
import { type RefObject, useLayoutEffect, useRef } from "react";
import { duration } from "@/lib/motion";

type ElementRef = RefObject<HTMLDivElement | null>;

export function usePanelHeight(content: ElementRef, key: string | boolean | undefined, scroller?: ElementRef) {
  const box = useRef<HTMLDivElement>(null);
  const shown = useRef<number | null>(null);
  const still = useReducedMotion();

  useLayoutEffect(() => {
    const node = box.current;
    const pane = content.current;
    if (!node || !pane) return;
    const outer = scroller?.current;
    const body = outer?.firstElementChild;
    let reserved = false;
    let frame = 0;
    let target = -1;
    let steer = true;
    const release = () => {
      steer = false;
    };
    const clear = () => {
      if (!reserved) return;
      if (body instanceof HTMLElement) body.style.minHeight = "";
      reserved = false;
      outer?.removeEventListener("touchstart", release);
      outer?.removeEventListener("wheel", release);
    };
    const settle = (height: number) => {
      cancelAnimationFrame(frame);
      clear();
      frame = 0;
      node.style.height = "";
      delete node.dataset.resizing;
      shown.current = height;
    };
    const glide = (to: number) => {
      if (frame && Math.abs(to - target) < 1) return;
      const from = shown.current;
      if (still || from === null || Math.abs(from - to) < 1 || node.closest("[inert]") || pane.querySelector("[data-resizing]")) {
        return settle(to);
      }
      cancelAnimationFrame(frame);
      clear();
      steer = true;
      target = to;
      node.dataset.resizing = "";
      node.style.height = `${from}px`;
      const top = outer?.scrollTop ?? 0;
      const end = outer && to < from ? Math.max(0, Math.min(top, outer.scrollHeight - outer.clientHeight - (from - to))) : top;
      if (top > end && body instanceof HTMLElement && outer) {
        body.style.minHeight = `calc(100% + ${top}px)`;
        reserved = true;
        outer.addEventListener("touchstart", release, { passive: true });
        outer.addEventListener("wheel", release, { passive: true });
      }
      const limit = outer ? outer.getBoundingClientRect().bottom - node.getBoundingClientRect().top + 16 : Infinity;
      const start = Math.min(from, Math.max(limit, to));
      const finish = Math.min(to, Math.max(limit, from));
      if (start === finish && top === end) return settle(to);
      let begin: number | undefined;
      const tick = (now: number) => {
        begin ??= now;
        const time = Math.min(1, (now - begin) / (duration.slow * 1000));
        const progress = time * time * (3 - 2 * time);
        const height = start + (finish - start) * progress;
        shown.current = height;
        if (outer && steer && end < top) outer.scrollTop = top + (end - top) * progress;
        node.style.height = `${height}px`;
        if (time < 1) frame = requestAnimationFrame(tick);
        else settle(to);
      };
      frame = requestAnimationFrame(tick);
    };
    glide(pane.offsetHeight);
    const observer = new ResizeObserver(([entry]) => glide(entry?.borderBoxSize[0]?.blockSize ?? pane.offsetHeight));
    observer.observe(pane);
    return () => {
      observer.disconnect();
      clear();
      cancelAnimationFrame(frame);
    };
  }, [content, key, still, scroller]);

  return box;
}
