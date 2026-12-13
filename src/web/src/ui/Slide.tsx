import type { CSSProperties, ReactNode, Ref } from "react";
import { cn } from "@/lib/cn";
import { duration, easing } from "@/lib/motion";

type Props = { active: boolean; offset: number; instant?: boolean; className?: string; style?: CSSProperties; children: ReactNode; ref?: Ref<HTMLDivElement> };

export function Slide({ active, offset, instant, className, style, children, ref }: Props) {
  return (
    <div
      ref={ref}
      inert={!active}
      aria-hidden={!active}
      style={{
        ...style,
        transform: active ? "none" : `translate3d(${offset}px, 0, 0)`,
        transitionDuration: instant ? "0ms" : `${duration.slow}s`,
        transitionTimingFunction: easing,
      }}
      className={cn("transition-[opacity,transform,visibility] motion-reduce:transition-none", active ? "visible opacity-100" : "invisible opacity-0", className)}
    >
      {children}
    </div>
  );
}
