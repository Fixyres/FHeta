import { type ReactNode, useEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { useScroller } from "@/nav/layer";
import { Slide } from "@/ui/Slide";
import { usePanelHeight } from "@/ui/usePanelHeight";

type Props<T extends string> = { order: T[]; view: { pane: T; previous: T; visited: T[] }; content: Record<T, ReactNode>; className?: string };

export function Panes<T extends string>({ order, view, content, className }: Props<T>) {
  const pane = useRef<HTMLDivElement>(null);
  const box = usePanelHeight(pane, view.pane, useScroller());

  useEffect(() => {
    box.current?.querySelector<HTMLElement>(':scope > [aria-hidden="true"] :focus')?.blur();
  }, [box, view.pane]);

  const place = (pane: T) => order.indexOf(pane);
  const side = (pane: T, from: T) => Math.sign(place(pane) - place(from)) * 24;

  return (
    <div ref={box} className={cn("relative overflow-clip [overflow-anchor:none]", className)}>
      {view.visited.map((item) => {
        const active = item === view.pane;
        return (
          <Slide
            key={item}
            ref={active ? pane : undefined}
            active={active}
            offset={side(item, active ? view.previous : view.pane)}
            instant={item !== view.pane && item !== view.previous}
            className={cn("min-w-0", active ? "relative" : "absolute inset-x-0 top-0")}
          >
            {content[item]}
          </Slide>
        );
      })}
    </div>
  );
}
