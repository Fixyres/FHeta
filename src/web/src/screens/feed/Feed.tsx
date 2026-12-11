import { keepPreviousData, useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { PackageOpen } from "lucide-react";
import { useInView } from "motion/react";
import { memo, useEffect, useRef } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { Failure } from "@/blocks/Failure";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { feedOptions, popularCollectionsOptions, warmModule } from "@/lib/queries";
import type { Collection, Kind, ModuleCard as Module, Platform } from "@/lib/types";
import { useScroller } from "@/nav/layer";
import { Button } from "@/ui/Button";
import { Dim } from "@/ui/Dim";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";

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

export const Feed = memo(function Feed({ kind, platform }: { kind: Kind; platform: Platform | null }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const feed = useInfiniteQuery({ ...feedOptions("popular", platform), placeholderData: keepPreviousData, enabled: platform !== null && kind !== "collections" });
  const collections = useQuery({ ...popularCollectionsOptions(), enabled: kind !== "modules" });
  const loaded = feed.isSuccess && !feed.isPlaceholderData;

  useEffect(() => {
    if (!loaded) return;
    void client.prefetchQuery(popularCollectionsOptions());
    const first = client.getQueryData(feedOptions("popular", platform).queryKey)?.pages[0] ?? [];
    const timer = setTimeout(() => {
      for (const item of first.slice(0, 5)) void warmModule(client, item.id);
    }, 1200);
    return () => clearTimeout(timer);
  }, [loaded, platform, client]);

  const reveal = useReveal("feed");
  const sentinel = useRef<HTMLDivElement>(null);
  const near = useInView(sentinel, { root: useScroller(), margin: "0px 0px 600px 0px" });
  const { hasNextPage, isFetchingNextPage, isFetchNextPageError, fetchNextPage } = feed;

  useEffect(() => {
    if (kind !== "collections" && near && hasNextPage && !isFetchingNextPage && !isFetchNextPageError) fetchNextPage();
  }, [kind, near, hasNextPage, isFetchingNextPage, isFetchNextPageError, fetchNextPage, feed.data?.pages.length]);

  const wantsModules = kind !== "collections";
  const wantsCollections = kind !== "modules";
  if ((wantsModules && feed.isPending) || (wantsCollections && collections.isPending)) return <Pending className="mt-4" />;
  const broken = wantsModules && feed.isError && !feed.isFetchNextPageError ? feed : wantsCollections && collections.isError ? collections : null;
  if (broken) return <Failure fill error={broken.error} onRetry={() => broken.refetch()} className="[--above:--spacing(24)]" />;

  const items = mix(kind, feed.data?.pages.flat() ?? [], collections.data ?? [], wantsModules && Boolean(hasNextPage));
  if (!items.length) return <EmptyState fill icon={PackageOpen} title={s.common.nothing} className="[--above:--spacing(24)]" />;

  return (
    <Dim busy={feed.isPlaceholderData} className="mt-4 grid grid-cols-1 gap-2">
      {items.map((item, index) => (
        <RevealItem key={item.kind === "module" ? item.module.id : `c:${item.collection.id}`} active={reveal} index={index}>
          {item.kind === "module" ? <ModuleCard module={item.module} /> : <CollectionCard collection={item.collection} />}
        </RevealItem>
      ))}
      <div ref={sentinel} />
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
