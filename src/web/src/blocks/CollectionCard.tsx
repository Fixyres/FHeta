import { Download, Layers, Lock, ThumbsDown, ThumbsUp } from "lucide-react";
import { useI18n } from "@/i18n";
import { useQueryClient } from "@tanstack/react-query";
import { intent } from "@/lib/intent";
import { usePrerender } from "@/nav/prerender";
import { nav } from "@/nav/store";
import { open, prepare, warmCollection } from "@/lib/queries";
import type { Collection } from "@/lib/types";
import { Avatar, Cover } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";

export function CollectionCard({ collection, owner = true }: { collection: Collection; owner?: boolean }) {
  const { s, num, ago, lang } = useI18n();
  const about = collection.descriptions[lang] || collection.description;
  const client = useQueryClient();
  const ref = usePrerender(collection.id, async () => {
    await warmCollection(client, collection.id);
    return { name: "collection", id: collection.id, card: collection };
  });
  const by = owner ? (collection.owner.name ?? (collection.owner.username && `@${collection.owner.username}`)) : ago(collection.updated_at);
  const banned = owner && collection.owner.banned;
  return (
    <Pressable
      ref={ref}
      {...intent(() => void prepare(client, { name: "collection", id: collection.id, card: collection }), 90, () => nav.discard({ name: "collection", id: collection.id, card: collection }))}
      onClick={() => void open(client, { name: "collection", id: collection.id, card: collection })}
      className="flex w-full items-start gap-3 rounded-xl bg-surface p-3 text-left surface-ring"
    >
      <Cover src={collection.avatar} size={48} />
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-center gap-1">
          <span className="truncate text-body font-semibold">{collection.name}</span>
          {!collection.public && <Lock size={14} strokeWidth={2} aria-label={s.collections.private} className="shrink-0 text-fg-3" />}
        </div>
        {by && (
          <p className="flex min-w-0 items-center gap-1.5 text-meta text-fg-3">
            {owner && <Avatar src={collection.owner.photo} name={by} size={16} className="shrink-0 ring-1 ring-card" />}
            <span className="truncate">{by}</span>
            {owner && collection.owner.admin && <AdminMark />}
            {banned && <BanMark />}
          </p>
        )}
        {about && <p className="mt-1 clamp-2 text-subhead text-fg-2 wrap-anywhere">{about}</p>}
        <div className="mt-2 flex min-h-5 flex-wrap items-center gap-x-3 gap-y-1 text-meta leading-4 text-fg-3 tabular-nums">
          {collection.installs !== undefined && (
            <span className="inline-flex items-center gap-1">
              <Download size={14} strokeWidth={1.75} aria-hidden />
              {num(collection.installs)}
            </span>
          )}
          <span className="inline-flex items-center gap-1">
            <Layers size={14} strokeWidth={1.75} aria-hidden />
            {s.common.moduleCount(collection.size)}
          </span>
          <span className="inline-flex items-center gap-1">
            <ThumbsUp size={14} strokeWidth={1.75} aria-hidden />
            {num(collection.likes)}
          </span>
          <span className="inline-flex items-center gap-1">
            <ThumbsDown size={14} strokeWidth={1.75} aria-hidden />
            {num(collection.dislikes)}
          </span>
        </div>
      </div>
    </Pressable>
  );
}
