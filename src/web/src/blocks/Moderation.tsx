import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, ThumbsDown, ThumbsUp, Trash2 } from "lucide-react";
import { startTransition, useEffect, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin, api } from "@/lib/api";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import type { Who } from "@/lib/types";
import { nav } from "@/nav/store";
import { idle } from "@/lib/idle";
import { PersonLink } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { collectionStatsOptions, moduleStatsOptions, refresh, useLive } from "@/screens/admin/queries";
import { Button } from "@/ui/Button";
import { Group, GroupRow } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Pending } from "@/ui/Pending";
import { Section } from "@/ui/Section";
import { Sheet } from "@/ui/Sheet";

type Target = { kind: "module"; id: string; name: string; repo: string | null } | { kind: "collection"; id: string; name: string };

export function RemoveButton({ target }: { target: Target }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const allowed = useMe((me) => me.admin).data;
  const own = useMe((me) => target.kind === "module" && Boolean(me.repo && target.repo && me.repo.toLowerCase() === target.repo.toLowerCase())).data;
  const [confirming, setConfirming] = useState(false);
  const remove = useMutation({
    mutationFn: () => (target.kind === "collection" ? admin.deleteCollection(target.id) : own ? api.dropModule(target.id) : admin.deleteModule(target.id)),
    onSuccess: () => {
      haptic("success");
      setConfirming(false);
      nav.pop();
      client.removeQueries({ queryKey: [target.kind, target.id] });
      void refresh(client);
      for (const key of ["feed", "collections", "developer", "profile", "search", "stats"]) void client.invalidateQueries({ queryKey: [key] });
    },
  });
  if (!allowed && !own) return null;
  const module = target.kind === "module";
  const action = module ? (own ? s.cabinet.deleteModule : s.admin.deleteModule) : s.admin.deleteCollection;
  return (
    <>
      <Button
        variant="danger"
        icon={Trash2}
        aria-label={action}
        onClick={() => {
          haptic("light");
          remove.reset();
          setConfirming(true);
        }}
      />
      <ConfirmSheet
        open={confirming}
        onClose={() => setConfirming(false)}
        title={module ? (own ? s.cabinet.deleteTitle(target.name) : s.admin.confirmModule(target.name)) : s.admin.confirmCollection(target.name)}
        text={own ? s.cabinet.deleteText : s.admin.forever}
        action={action}
        busy={remove.isPending}
        error={problem(remove.error, { module_not_found: s.admin.moduleNotFound, collection_not_found: s.admin.collectionNotFound })}
        onConfirm={() => remove.mutate()}
      />
    </>
  );
}

function People({ people, onLeave }: { people: Who[]; onLeave: () => void }) {
  const [count, setCount] = useState(40);
  useEffect(() => {
    if (count >= people.length) return;
    return idle(() => startTransition(() => setCount((value) => value + 80)), 300);
  }, [count, people.length]);
  return (
    <div className="grid grid-cols-1 gap-2">
      {people.slice(0, count).map((person) => (
        <div key={person.id} className="rounded-xl bg-surface p-3 surface-ring [contain-intrinsic-size:auto_66px] [content-visibility:auto]">
          <PersonLink inset person={person} before={onLeave} />
        </div>
      ))}
    </div>
  );
}

function Voters({ likes, dislikes }: { likes: Who[]; dislikes: Who[] }) {
  const { s, num } = useI18n();
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState<"likes" | "dislikes" | null>(null);
  const lists = [
    { key: "likes" as const, icon: ThumbsUp, label: s.admin.liked, people: likes },
    { key: "dislikes" as const, icon: ThumbsDown, label: s.admin.disliked, people: dislikes },
  ];
  const picked = lists.find((list) => list.key === shown);
  return (
    <>
      {lists.map(({ key, icon: Icon, label, people }) => (
        <GroupRow
          key={key}
          disabled={!people.length}
          onClick={() => {
            haptic("light");
            setShown(key);
            setOpen(true);
          }}
          className="px-4 py-3"
        >
          <Icon size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-2" />
          <span className="min-w-0 flex-1 truncate text-body">{label}</span>
          <span className="flex shrink-0 -space-x-2">
            {people.slice(0, 4).map((person) => (
              <Avatar key={person.id} src={person.photo} name={who(person)} size={24} className="ring-2 ring-surface" />
            ))}
          </span>
          <span className="shrink-0 text-meta text-fg-3 tabular-nums">{num(people.length)}</span>
          {people.length > 0 && <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />}
        </GroupRow>
      ))}
      <Sheet open={open} onClose={() => setOpen(false)} title={picked && `${picked.label} · ${num(picked.people.length)}`}>
        {picked && <People key={picked.key} people={picked.people} onLeave={() => setOpen(false)} />}
      </Sheet>
    </>
  );
}

function Counts({ items }: { items: { label: string; value: number }[] }) {
  const { num } = useI18n();
  return (
    <div className="grid grid-cols-3 gap-1 p-2">
      {items.map((item) => (
        <div key={item.label} className="min-w-0 p-2">
          <p className="truncate text-title font-semibold tracking-tight tabular-nums">{num(item.value)}</p>
          <p className="truncate text-footnote text-fg-3">{item.label}</p>
        </div>
      ))}
    </div>
  );
}

export function ModuleModeration({ id }: { id: string }) {
  const { s } = useI18n();
  const allowed = useMe((me) => me.admin).data;
  const stats = useQuery({ ...moduleStatsOptions(id), ...useLive(15_000), enabled: Boolean(allowed) });
  if (!allowed) return null;
  const data = stats.data;
  return (
    <Section title={s.admin.moderation} className="mt-6">
      {!data && stats.isError && <Failure error={stats.error} onRetry={() => stats.refetch()} />}
      {!data && !stats.isError && <Pending className="min-h-56" />}
      {data && (
        <Group>
          <Counts
            items={[
              { label: s.admin.countInstalls, value: data.installs },
              { label: s.admin.countInstalls30, value: data.installs_30d },
              { label: s.admin.installedNow, value: data.installed_now },
              { label: s.admin.views30, value: data.views_30d },
              { label: s.admin.comments, value: data.comments },
              { label: s.admin.likes, value: data.likes.length + data.dislikes.length },
            ]}
          />
          <Voters likes={data.likes} dislikes={data.dislikes} />
        </Group>
      )}
    </Section>
  );
}

export function CollectionModeration({ id }: { id: string }) {
  const { s } = useI18n();
  const allowed = useMe((me) => me.admin).data;
  const stats = useQuery({ ...collectionStatsOptions(id), ...useLive(15_000), enabled: Boolean(allowed) });
  if (!allowed) return null;
  const data = stats.data;
  return (
    <Section title={s.admin.moderation} className="mt-6">
      {!data && stats.isError && <Failure error={stats.error} onRetry={() => stats.refetch()} />}
      {!data && !stats.isError && <Pending className="min-h-68" />}
      {data && (
        <Group>
          <Counts
            items={[
              { label: s.admin.countInstalls, value: data.installs },
              { label: s.admin.comments, value: data.comments },
              { label: s.admin.likes, value: data.likes.length + data.dislikes.length },
            ]}
          />
          {data.owner && (
            <div className="px-4 py-3">
              <p className="mb-2 text-footnote text-fg-3">{s.admin.ownerLabel}</p>
              <PersonLink inset person={{ ...data.owner, photo: null }} trailing={<ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />} />
            </div>
          )}
          <Voters likes={data.likes} dislikes={data.dislikes} />
        </Group>
      )}
    </Section>
  );
}
