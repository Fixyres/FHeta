import { cubicBezier, useReducedMotion } from "motion/react";
import { type RefObject, useLayoutEffect, useRef } from "react";
import { stir } from "@/lib/idle";
import { duration } from "@/lib/motion";

type ElementRef = RefObject<HTMLDivElement | null>;

export function usePanelHeight(content: ElementRef, key: string | boolean | undefined, scroller?: ElementRef, steady = false) {
  const box = useRef<HTMLDivElement>(null);
  const shown = useRef<number | null>(null);
  const held = useRef<HTMLElement | null>(null);
  const still = useReducedMotion();

  useLayoutEffect(
    () => () => {
      if (held.current) held.current.style.minHeight = "";
      held.current = null;
    },
    [],
  );

  useLayoutEffect(() => {
    const node = box.current;
    const pane = content.current;
    if (!node || !pane) return;
    const outer = scroller?.current;
    const body = outer?.firstElementChild;
    const page = outer?.querySelector("[data-page]");
    let frame = 0;
    let target = -1;
    let end = 0;
    let steer = true;
    let timer = 0;
    let waiting = false;
    const release = () => {
      steer = false;
    };
    const back = () => {
      clearTimeout(timer);
      if (!outer || outer.scrollTop <= end + 1) return free();
      timer = window.setTimeout(() => outer.scrollTo({ top: end, behavior: "smooth" }), 140);
    };
    const listen = (on: boolean) => {
      for (const event of ["touchstart", "wheel"]) outer?.[on ? "addEventListener" : "removeEventListener"](event, release, { passive: true } as AddEventListenerOptions);
    };
    const forget = () => {
      clearTimeout(timer);
      outer?.removeEventListener("scroll", back);
      outer?.removeEventListener("touchend", back);
      listen(false);
    };
    const free = () => {
      forget();
      if (held.current) held.current.style.minHeight = "";
      held.current = null;
    };
    const settle = (height: number) => {
      cancelAnimationFrame(frame);
      frame = 0;
      waiting = false;
      node.style.height = "";
      node.style.minHeight = `${height}px`;
      shown.current = height;
      if (held.current && outer && outer.scrollTop > end + 1) {
        listen(false);
        outer.addEventListener("scroll", back, { passive: true });
        outer.addEventListener("touchend", back, { passive: true });
        back();
      } else free();
      if (!("resizing" in node.dataset)) return;
      delete node.dataset.resizing;
      node.dispatchEvent(new Event("settled", { bubbles: true }));
    };
    const nested = () => pane.querySelector("[data-resizing]") !== null;
    const rest = () => {
      if (waiting && !nested()) settle(pane.offsetHeight);
    };
    const follow = (height: number) => {
      cancelAnimationFrame(frame);
      frame = 0;
      node.style.height = "";
      node.style.minHeight = "";
      shown.current = height;
      delete node.dataset.resizing;
      waiting = true;
    };
    const glide = (to: number) => {
      if (frame && Math.abs(to - target) < 1) return;
      if (nested()) return follow(to);
      const from = shown.current;
      const top = outer?.scrollTop ?? 0;
      end = top;
      if (still || from === null || node.closest('[inert],[aria-hidden="true"]')) return settle(to);
      if (!held.current && (Math.abs(from - to) < 1 || (steady && to > from))) return settle(to);
      cancelAnimationFrame(frame);
      forget();
      node.style.height = `${from}px`;
      node.style.minHeight = "";
      if (outer && body instanceof HTMLElement && page && (to < from || held.current)) {
        const bottom = page.getBoundingClientRect().bottom - outer.getBoundingClientRect().top + top + Number.parseFloat(getComputedStyle(body).paddingBottom);
        end = Math.max(0, Math.min(top, bottom - (steady ? 0 : from - to) - outer.clientHeight));
        if (top > end) {
          body.style.minHeight = `calc(100% + ${top}px)`;
          held.current = body;
          if (outer.scrollTop !== top) outer.scrollTop = top;
          listen(true);
        }
      }
      if (steady && top <= end) return settle(to);
      const limit = outer ? outer.getBoundingClientRect().bottom - node.getBoundingClientRect().top + 16 : Infinity;
      const start = Math.min(from, Math.max(limit, to));
      const finish = Math.min(to, Math.max(limit, from));
      if (start === finish && top === end) return settle(to);
      steer = true;
      target = to;
      node.dataset.resizing = "";
      const ease = cubicBezier(0.5, 0, 0.1, 1);
      const span = duration.slow * 1000 + Math.min(280, Math.max(Math.abs(finish - start), top - end) / 6);
      let begin: number | undefined;
      const tick = (now: number) => {
        begin ??= now;
        const time = Math.min(1, (now - begin) / span);
        const progress = ease(time);
        stir();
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
    pane.addEventListener("settled", rest);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      forget();
      pane.removeEventListener("settled", rest);
      if (shown.current !== null) node.style.height = `${shown.current}px`;
      delete node.dataset.resizing;
    };
  }, [content, key, still, scroller, steady]);

  return box;
}
