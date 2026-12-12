import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { SearchX } from "lucide-react";
import { memo } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { preload } from "@/lib/images";
import type { Kind, Platform, SearchResult } from "@/lib/types";
import { Dim } from "@/ui/Dim";
import { EmptyState } from "@/ui/EmptyState";

export function useSearch(query: string, platform: Platform | null) {
  return useQuery({
    queryKey: ["search", query, platform],
    queryFn: async () => {
      const found = await api.search({ query, userbot: platform ?? "heroku" });
      await preload([...found.collections.map((item) => item.avatar), ...found.results.slice(0, 12).map((item) => item.icon)]);
      return found;
    },
    enabled: Boolean(query) && platform !== null,
    placeholderData: keepPreviousData,
  });
}

export const SearchResults = memo(function SearchResults({ found, kind, busy }: { found: SearchResult; kind: Kind; busy: boolean }) {
  const { s } = useI18n();
  const collections = kind === "modules" ? [] : found.collections;
  const results = kind === "collections" ? [] : found.results;
  if (!collections.length && !results.length) return <EmptyState fill icon={SearchX} title={s.common.nothing} hint={s.common.nothingHint} className="[--above:--spacing(24)]" />;

  return (
    <Dim busy={busy} snap className="mt-4 grid grid-cols-1 gap-2">
      {collections.map((collection) => (
        <CollectionCard key={collection.id} collection={collection} />
      ))}
      {results.map((module) => (
        <ModuleCard key={module.id} module={module} />
      ))}
    </Dim>
  );
});
