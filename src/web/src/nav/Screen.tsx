import { type ReactNode, useContext, useLayoutEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { nav } from "@/nav/store";
import { LayerContext, ScrollContext } from "@/nav/layer";
import { usePanelHeight } from "@/ui/usePanelHeight";

type Props = { children?: ReactNode; title?: string; className?: string; footer?: ReactNode; scrollKey?: string; locked?: boolean };

export function Screen({ children, title, className, footer, scrollKey, locked }: Props) {
  const { tab, root } = useContext(LayerContext);
  const scroller = useRef<HTMLDivElement>(null);
  const page = useRef<HTMLDivElement>(null);
  const shade = useRef<HTMLDivElement>(null);
  const box = usePanelHeight(page, undefined, scroller, true);
  useLayoutEffect(() => {
    const node = scroller.current;
    if (!node) return;
    let last = -1;
    const fade = () => {
      const next = Math.max(0, Math.min(1, node.scrollTop / 12));
      if (next === last || !shade.current) return;
      last = next;
      shade.current.style.opacity = String(next);
    };
    node.addEventListener("scroll", fade, { passive: true });
    return () => node.removeEventListener("scroll", fade);
  }, []);
  useLayoutEffect(() => {
    if (!root) return;
    nav.scroller(tab, locked ? null : scroller.current);
    return () => nav.scroller(tab, null);
  }, [root, tab, locked]);
  useLayoutEffect(() => {
    if (scrollKey !== undefined && scroller.current) scroller.current.scrollTop = 0;
  }, [scrollKey]);
  return (
    <ScrollContext value={scroller}>
      <div
        ref={scroller}
        className={cn("no-scrollbar absolute inset-0 overflow-x-hidden overscroll-contain", locked ? "overflow-y-hidden" : "overflow-y-auto")}
      >
        <div
          className={cn(
            "mx-auto w-full max-w-180 px-4 pt-(--head) pb-[calc(var(--foot)+var(--air,0px))] [--head:calc(var(--safe-top)+12px)]",
            root ? "[--air:24px] [--foot:calc(var(--floor)+var(--dock))]" : "[--foot:calc(var(--floor)+16px)]",
            className,
          )}
        >
          <div ref={box}>
            <div ref={page} data-page className="flow-root">
              {title && <h1 className="mb-4 text-large font-bold tracking-tight text-balance wrap-break-word">{title}</h1>}
              {children}
            </div>
          </div>
        </div>
      </div>
      <div
        ref={shade}
        style={{ opacity: 0 }}
        className="pointer-events-none absolute inset-x-0 top-0 z-10 h-[calc(var(--safe-top)+24px)] bg-linear-to-b from-bg from-50% to-transparent"
      />
      {root && (
        <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-[calc(var(--floor)+40px)] bg-linear-to-t from-bg/80 to-transparent" />
      )}
      {footer}
    </ScrollContext>
  );
}
