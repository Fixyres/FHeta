import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Eye, EyeOff, History as Clock, ImageOff, ImagePlus, PackageMinus, PackagePlus, PenLine, Sparkles, TextQuote } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { intent } from "@/lib/intent";
import { open, prepare } from "@/lib/queries";
import { nav } from "@/nav/store";
import type { CollectionEvent } from "@/lib/types";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";

export function History({ id }: { id: string }) {
  const { s, ago } = useI18n();
  const history = useQuery({ queryKey: ["collection", id, "history"], queryFn: () => api.collectionHistory(id) });
  const client = useQueryClient();
  if (history.isPending) return <Pending />;
  if (history.isError) return <Failure error={history.error} onRetry={() => history.refetch()} />;
  if (!history.data.length) return <EmptyState icon={Clock} title={s.collections.noHistory} />;
  const looks: Record<CollectionEvent["kind"], [LucideIcon, string]> = {
    created: [Sparkles, s.collections.created],
    renamed: [PenLine, s.collections.renamed],
    described: [TextQuote, s.collections.described],
    avatar_set: [ImagePlus, s.collections.avatarSet],
    avatar_removed: [ImageOff, s.collections.avatarRemoved],
    public: [Eye, s.collections.madePublic],
    private: [EyeOff, s.collections.madePrivate],
    module_added: [PackagePlus, s.collections.moduleAdded],
    module_removed: [PackageMinus, s.collections.moduleRemoved],
  };
  return (
    <div className="grid grid-cols-1 gap-2">
      {history.data.map((event) => {
        const [Icon, title] = looks[event.kind];
        const module = event.module_id;
        const body = (
          <>
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-surface-2 text-fg-2">
              <Icon size={16} strokeWidth={1.75} aria-hidden />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-body">{title}</span>
              {event.detail && <span className="block truncate text-meta text-fg-2">{event.detail}</span>}
            </span>
            <span className="shrink-0 text-meta text-fg-3 tabular-nums">{ago(event.at)}</span>
            {module && <ChevronRight size={16} strokeWidth={2} aria-hidden className="-mr-1 shrink-0 text-fg-3" />}
          </>
        );
        const look = "flex min-h-14 w-full items-center gap-3 rounded-md bg-surface px-3 py-2 text-left surface-ring";
        return module ? (
          <Pressable
            key={event.id}
            {...intent(() => void prepare(client, { name: "module", id: module }), 90, () => nav.discard({ name: "module", id: module }))}
            onClick={() => void open(client, { name: "module", id: module })}
            className={look}
          >
            {body}
          </Pressable>
        ) : (
          <div key={event.id} className={look}>
            {body}
          </div>
        );
      })}
    </div>
  );
}
