import { AnimatePresence, motion, PresenceContext } from "motion/react";
import { type ReactNode, startTransition, useDeferredValue, useEffect, useLayoutEffect, useMemo, useState } from "react";
import { whenCalm } from "@/lib/idle";
import { duration, tween, useSlide } from "@/lib/motion";
import { ForegroundContext, LayerContext } from "@/nav/layer";
import { createPrerender } from "@/nav/prerender";
import { cn } from "@/lib/cn";
import { type Tab, tabs } from "@/nav/routes";
import { RootView, RouteView } from "@/nav/screens";
import { currentGhosts, currentPreview, nav, subscribePreview, useNav } from "@/nav/store";

type LayerProps = { previews: ReturnType<typeof createPrerender>; tab: Tab; root: boolean; covered: boolean; preview?: number; children: ReactNode };

function Layer({ previews, tab, root, covered, preview, children }: LayerProps) {
  const slide = useSlide<HTMLDivElement>(preview !== undefined ? "translateX(100%)" : covered ? "translateX(-24%)" : "none", root ? {} : { from: "translateX(100%)", retire: whenCalm });
  useLayoutEffect(() => {
    if (preview === undefined) return;
    const frame = requestAnimationFrame(() => nav.ready(preview));
    return () => cancelAnimationFrame(frame);
  }, [preview]);
  const layer = useMemo(() => ({ tab, root, previews }), [tab, root, previews]);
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
      className={cn("absolute inset-0 overflow-hidden bg-bg contain-strict", preview === undefined && "light:shadow-[0_0_32px_rgb(0_0_0/0.12)]")}
    >
      <PresenceContext value={null}>
        <ForegroundContext value={preview === undefined}>
          <LayerContext value={layer}>{children}</LayerContext>
        </ForegroundContext>
        <motion.div
          initial={false}
          animate={{ opacity: covered ? 1 : 0 }}
          transition={tween(duration.slow)}
          className="pointer-events-none absolute inset-0 z-20 bg-scrim/40"
        />
      </PresenceContext>
    </div>
  );
}

export function Navigator() {
  const [previews] = useState(createPrerender);
  const live = useNav();
  const state = useDeferredValue(live);
  const { stacks, seen } = state;
  const current = seen.includes(live.tab) ? live.tab : state.tab;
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
  useEffect(() => {
    document.querySelector<HTMLElement>('[data-tab][aria-hidden="true"] :focus')?.blur();
  }, [current]);
  const layers = useMemo(
    () => tabs.filter((tab) => seen.includes(tab)).map((tab) => {
      const stack = stacks[tab];
      const ahead = preview && preview.tab === tab && !stack.some((entry) => entry.key === preview.entry.key) ? preview.entry : null;
      const waiting = ghosts.filter((ghost) => ghost.tab === tab && ghost.entry !== ahead && !stack.some((entry) => entry.key === ghost.entry.key)).map((ghost) => ghost.entry);
      const offstage = [...(ahead ? [ahead] : []), ...waiting];
      const content = (
        <>
          <Layer previews={previews} tab={tab} root covered={stack.length > 0}>
            <RootView tab={tab} />
          </Layer>
          <AnimatePresence initial={false}>
            {[...stack, ...offstage].map((entry, index) => (
              <Layer
                previews={previews}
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
        </>
      );
      return { tab, content };
    }),
    [stacks, seen, preview, ghosts, previews],
  );

  return layers.map(({ tab, content }) => (
    <div
      key={tab}
      data-tab
      aria-hidden={tab !== current}
      data-veil
      className="absolute inset-0 overflow-hidden contain-strict aria-hidden:[clip-path:inset(0_0_100%_0)]"
    >
      {content}
    </div>
  ));
}
