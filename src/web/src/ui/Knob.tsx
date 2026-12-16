import { useLayoutEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { duration, easing } from "@/lib/motion";

type Props = { index: number; selector: string; className?: string; deps?: unknown[] };

export function Knob({ index, selector, className, deps = [] }: Props) {
  const knob = useRef<HTMLSpanElement>(null);
  const placed = useRef(false);
  const place = useRef((_animate: boolean) => {});
  place.current = (animate) => {
    const mark = knob.current;
    const node = mark?.parentElement;
    if (!node || !mark) return;
    const target = node.querySelectorAll<HTMLElement>(selector)[index];
    if (!animate) mark.style.transitionProperty = "none";
    mark.style.opacity = target ? "1" : "0";
    if (target) {
      mark.style.width = `${target.offsetWidth}px`;
      mark.style.height = `${target.offsetHeight}px`;
      mark.style.transform = `translate3d(${target.offsetLeft}px, ${target.offsetTop}px, 0)`;
    }
    if (!animate) {
      void mark.offsetWidth;
      mark.style.transitionProperty = "";
    }
  };

  useLayoutEffect(() => {
    if (placed.current) place.current(true);
  }, [index, ...deps]);

  useLayoutEffect(() => {
    const node = knob.current?.parentElement;
    if (!node) return;
    let size = "";
    const observer = new ResizeObserver(([entry]) => {
      const box = entry?.borderBoxSize[0];
      const next = box ? `${box.inlineSize}x${box.blockSize}` : `${node.offsetWidth}x${node.offsetHeight}`;
      if (next === size) return;
      size = next;
      place.current(false);
      placed.current = true;
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
      placed.current = false;
    };
  }, []);

  return (
    <span
      ref={knob}
      aria-hidden
      style={{ transitionDuration: `${duration.slow}s`, transitionTimingFunction: easing }}
      className={cn("pointer-events-none absolute top-0 left-0 transition-[transform,width,height] will-change-transform motion-reduce:transition-none", className)}
    />
  );
}
