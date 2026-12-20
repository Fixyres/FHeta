import { type ComponentProps, type KeyboardEvent, type PointerEvent, useRef } from "react";
import { cn } from "@/lib/cn";
import { duration, easing, press, prefersReduced } from "@/lib/motion";

type Props = ComponentProps<"button"> & { flat?: boolean };

function usePress<T extends HTMLElement>(disabled?: boolean) {
  const running = useRef<Animation | null>(null);
  const pressed = useRef(false);
  const glide = (target: T, scale: number) => {
    const from = getComputedStyle(target).scale;
    running.current?.cancel();
    const animation = target.animate([{ scale: from === "none" ? "1" : from }, { scale: String(scale) }], {
      duration: prefersReduced() ? 0 : duration.fast * 1000,
      easing,
      fill: "forwards",
    });
    running.current = animation;
    if (scale !== 1) return;
    animation.onfinish = () => {
      if (running.current !== animation) return;
      animation.cancel();
      running.current = null;
    };
  };
  const begin = (target: T) => {
    if (disabled || pressed.current) return;
    pressed.current = true;
    glide(target, press.scale);
  };
  const release = (target: T) => {
    if (!pressed.current) return;
    pressed.current = false;
    if (running.current) glide(target, 1);
  };
  const start = (event: PointerEvent<T>) => {
    if (event.isPrimary && event.button <= 0) begin(event.currentTarget);
  };
  const key = (event: KeyboardEvent<T>) => {
    if (!event.repeat && (event.key === "Enter" || event.key === " ")) begin(event.currentTarget);
  };
  return { start, key, release };
}

export function Pressable({ className, type = "button", disabled, flat, onPointerDown, onPointerUp, onPointerCancel, onPointerLeave, onKeyDown, onKeyUp, onBlur, ...props }: Props) {
  const { start, key, release } = usePress<HTMLButtonElement>(disabled || flat);
  return (
    <button
      type={type}
      disabled={disabled}
      onPointerDown={(event) => {
        start(event);
        onPointerDown?.(event);
      }}
      onPointerUp={(event) => {
        release(event.currentTarget);
        onPointerUp?.(event);
      }}
      onPointerCancel={(event) => {
        release(event.currentTarget);
        onPointerCancel?.(event);
      }}
      onPointerLeave={(event) => {
        release(event.currentTarget);
        onPointerLeave?.(event);
      }}
      onKeyDown={(event) => {
        key(event);
        onKeyDown?.(event);
      }}
      onKeyUp={(event) => {
        release(event.currentTarget);
        onKeyUp?.(event);
      }}
      onBlur={(event) => {
        release(event.currentTarget);
        onBlur?.(event);
      }}
      className={cn("touch-manipulation select-none disabled:opacity-50", className)}
      {...props}
    />
  );
}
