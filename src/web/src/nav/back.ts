import { useEffect, useRef, useSyncExternalStore } from "react";
import { tg } from "@/lib/telegram";
import { nav, useNav } from "@/nav/store";

const overlays: { current: () => void }[] = [];
const listeners = new Set<() => void>();

function changed() {
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useOverlay(open: boolean, close: () => void) {
  const handler = useRef(close);
  handler.current = close;
  useEffect(() => {
    if (!open) return;
    overlays.push(handler);
    changed();
    return () => {
      overlays.splice(overlays.indexOf(handler), 1);
      changed();
    };
  }, [open]);
}

function back() {
  const top = overlays.at(-1);
  if (top) top.current();
  else nav.pop();
}

export function useBackButton() {
  const { tab, stacks } = useNav();
  const overlayCount = useSyncExternalStore(subscribe, () => overlays.length);
  const visible = overlayCount > 0 || stacks[tab].length > 0;
  useEffect(() => {
    const escape = (event: KeyboardEvent) => event.key === "Escape" && back();
    tg.BackButton.onClick(back);
    window.addEventListener("keydown", escape);
    return () => {
      tg.BackButton.offClick(back);
      window.removeEventListener("keydown", escape);
    };
  }, []);
  useEffect(() => {
    if (visible) tg.BackButton.show();
    else tg.BackButton.hide();
  }, [visible]);
}
