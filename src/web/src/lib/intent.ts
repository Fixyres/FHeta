import type { PointerEvent } from "react";

export function intent(run: () => void, delay = 90) {
  let timer = 0;
  let x = 0;
  let y = 0;
  const stop = () => {
    clearTimeout(timer);
    timer = 0;
  };
  return {
    onPointerDown: (event: PointerEvent) => {
      stop();
      x = event.clientX;
      y = event.clientY;
      if (event.pointerType === "mouse") return run();
      timer = window.setTimeout(() => {
        timer = 0;
        run();
      }, delay);
    },
    onPointerMove: (event: PointerEvent) => {
      if (timer && Math.hypot(event.clientX - x, event.clientY - y) > 8) stop();
    },
    onPointerCancel: stop,
  };
}
