import type { CSSProperties, ReactNode } from "react";
import { cn } from "@/lib/cn";

export function Slide({ active, offset, instant, className, style, children }: { active: boolean; offset: number; instant?: boolean; className?: string; style?: CSSProperties; children: ReactNode }) {
  return (
    <div
      inert={!active}
      aria-hidden={!active}
      style={{
        ...style,
        transform: active ? "none" : `translate3d(${offset}px, 0, 0)`,
        transitionDuration: instant ? "0ms" : "360ms",
        transitionTimingFunction: "cubic-bezier(0.22, 1, 0.36, 1)",
      }}
      className={cn("transition-[opacity,transform,visibility] will-change-[opacity,transform]", active ? "visible opacity-100" : "invisible opacity-0", className)}
    >
      {children}
    </div>
  );
}
