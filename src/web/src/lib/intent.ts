import type { PointerEvent } from "react";

export function intent(run: () => void, delay = 90, cancel?: () => void) {
  let timer = 0;
  let x = 0;
  let y = 0;
  let started = false;
  const stop = () => {
    clearTimeout(timer);
    timer = 0;
    if (started) cancel?.();
    started = false;
  };
  return {
    onPointerDown: (event: PointerEvent) => {
      stop();
      x = event.clientX;
      y = event.clientY;
      const go = () => {
        timer = 0;
        started = true;
        run();
      };
      if (event.pointerType === "mouse") return go();
      timer = window.setTimeout(go, delay);
    },
    onPointerMove: (event: PointerEvent) => {
      if ((timer || started) && Math.hypot(event.clientX - x, event.clientY - y) > 8) stop();
    },
    onPointerCancel: stop,
    onPointerUp: () => {
      clearTimeout(timer);
      timer = 0;
      started = false;
    },
  };
}
