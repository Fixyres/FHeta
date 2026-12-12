import { SearchX } from "lucide-react";
import { memo } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import type { Kind, SearchResult } from "@/lib/types";
import { Dim } from "@/ui/Dim";
import { EmptyState } from "@/ui/EmptyState";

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
