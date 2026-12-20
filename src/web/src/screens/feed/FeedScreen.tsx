import { useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { useSettled } from "@/lib/idle";
import { usePlatform } from "@/lib/queries";
import type { Kind } from "@/lib/types";
import { useModuleSearch } from "@/lib/useModuleSearch";
import { useNav } from "@/nav/store";
import { Screen } from "@/nav/Screen";
import { Feed } from "@/screens/feed/Feed";
import { SearchResults } from "@/screens/feed/SearchResults";
import { Dim } from "@/ui/Dim";
import { SearchField } from "@/ui/SearchField";
import { Segmented } from "@/ui/Segmented";
import { Slide } from "@/ui/Slide";

export function FeedScreen() {
  const kinds: Kind[] = ["modules", "all", "collections"];
  const { s } = useI18n();
  const platform = usePlatform();
  const [kind, setKind] = useState<Kind>("all");
  const settled = useSettled(800);
  const { tab, stacks } = useNav();
  const { field, found, busy, failed, search } = useModuleSearch(platform, tab === "modules" && !stacks.modules.length);
  return (
    <Screen
      scrollKey={kind + ":" + (found?.query ?? "")}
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
          onChange={setKind}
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
          <div className="relative overflow-clip">
            {kinds.map((value, index) => {
              const active = value === kind;
              if (!active && !settled) return null;
              return (
                <Slide key={value} active={active} offset={Math.sign(index - kinds.indexOf(kind)) * 24}
                  className={active ? "relative" : "absolute inset-x-0 top-0"}>
                  {found ? <SearchResults found={found} kind={value} busy={busy} /> : <Feed kind={value} platform={platform} />}
                </Slide>
              );
            })}
          </div>
        )}
      </div>
    </Screen>
  );
}
