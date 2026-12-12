import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { SearchX, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { memo, useCallback, useEffect, useRef, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useByline } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { preload } from "@/lib/images";
import { duration, tween } from "@/lib/motion";
import { usePlatform } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import type { ModuleCard } from "@/lib/types";
import { useDebounced } from "@/lib/useDebounced";
import { Dim } from "@/ui/Dim";
import { EmptyState } from "@/ui/EmptyState";
import { ModuleIcon } from "@/ui/Img";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { SearchField } from "@/ui/SearchField";
import { Tick } from "@/ui/Tick";

type Props = { selected: ModuleCard[]; onToggle: (module: ModuleCard) => void };

const Row = memo(function Row({ module, on, onToggle }: { module: ModuleCard; on: boolean; onToggle: (module: ModuleCard) => void }) {
  const by = useByline(module);
  return (
    <Pressable
      role="checkbox"
      aria-checked={on}
      onClick={() => onToggle(module)}
      className="flex min-h-14 w-full items-center gap-3 rounded-md px-3 py-2 text-left transition-colors duration-200 active:bg-surface"
    >
      <ModuleIcon module={module} size={40} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-body font-medium">{module.name}</span>
        {by && <span className="block truncate text-meta text-fg-3">{by}</span>}
      </span>
      <Tick on={on} />
    </Pressable>
  );
});

function Chips({ selected, onToggle }: Props) {
  const { s } = useI18n();
  const strip = useRef<HTMLDivElement>(null);
  const count = useRef(selected.length);
  useEffect(() => {
    if (selected.length > count.current) strip.current?.scrollTo({ left: strip.current.scrollWidth, behavior: "smooth" });
    count.current = selected.length;
  }, [selected.length]);
  return (
    <div className="relative mt-3 h-8">
      <motion.p
        initial={false}
        animate={{ opacity: selected.length ? 0 : 1 }}
        transition={tween(duration.base)}
        className="pointer-events-none absolute inset-0 flex items-center justify-center text-subhead text-fg-3"
      >
        {s.collections.pickHint}
      </motion.p>
      <div ref={strip} className="no-scrollbar absolute inset-y-0 -inset-x-4 flex gap-2 overflow-x-auto px-4">
        <AnimatePresence initial={false}>
          {selected.map((module) => (
            <motion.button
              key={module.id}
              type="button"
              layout="position"
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              transition={tween(duration.base)}
              aria-label={s.collections.removeModule(module.name)}
              onClick={() => onToggle(module)}
              className="flex h-8 max-w-48 shrink-0 touch-manipulation items-center gap-2 rounded-full bg-surface-2 py-1 pr-2 pl-3 surface-ring has-[.frame]:pl-1"
            >
              <ModuleIcon module={module} size={24} className="rounded-full" />
              <span className="min-w-0 truncate text-meta font-medium">{module.name}</span>
              <X size={14} strokeWidth={2.5} aria-hidden className="shrink-0 text-fg-3" />
            </motion.button>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}

export function ModulePicker({ selected, onToggle }: Props) {
  const { s } = useI18n();
  const platform = usePlatform() ?? "heroku";
  const [input, setInput] = useState("");
  const query = useDebounced(input.trim(), 380, (value) => value === "");
  const popular = useQuery({
    queryKey: ["picker", platform],
    queryFn: async () => {
      const items = await api.feed({ sort: "popular", userbot: platform, limit: 50, offset: 0 });
      await preload(items.slice(0, 12).map((item) => item.icon));
      return items;
    },
  });
  const search = useQuery({
    queryKey: ["search", query, platform],
    queryFn: async () => {
      const found = await api.search({ query, userbot: platform });
      await preload(found.results.slice(0, 12).map((item) => item.icon));
      return found;
    },
    enabled: Boolean(query),
    placeholderData: keepPreviousData,
  });
  const [showing, setShowing] = useState(false);
  const found = query && search.isSuccess && (showing || !search.isPlaceholderData) ? search.data.results : undefined;
  if (Boolean(found) !== showing) setShowing(Boolean(found));
  const active = query && search.isError ? search : popular;
  const items = found ?? popular.data;
  const picked = new Set(selected.map((module) => module.id));
  const latest = useRef(onToggle);
  latest.current = onToggle;
  const toggle = useCallback((module: ModuleCard) => {
    haptic("select");
    latest.current(module);
  }, []);

  return (
    <>
      <div className="shrink-0 px-4">
        <SearchField value={input} onChange={setInput} placeholder={s.collections.searchModules} clearLabel={s.common.cancel} />
        <Chips selected={selected} onToggle={toggle} />
      </div>
      <div className="no-scrollbar mt-3 flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain px-4 pb-4">
        {!found && active.isPending && <Pending />}
        {active.isError && <Failure error={active.error} onRetry={() => active.refetch()} />}
        {!active.isError &&
          items &&
          (items.length ? (
            <Dim busy={found ? search.isPlaceholderData : Boolean(query)} snap className="-mx-3 grid grid-cols-1">
              {items.map((module) => (
                <Row key={module.id} module={module} on={picked.has(module.id)} onToggle={toggle} />
              ))}
            </Dim>
          ) : (
            <EmptyState icon={SearchX} title={s.common.nothing} hint={s.common.nothingHint} className="min-h-40 flex-1" />
          ))}
      </div>
    </>
  );
}
