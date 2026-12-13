import { ChartNoAxesColumn, Layers, type LucideIcon, Search } from "lucide-react";
import { motion } from "motion/react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { duration, press, tween, useSlide } from "@/lib/motion";
import { haptic } from "@/lib/telegram";
import type { Tab } from "@/nav/routes";
import { nav, useNav } from "@/nav/store";
import { Glass } from "@/ui/Glass";
import { Knob } from "@/ui/Knob";

const items: { tab: Tab; icon: LucideIcon; label: "search" | "collections" | "cabinet" }[] = [
  { tab: "modules", icon: Search, label: "search" },
  { tab: "collections", icon: Layers, label: "collections" },
  { tab: "cabinet", icon: ChartNoAxesColumn, label: "cabinet" },
];

export function TabBar() {
  const { s } = useI18n();
  const { tab, stacks } = useNav();
  const hidden = stacks[tab].length > 0;
  const slide = useSlide<HTMLElement>(hidden ? "translateY(160px)" : "none");
  return (
    <nav
      ref={slide}
      className={cn("fixed inset-x-0 bottom-[var(--floor)] z-30 flex justify-center px-4", hidden && "pointer-events-none")}
    >
      <Glass className="h-16 w-full max-w-90 rounded-3xl">
        <div className="relative grid h-full grid-cols-3 p-1">
          <Knob index={items.findIndex((item) => item.tab === tab)} selector=":scope > button" className="rounded-2xl bg-surface-2 surface-ring" />
          {items.map(({ tab: item, icon: Icon, label }) => {
            const active = item === tab;
            return (
              <motion.button
                key={item}
                type="button"
                whileTap={press}
                transition={tween(duration.fast)}
                aria-current={active ? "page" : undefined}
                onClick={() => {
                  haptic("light");
                  nav.tab(item);
                }}
                className={cn(
                  "relative flex min-w-0 touch-manipulation flex-col items-center justify-center gap-1 rounded-2xl px-1 transition-colors duration-200",
                  active ? "text-fg" : "text-fg-2",
                )}
              >
                <Icon size={22} strokeWidth={active ? 2 : 1.75} aria-hidden className="relative" />
                <span className="relative max-w-full truncate text-caption font-medium">{s.common[label]}</span>
              </motion.button>
            );
          })}
        </div>
      </Glass>
    </nav>
  );
}
