import type { CSSProperties, ReactNode, Ref } from "react";
import { duration, easing } from "@/lib/motion";

type Props = { active: boolean; offset: number; instant?: boolean; className?: string; style?: CSSProperties; children: ReactNode; ref?: Ref<HTMLDivElement> };

export function Slide({ active, offset, instant, className, style, children, ref }: Props) {
  return (
    <div
      ref={ref}
      aria-hidden={!active}
      data-veil
      style={{
        ...style,
        transform: active ? "none" : `translate3d(${offset}px, 0, 0)`,
        opacity: active ? 1 : 0,
        clipPath: active ? "inset(0 0 0 0)" : "inset(0 0 100% 0)",
        pointerEvents: active ? undefined : "none",
        transitionProperty: "opacity, transform, clip-path",
        transitionDuration: instant ? "0s" : `${duration.slow}s, ${duration.slow}s, 0s`,
        transitionDelay: active || instant ? "0s" : `0s, 0s, ${duration.slow}s`,
        transitionTimingFunction: `ease-in-out, ${easing}, linear`,
      }}
      className={className}
    >
      {children}
    </div>
  );
}
