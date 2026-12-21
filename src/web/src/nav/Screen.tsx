import { motion, useScroll, useTransform } from "motion/react";
import { type ReactNode, useContext, useLayoutEffect, useRef } from "react";
import { cn } from "@/lib/cn";
import { nav } from "@/nav/store";
import { LayerContext, ScrollContext } from "@/nav/layer";

type Props = { children?: ReactNode; title?: string; className?: string; footer?: ReactNode; scrollKey?: string; locked?: boolean };

export function Screen({ children, title, className, footer, scrollKey, locked }: Props) {
  const { tab, root } = useContext(LayerContext);
  const scroller = useRef<HTMLDivElement>(null);
  const { scrollY } = useScroll({ container: scroller });
  const fade = useTransform(scrollY, [0, 12], [0, 1]);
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
          {title && <h1 className="mb-4 text-large font-bold tracking-tight text-balance wrap-break-word">{title}</h1>}
          {children}
        </div>
      </div>
      <motion.div
        style={{ opacity: fade }}
        className="pointer-events-none absolute inset-x-0 top-0 z-10 h-[calc(var(--safe-top)+24px)] bg-linear-to-b from-bg from-50% to-transparent"
      />
      {root && (
        <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-[calc(var(--floor)+40px)] bg-linear-to-t from-bg/80 to-transparent" />
      )}
      {footer}
    </ScrollContext>
  );
}
