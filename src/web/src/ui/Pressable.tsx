import { type ComponentProps, type KeyboardEvent, type PointerEvent, useRef } from "react";
import { cn } from "@/lib/cn";
import { duration, easing, press, prefersReduced } from "@/lib/motion";

type Props = ComponentProps<"button">;

function usePress<T extends HTMLElement>(disabled?: boolean) {
  const running = useRef<Animation | null>(null);
  const pressed = useRef(false);
  const begin = (target: T) => {
    if (disabled || pressed.current) return;
    pressed.current = true;
    const current = running.current;
    if (current) {
      current.playbackRate = 1;
      current.play();
      return;
    }
    const animation = target.animate([{ scale: "1" }, { scale: String(press.scale) }], {
      duration: prefersReduced() ? 0 : duration.fast * 1000,
      easing,
      fill: "forwards",
    });
    animation.onfinish = () => {
      if (pressed.current || running.current !== animation) return;
      animation.cancel();
      running.current = null;
    };
    running.current = animation;
  };
  const release = () => {
    if (!pressed.current) return;
    pressed.current = false;
    const animation = running.current;
    if (!animation) return;
    if (Number(animation.currentTime ?? 0) <= 0) {
      animation.cancel();
      running.current = null;
      return;
    }
    animation.playbackRate = -1;
    animation.play();
  };
  const start = (event: PointerEvent<T>) => {
    if (event.isPrimary && event.button <= 0) begin(event.currentTarget);
  };
  const key = (event: KeyboardEvent<T>) => {
    if (!event.repeat && (event.key === "Enter" || event.key === " ")) begin(event.currentTarget);
  };
  return { start, key, release };
}

export function Pressable({ className, type = "button", disabled, onPointerDown, onPointerUp, onPointerCancel, onPointerLeave, onKeyDown, onKeyUp, onBlur, ...props }: Props) {
  const { start, key, release } = usePress<HTMLButtonElement>(disabled);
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
      onKeyDown={(event) => {
        key(event);
        onKeyDown?.(event);
      }}
      onKeyUp={(event) => {
        release();
        onKeyUp?.(event);
      }}
      onBlur={(event) => {
        release();
        onBlur?.(event);
      }}
      className={cn("touch-manipulation select-none disabled:opacity-50", className)}
      {...props}
    />
  );
}
