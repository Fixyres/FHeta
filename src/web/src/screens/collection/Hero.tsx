import { useQueryClient } from "@tanstack/react-query";
import { Layers, Lock, Pencil, Share } from "lucide-react";
import type { ReactNode } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { InstallButton } from "@/blocks/InstallButton";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { collectionOptions } from "@/lib/queries";
import { cast } from "@/lib/rating";
import { share } from "@/lib/share";
import { haptic, tg } from "@/lib/telegram";
import type { Collection, Rating, Vote } from "@/lib/types";
import { developerIntent } from "@/lib/queries";
import { nav } from "@/nav/store";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { Glass } from "@/ui/Glass";
import { Avatar, Cover } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { VotePair } from "@/ui/VotePair";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";

function Rate({ collection, ready }: { collection: Collection; ready: boolean }) {
  const { s, num } = useI18n();
  const client = useQueryClient();
  const { queryKey } = collectionOptions(collection.id);
  const set = (rating: Rating) => {
    const apply = <T extends Collection>(item: T): T => (item.id === collection.id ? { ...item, ...rating } : item);
    client.setQueryData(queryKey, (value) => value && apply(value));
    for (const [list] of client.getQueriesData<Collection[]>({ queryKey: ["collections"] })) {
      client.setQueryData<Collection[]>(list, (items) => items?.map(apply));
    }
  };
  const vote = async (value: Vote) => {
    haptic("light");
    const before = { likes: collection.likes, dislikes: collection.dislikes, my_vote: collection.my_vote };
    const next = cast(before, value);
    void client.cancelQueries({ queryKey });
    set(next);
    try {
      set(await api.rateCollection(collection.id, next.my_vote));
    } catch {
      set(before);
      haptic("error");
    }
  };
  return (
    <VotePair
      likes={collection.likes}
      dislikes={collection.dislikes}
      vote={collection.my_vote}
      onVote={(value) => ready && void vote(value)}
      format={num}
      labels={{ like: s.common.like, dislike: s.common.dislike }}
    />
  );
}

function Owner({ owner }: { owner: Collection["owner"] }) {
  const client = useQueryClient();
  const by = owner.name || (owner.username ? `@${owner.username}` : owner.repo);
  if (!by) return null;
  const { repo, username } = owner;
  const face = (
    <>
      <Avatar src={owner.photo} name={by} size={24} />
      <span className="min-w-0 truncate">{by}</span>
      {owner.admin && <AdminMark />}
      {owner.banned && <BanMark />}
    </>
  );
  if (!repo && !username) return <p className="flex h-8 min-w-0 items-center gap-2 text-subhead font-medium text-fg-2">{face}</p>;
  return (
    <div className="-ml-1 flex min-w-0 text-subhead font-medium text-fg-2">
      <Pressable
        {...developerIntent(client, repo)}
        onClick={() => {
          haptic("light");
          if (repo) nav.push({ name: "developer", repo });
          else tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/${username}`);
        }}
        className="flex h-8 max-w-full min-w-0 items-center gap-2 rounded-full py-1 pr-3 pl-1 active:bg-surface-2"
      >
        {face}
      </Pressable>
    </div>
  );
}

export function Hero({ collection, ids, ready, onEdit, tools }: { collection: Collection; ids: string[]; ready: boolean; onEdit?: () => void; tools?: ReactNode }) {
  const { s, lang } = useI18n();
  const about = collection.descriptions[lang] || collection.description;
  return (
    <>
      <Backdrop src={collection.avatar} />
      <div className="relative">
        <Glass behind={<Backdrop src={collection.avatar} at={{ x: "0px", y: "var(--head)" }} />} className="rounded-2xl p-3">
          <div className="flex items-center gap-3">
            <Cover src={collection.avatar} size={72} />
            <div className="min-w-0 flex-1">
              <h1 className="clamp-2 text-title font-semibold tracking-tight wrap-anywhere">{collection.name}</h1>
              <Owner owner={collection.owner} />
              <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-meta leading-5 text-fg-2 tabular-nums">
                <span className="inline-flex items-center gap-1">
                  <Layers size={14} strokeWidth={1.75} aria-hidden />
                  {s.common.moduleCount(collection.size)}
                </span>
                {!collection.public && <Badge icon={Lock}>{s.collections.private}</Badge>}
              </div>
            </div>
          </div>
          {about && <p className="mt-3 border-t border-hair pt-3 text-subhead leading-5 whitespace-pre-wrap text-fg-2 wrap-anywhere">{about}</p>}
        </Glass>
        <div className="mt-4 grid grid-cols-1 gap-2">
          {collection.size > 0 && (
            <InstallButton target={{ collection_id: collection.id }} modules={ids} label={s.common.install} done={s.collections.installed} />
          )}
          <div className="flex items-center gap-2">
            <Rate collection={collection} ready={ready} />
            <Button
              icon={Share}
              aria-label={s.common.share}
              onClick={() => {
                haptic("light");
                share("collection", collection.id, collection.name);
              }}
              className="ml-auto"
            />
            {onEdit && (
              <Button
                icon={Pencil}
                aria-label={s.common.edit}
                onClick={() => {
                  haptic("light");
                  onEdit();
                }}
              />
            )}
            {tools}
          </div>
        </div>
      </div>
    </>
  );
}
