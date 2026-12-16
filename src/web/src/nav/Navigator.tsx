import { AnimatePresence, motion } from "motion/react";
import { type ReactNode, startTransition, useEffect, useLayoutEffect, useMemo, useState } from "react";
import { duration, tween, useSlide } from "@/lib/motion";
import { ForegroundContext, LayerContext } from "@/nav/layer";
import { cn } from "@/lib/cn";
import { type Tab, tabs } from "@/nav/routes";
import { RootView, RouteView } from "@/nav/screens";
import { currentGhosts, currentPreview, nav, subscribePreview, useNav } from "@/nav/store";

type LayerProps = { tab: Tab; root: boolean; covered: boolean; preview?: number; children: ReactNode };

function Layer({ tab, root, covered, preview, children }: LayerProps) {
  const slide = useSlide<HTMLDivElement>(preview !== undefined ? "translateX(100%)" : covered ? "translateX(-24%)" : "none", root ? {} : { from: "translateX(100%)" });
  useLayoutEffect(() => {
    if (preview === undefined) return;
    const frame = requestAnimationFrame(() => nav.ready(preview));
    return () => cancelAnimationFrame(frame);
  }, [preview]);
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
    <div
      ref={slide}
      aria-hidden={preview !== undefined || covered || undefined}
      data-veil
      style={covered && buried ? { clipPath: "inset(0 0 100% 0)" } : undefined}
      className={cn("absolute inset-0 overflow-hidden bg-bg", preview === undefined && "light:shadow-[0_0_32px_rgb(0_0_0/0.12)]")}
    >
      <ForegroundContext value={preview === undefined}>
        <LayerContext value={layer}>{children}</LayerContext>
      </ForegroundContext>
      <motion.div
        initial={false}
        animate={{ opacity: covered ? 1 : 0 }}
        transition={tween(duration.slow)}
        className="pointer-events-none absolute inset-0 z-20 bg-scrim/40"
      />
    </div>
  );
}

export function Navigator() {
  const live = useNav();
  const [state, setState] = useState(live);
  useLayoutEffect(() => {
    if (live !== state) startTransition(() => setState(live));
  }, [live, state]);
  const { tab: current, stacks, seen } = state;
  const [preview, setPreview] = useState(currentPreview);
  const [ghosts, setGhosts] = useState(currentGhosts);
  useEffect(
    () =>
      subscribePreview(() => {
        const next = currentPreview();
        const haunting = currentGhosts();
        startTransition(() => {
          setPreview(next);
          setGhosts(haunting);
        });
      }),
    [],
  );
  return useMemo(
    () => (
      <>
        {tabs
          .filter((tab) => seen.includes(tab))
          .map((tab) => {
            const active = tab === current;
            const stack = stacks[tab];
            const ahead = preview && preview.tab === tab && !stack.some((entry) => entry.key === preview.entry.key) ? preview.entry : null;
            const waiting = ghosts.filter((ghost) => ghost.tab === tab && ghost.entry !== ahead && !stack.some((entry) => entry.key === ghost.entry.key)).map((ghost) => ghost.entry);
            const offstage = [...(ahead ? [ahead] : []), ...waiting];
            return (
              <div key={tab} aria-hidden={!active || undefined} data-veil style={active ? undefined : { clipPath: "inset(0 0 100% 0)" }} className="absolute inset-0 overflow-hidden">
                <Layer tab={tab} root covered={stack.length > 0}>
                  <RootView tab={tab} />
                </Layer>
                <AnimatePresence initial={false}>
                  {[...stack, ...offstage].map((entry, index) => (
                    <Layer
                      key={entry.key}
                      tab={tab}
                      root={false}
                      covered={index < stack.length - 1}
                      preview={offstage.includes(entry) ? entry.key : undefined}
                    >
                      <RouteView route={entry.route} />
                    </Layer>
                  ))}
                </AnimatePresence>
              </div>
            );
          })}
      </>
    ),
    [current, stacks, seen, preview, ghosts],
  );
}
