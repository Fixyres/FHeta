import { useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { usePlatforms } from "@/lib/queries";
import type { Kind } from "@/lib/types";
import { useModuleSearch } from "@/lib/useModuleSearch";
import { useNav } from "@/nav/store";
import { Screen } from "@/nav/Screen";
import { Feed } from "@/screens/feed/Feed";
import { SearchResults } from "@/screens/feed/SearchResults";
import { Dim } from "@/ui/Dim";
import { SearchField } from "@/ui/SearchField";
import { Segmented } from "@/ui/Segmented";
import { Panes } from "@/ui/Panes";

export function FeedScreen() {
  const kinds: Kind[] = ["modules", "all", "collections"];
  const { s } = useI18n();
  const platforms = usePlatforms();
  const [view, setView] = useState<{ pane: Kind; previous: Kind }>({ pane: "all", previous: "all" });
  const kind = view.pane;
  const { tab, stacks } = useNav();
  const { field, found, busy, failed, search } = useModuleSearch(platforms, tab === "modules" && !stacks.modules.length);
  const content = (value: Kind) => found ? <SearchResults found={found} kind={value} busy={busy} /> : <Feed kind={value} platforms={platforms} active={value === kind} />;
  return (
    <Screen
      scrollKey={found?.query ?? ""}
      locked={busy}
      footer={busy && <Dim className="top-[calc(var(--safe-top)+12px+--spacing(11))]" />}
    >
      <SearchField
        {...field}
        placeholder={kind === "modules" ? s.common.modules : kind === "collections" ? s.common.collections : s.feed.search}
        clearLabel={s.feed.clear}
        className="sticky top-[calc(var(--safe-top)+12px)] z-20"
      />
      <div inert={busy} aria-busy={busy || undefined}>
        <Segmented
          block
          value={kind}
          onChange={(pane) => setView({ pane, previous: kind })}
          options={[
            { value: "modules", label: s.common.modules },
            { value: "all", label: s.feed.all },
            { value: "collections", label: s.common.collections },
          ]}
          className="mt-3"
        />
        {failed ? (
          <Failure fill error={search.error} onRetry={() => search.refetch()} className="[--above:--spacing(24)]" />
        ) : (
          <Panes
            order={kinds}
            view={{ ...view, visited: kinds }}
            content={{ modules: content("modules"), all: content("all"), collections: content("collections") }}
          />
        )}
      </div>
    </Screen>
  );
}
