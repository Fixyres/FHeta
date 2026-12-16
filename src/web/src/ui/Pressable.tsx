import { type ComponentProps, type PointerEvent, useRef } from "react";
import { cn } from "@/lib/cn";
import { duration, easing, press, prefersReduced } from "@/lib/motion";

type Props = ComponentProps<"button">;

function usePress<T extends HTMLElement>(disabled?: boolean) {
  const running = useRef<Animation | null>(null);
  const start = (event: PointerEvent<T>) => {
    if (disabled || !event.isPrimary || event.button > 0) return;
    const current = running.current;
    if (current) {
      if (current.playbackRate < 0) current.reverse();
      return;
    }
    const animation = event.currentTarget.animate([{ scale: "1" }, { scale: String(press.scale) }], {
      duration: prefersReduced() ? 0 : duration.fast * 1000,
      easing,
      fill: "forwards",
    });
    running.current = animation;
  };
  const release = () => {
    const animation = running.current;
    if (!animation || animation.playbackRate < 0) return;
    animation.onfinish = () => {
      if (animation.playbackRate >= 0) return;
      animation.cancel();
      if (running.current === animation) running.current = null;
    };
    animation.reverse();
  };
  return { start, release };
}

export function Pressable({ className, type = "button", disabled, onPointerDown, onPointerUp, onPointerCancel, onPointerLeave, ...props }: Props) {
  const { start, release } = usePress<HTMLButtonElement>(disabled);
  return (
    <button
      type={type}
      disabled={disabled}
      onPointerDown={(event) => {
        start(event);
        onPointerDown?.(event);
      }}
      onPointerUp={(event) => {
        release();
        onPointerUp?.(event);
      }}
      onPointerCancel={(event) => {
        release();
        onPointerCancel?.(event);
      }}
      onPointerLeave={(event) => {
        release();
        onPointerLeave?.(event);
      }}
      className={cn("touch-manipulation select-none disabled:opacity-50", className)}
      {...props}
    />
  );
}
