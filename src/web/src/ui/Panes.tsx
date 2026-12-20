import { useReducedMotion } from "motion/react";
import { type ReactNode, useLayoutEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { useSettled } from "@/lib/idle";
import { duration, eased } from "@/lib/motion";
import { useScroller } from "@/nav/layer";
import { Slide } from "@/ui/Slide";

type Props<T extends string> = { order: T[]; animateResize?: boolean; view: { pane: T; previous: T; visited: T[] }; content: Record<T, ReactNode>; className?: string };

export function Panes<T extends string>({ order, view, content, className, animateResize }: Props<T>) {
  const box = useRef<HTMLDivElement>(null);
  const panes = useRef(new Map<T, HTMLDivElement>());
  const shown = useRef(0);
  const scroller = useScroller();
  const still = useReducedMotion();
  const settled = useSettled();

  useLayoutEffect(() => {
    const node = box.current;
    const pane = panes.current.get(view.pane);
    const outer = scroller.current;
    if (!node || !pane) return;
    if (shown.current && !still) node.style.height = `${shown.current}px`;
    let frame = 0;
    let target = -1;
    let steer = true;
    const release = () => {
      steer = false;
    };
    const settle = (height: number) => {
      cancelAnimationFrame(frame);
      frame = 0;
      target = -1;
      node.style.height = "";
      shown.current = height;
    };
    const glide = (to: number) => {
      if (frame && Math.abs(to - target) < 1) return;
      const from = shown.current;
      cancelAnimationFrame(frame);
      if (!from || Math.abs(from - to) < 1 || still) return settle(to);
      target = to;
      node.style.height = `${from}px`;
      const top = outer?.scrollTop ?? 0;
      const end = outer && to < from ? Math.max(0, Math.min(top, outer.scrollHeight - outer.clientHeight - (from - to))) : top;
      const begin = performance.now();
      const span = duration.slow * 1000;
      const tick = (now: number) => {
        const time = Math.min(1, Math.max(0, now - begin) / span);
        const progress = eased(time);
        const height = from + (to - from) * progress;
        shown.current = height;
        if (outer && steer && end < top) outer.scrollTop = top + (end - top) * progress;
        node.style.height = `${height}px`;
        if (time < 1) frame = requestAnimationFrame(tick);
        else settle(to);
      };
      frame = requestAnimationFrame(tick);
    };
    glide(pane.offsetHeight);
    const observer = new ResizeObserver(([entry]) => {
      const to = entry?.borderBoxSize[0]?.blockSize ?? pane.offsetHeight;
      if (frame || (animateResize && Math.abs(shown.current - to) >= 80)) glide(to);
      else shown.current = to;
    });
    observer.observe(pane);
    outer?.addEventListener("touchstart", release, { passive: true });
    outer?.addEventListener("wheel", release, { passive: true });
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      outer?.removeEventListener("touchstart", release);
      outer?.removeEventListener("wheel", release);
    };
  }, [view.pane, still, scroller, animateResize]);

  const place = (pane: T) => order.indexOf(pane);
  const side = (pane: T, from: T) => Math.sign(place(pane) - place(from)) * 24;

  return (
    <div ref={box} className={cn("relative overflow-clip [overflow-anchor:none]", className)}>
      {view.visited.map((item) => {
        const active = item === view.pane;
        return (
          <Slide
            key={item}
            ref={(element) => {
              if (element) panes.current.set(item, element);
              return () => {
                panes.current.delete(item);
              };
            }}
            active={active}
            offset={side(item, active ? view.previous : view.pane)}
            instant={item !== view.pane && item !== view.previous}
            style={{ contentVisibility: settled || item === view.pane || item === view.previous ? "visible" : "hidden" }}
            className={cn("min-w-0", active ? "relative" : "absolute inset-x-0 top-0")}
          >
            {content[item]}
          </Slide>
        );
      })}
    </div>
  );
}
