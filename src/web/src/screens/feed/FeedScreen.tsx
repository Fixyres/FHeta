import { useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { usePlatform } from "@/lib/queries";
import type { Kind } from "@/lib/types";
import { useDebounced } from "@/lib/useDebounced";
import { Screen } from "@/nav/Screen";
import { Feed } from "@/screens/feed/Feed";
import { SearchResults, useSearch } from "@/screens/feed/SearchResults";
import { Dim } from "@/ui/Dim";
import { SearchField } from "@/ui/SearchField";
import { Segmented } from "@/ui/Segmented";

export function FeedScreen() {
  const { s } = useI18n();
  const platform = usePlatform();
  const [input, setInput] = useState("");
  const [kind, setKind] = useState<Kind>("all");
  const query = useDebounced(input.trim(), 380, (value) => value === "");
  const search = useSearch(query, platform);
  const [showing, setShowing] = useState(false);
  const found = query && search.isSuccess && (showing || !search.isPlaceholderData) ? search.data : undefined;
  if (Boolean(found) !== showing) setShowing(Boolean(found));
  return (
    <Screen>
      <SearchField
        value={input}
        onChange={setInput}
        placeholder={kind === "modules" ? s.common.modules : kind === "collections" ? s.common.collections : s.feed.search}
        clearLabel={s.feed.clear}
        className="sticky top-[calc(var(--safe-top)+12px)] z-20"
      />
      <Segmented
        block
        value={kind}
        onChange={setKind}
        options={[
          { value: "modules", label: s.common.modules },
          { value: "all", label: s.feed.all },
          { value: "collections", label: s.common.collections },
        ]}
        className="mt-3"
      />
      {query && search.isError ? (
        <Failure fill error={search.error} onRetry={() => search.refetch()} className="[--above:--spacing(24)]" />
      ) : found ? (
        <SearchResults found={found} kind={kind} busy={search.isPlaceholderData} />
      ) : (
        <Dim busy={Boolean(query)} snap>
          <Feed kind={kind} platform={platform} />
        </Dim>
      )}
    </Screen>
  );
}
