import { tg } from "@/lib/telegram";

export function keepGlass() {
  const root = document.documentElement;
  let frame = 0;
  let later = 0;
  const kick = () => {
    if (document.visibilityState === "hidden") return;
    cancelAnimationFrame(frame);
    root.toggleAttribute("data-glass", true);
    frame = requestAnimationFrame(() => {
      frame = requestAnimationFrame(() => root.removeAttribute("data-glass"));
    });
  };
  const refresh = () => {
    kick();
    clearTimeout(later);
    later = window.setTimeout(kick, 600);
  };
  document.addEventListener("visibilitychange", refresh);
  window.addEventListener("pageshow", refresh);
  window.addEventListener("focus", refresh);
  tg.onEvent("activated", refresh);
  tg.onEvent("viewportChanged", (event) => event.isStateStable && refresh());
}
