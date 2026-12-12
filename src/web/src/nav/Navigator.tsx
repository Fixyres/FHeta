import { AnimatePresence, motion } from "motion/react";
import { type ReactNode, useDeferredValue, useEffect, useMemo, useState } from "react";
import { duration, tween, useSlide } from "@/lib/motion";
import { LayerContext } from "@/nav/layer";
import { cn } from "@/lib/cn";
import { type Tab, tabs } from "@/nav/routes";
import { RootView, RouteView } from "@/nav/screens";
import { useNav } from "@/nav/store";

type LayerProps = { tab: Tab; root: boolean; covered: boolean; children: ReactNode };

function Layer({ tab, root, covered, children }: LayerProps) {
  const slide = useSlide<HTMLDivElement>(covered ? "translateX(-24%)" : "none", root ? {} : { from: "translateX(100%)" });
  const layer = useMemo(() => ({ tab, root }), [tab, root]);
  const [buried, setBuried] = useState(false);
  useEffect(() => {
    if (!covered) return;
    const timer = setTimeout(() => setBuried(true), duration.slow * 2000);
    return () => {
      clearTimeout(timer);
      setBuried(false);
    };
  }, [covered]);
  return (
    <div ref={slide} inert={covered} className={cn("absolute inset-0 overflow-hidden bg-bg light:shadow-[0_0_32px_rgb(0_0_0/0.12)]", covered && buried && "invisible")}>
      <LayerContext value={layer}>{children}</LayerContext>
      <motion.div
        initial={false}
        animate={{ opacity: covered ? 1 : 0 }}
        transition={tween(duration.slow)}
        className="pointer-events-none absolute inset-0 z-20 bg-scrim/40"
      />
    </div>
  );
}

function Root({ tab, active }: { tab: Tab; active: boolean }) {
  const [eager] = useState(active);
  const ready = useDeferredValue(true, eager);
  return ready && <RootView tab={tab} />;
}

export function Navigator() {
  const { tab: current, stacks, seen } = useNav();
  return (
    <>
      {tabs
        .filter((tab) => seen.includes(tab))
        .map((tab) => {
          const active = tab === current;
          const stack = stacks[tab];
          return (
            <div key={tab} inert={!active} className={cn("absolute inset-0", !active && "invisible")}>
              <Layer tab={tab} root covered={stack.length > 0}>
                <Root tab={tab} active={active} />
              </Layer>
              <AnimatePresence initial={false}>
                {stack.map((entry, index) => (
                  <Layer key={entry.key} tab={tab} root={false} covered={index < stack.length - 1}>
                    <RouteView route={entry.route} />
                  </Layer>
                ))}
              </AnimatePresence>
            </div>
          );
        })}
    </>
  );
}
