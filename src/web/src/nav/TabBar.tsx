import { ChartNoAxesColumn, type LucideIcon, Search, ShieldCheck } from "lucide-react";
import { useEffect } from "react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { duration, easing, useSlide } from "@/lib/motion";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import type { Tab } from "@/nav/routes";
import { nav, useNav } from "@/nav/store";
import { Glass } from "@/ui/Glass";
import { Pressable } from "@/ui/Pressable";

export function TabBar() {
  const { s } = useI18n();
  const { tab, stacks } = useNav();
  const admin = useMe((me) => me.admin).data;
  const hidden = stacks[tab].length > 0;
  const slide = useSlide<HTMLElement>(hidden ? "translateY(160px)" : "none");
  useEffect(() => {
    if (admin === false && tab === "admin") nav.tab("modules");
  }, [admin, tab]);
  const items: { tab: Tab; icon: LucideIcon; label: string }[] = [
    { tab: "modules", icon: Search, label: s.common.search },
    { tab: "cabinet", icon: ChartNoAxesColumn, label: s.common.cabinet },
    ...(admin ? [{ tab: "admin" as const, icon: ShieldCheck, label: s.admin.tab }] : []),
  ];
  const index = Math.max(0, items.findIndex((item) => item.tab === tab));
  return (
    <nav
      ref={slide}
      className={cn("fixed inset-x-0 bottom-[var(--floor)] z-30 flex justify-center px-4", hidden && "pointer-events-none")}
    >
      <Glass className="h-16 w-full max-w-90 rounded-3xl">
        <div className={cn("relative grid h-full p-1", items.length > 2 ? "grid-cols-3" : "grid-cols-2")}>
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-1 left-1 rounded-2xl bg-surface-2 transition-transform surface-ring motion-reduce:transition-none"
            style={{
              width: `calc((100% - 2 * var(--spacing)) / ${items.length})`,
              transform: index ? `translateX(${index * 100}%)` : "none",
              transitionDuration: `${duration.slow}s`,
              transitionTimingFunction: easing,
            }}
          />
          {items.map(({ tab: item, icon: Icon, label }) => {
            const active = item === tab;
            return (
              <Pressable
                key={item}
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
                <span className="relative max-w-full truncate text-caption font-medium">{label}</span>
              </Pressable>
            );
          })}
        </div>
      </Glass>
    </nav>
  );
}
