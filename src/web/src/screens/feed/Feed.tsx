import { keepPreviousData, useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { defaultRangeExtractor, useVirtualizer } from "@tanstack/react-virtual";
import { PackageOpen } from "lucide-react";
import { useInView } from "motion/react";
import { memo, useCallback, useEffect, useRef, useState } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { Failure } from "@/blocks/Failure";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { idle } from "@/lib/idle";
import { crawlAll, feedOptions, popularCollectionsOptions, warmCollection, warmModule } from "@/lib/queries";
import type { Collection, Kind, ModuleCard as Module, Platform } from "@/lib/types";
import { useScroller } from "@/nav/layer";
import { nav } from "@/nav/store";
import { Button } from "@/ui/Button";
import { Dim } from "@/ui/Dim";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";

type Item = { kind: "module"; module: Module } | { kind: "collection"; collection: Collection };

function mix(kind: Kind, modules: Module[], collections: Collection[], more: boolean): Item[] {
  const asModules = modules.map((module): Item => ({ kind: "module", module }));
  const asCollections = collections.map((collection): Item => ({ kind: "collection", collection }));
  if (kind === "modules") return asModules;
  if (kind === "collections") return asCollections;
  const items: Item[] = [];
  asModules.forEach((item, index) => {
    const collection = index % 4 === 0 ? asCollections[index / 4] : undefined;
    if (collection) items.push(collection);
    items.push(item);
  });
  return more ? items : [...items, ...asCollections.slice(Math.ceil(modules.length / 4))];
}

function FeedList({ items, more }: { items: Item[]; more: boolean }) {
  const scroller = useScroller();
  const list = useRef<HTMLDivElement>(null);
  const [root, setRoot] = useState<HTMLDivElement | null>(null);
  const [scrollMargin, setScrollMargin] = useState(0);
  const [focused, setFocused] = useState<number | null>(null);

  useEffect(() => {
    const element = scroller.current;
    const node = list.current;
    if (!element || !node) return;
    setRoot(element);
    const measure = () => setScrollMargin(node.getBoundingClientRect().top - element.getBoundingClientRect().top + element.scrollTop);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    if (element.firstElementChild) observer.observe(element.firstElementChild, { box: "border-box" });
    return () => observer.disconnect();
  }, [scroller]);

  const getItemKey = useCallback((index: number) => {
    const item = items[index]!;
    return item.kind === "module" ? `m:${item.module.id}` : `c:${item.collection.id}`;
  }, [items]);

  const rows = useVirtualizer({
    count: items.length,
    getScrollElement: () => root,
    initialOffset: () => scroller.current?.scrollTop ?? 0,
    initialRect: { width: window.innerWidth, height: window.innerHeight },
    getItemKey,
    estimateSize: () => 136,
    gap: 8,
    scrollMargin,
    overscan: 12,
    rangeExtractor(range) {
      const visible = defaultRangeExtractor(range);
      if (focused === null) return visible;
      const neighbors = [focused - 1, focused, focused + 1].filter((index) => index >= 0 && index < range.count);
      return [...new Set([...visible, ...neighbors])].sort((a, b) => a - b);
    },
  });

  const client = useQueryClient();
  const latest = useRef({ items, rows });
  useEffect(() => crawlAll(client, items), [client, items]);
  latest.current = { items, rows };

  useEffect(() => {
    if (!root) return;
    let timer = 0;
    let cancel = () => {};
    const run = () => {
      cancel();
      cancel = idle(() => {
        const { items, rows } = latest.current;
        const top = root.scrollTop;
        const bottom = top + root.clientHeight;
        const middle = (top + bottom) / 2;
        let modules = 0;
        let collections = 0;
        const shown: { id: string; card: Module; distance: number; warm: Promise<unknown> }[] = [];
        for (const row of rows.getVirtualItems()) {
          if (row.end < top || row.start > bottom) continue;
          const item = items[row.index];
          if (item?.kind === "module" && modules < 4) {
            modules++;
            shown.push({ id: item.module.id, card: item.module, distance: Math.abs((row.start + row.end) / 2 - middle), warm: warmModule(client, item.module.id) });
          } else if (item?.kind === "collection" && collections < 2) {
            collections++;
            void warmCollection(client, item.collection.id);
          }
        }
        const nearest = shown.sort((a, b) => a.distance - b.distance).slice(0, 3);
        void Promise.allSettled(nearest.map((entry) => entry.warm)).then(() => {
          if (latest.current.items !== items) return;
          nav.ghost(
            nearest.map((entry) => ({ name: "module" as const, id: entry.id, card: entry.card })),
            "modules",
          );
        });
      }, 1200);
    };
    const settle = () => {
      clearTimeout(timer);
      timer = window.setTimeout(run, 350);
    };
    timer = window.setTimeout(run, 900);
    root.addEventListener("scroll", settle, { passive: true });
    return () => {
      clearTimeout(timer);
      cancel();
      root.removeEventListener("scroll", settle);
    };
  }, [root, client, items.length]);

  return (
    <div ref={list} role="list" className="relative [overflow-anchor:none]" style={{ height: rows.getTotalSize() }}>
      {rows.getVirtualItems().map(({ key, index, start }) => {
        const item = items[index]!;
        return (
          <div
            key={key}
            ref={rows.measureElement}
            data-index={index}
            role="listitem"
            aria-posinset={index + 1}
            aria-setsize={more ? -1 : items.length}
            onFocus={() => setFocused(index)}
            onBlur={() => setFocused(null)}
            className="absolute inset-x-0 top-0 grid grid-cols-1"
            style={{ transform: `translateY(${start - scrollMargin}px)` }}
          >
            {item.kind === "module" ? <ModuleCard module={item.module} /> : <CollectionCard collection={item.collection} />}
          </div>
        );
      })}
    </div>
  );
}

function NextPage({ load }: { load: () => void }) {
  const sentinel = useRef<HTMLDivElement>(null);
  const near = useInView(sentinel, { root: useScroller(), margin: "0px 0px 2400px 0px", once: true });
  useEffect(() => {
    if (near) load();
  }, [near, load]);
  return <div ref={sentinel} />;
}

export const Feed = memo(function Feed({ kind, platform }: { kind: Kind; platform: Platform | null }) {
  const { s } = useI18n();
  const wantsModules = kind !== "collections";
  const wantsCollections = kind !== "modules";
  const feed = useInfiniteQuery({ ...feedOptions("popular", platform), placeholderData: keepPreviousData, enabled: platform !== null && wantsModules });
  const collections = useQuery({ ...popularCollectionsOptions(), enabled: wantsCollections });
  const { hasNextPage, isFetchNextPageError, fetchNextPage } = feed;
  if ((wantsModules && feed.isPending) || (wantsCollections && collections.isPending)) return <Pending className="mt-4" />;
  const broken = wantsModules && feed.isError && !feed.isFetchNextPageError ? feed : wantsCollections && collections.isError ? collections : null;
  if (broken) return <Failure fill error={broken.error} onRetry={() => broken.refetch()} className="[--above:--spacing(24)]" />;

  const more = wantsModules && Boolean(hasNextPage);
  const items = mix(kind, feed.data?.pages.flat() ?? [], collections.data ?? [], more);
  if (!items.length) return <EmptyState fill icon={PackageOpen} title={s.common.nothing} className="[--above:--spacing(24)]" />;

  return (
    <Dim busy={feed.isPlaceholderData} snap className="mt-4 grid grid-cols-1 gap-2">
      <FeedList items={items} more={more} />
      {more && platform && !feed.isPlaceholderData && !feed.isFetching && !isFetchNextPageError ? (
        <NextPage key={`${platform}:${kind}:${feed.data?.pages.length}`} load={fetchNextPage} />
      ) : (
        <div />
      )}
      {wantsModules && isFetchNextPageError && (
        <div className="flex justify-center py-2">
          <Button size="sm" onClick={() => fetchNextPage()}>
            {s.common.retry}
          </Button>
        </div>
      )}
    </Dim>
  );
});
