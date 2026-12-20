import { type UseQueryResult, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, ThumbsDown, ThumbsUp, Trash2 } from "lucide-react";
import { memo, startTransition, useCallback, useEffect, useState } from "react";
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

const People = memo(function People({ people, onLeave }: { people: Who[]; onLeave: () => void }) {
  const [count, setCount] = useState(12);
  useEffect(() => {
    if (count >= people.length) return;
    return idle(() => startTransition(() => setCount((value) => value + 12)), 300);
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
});

function Voters({ query }: { query: UseQueryResult<{ likes: Who[]; dislikes: Who[] }> }) {
  const { s, num } = useI18n();
  const [shown, setShown] = useState<"likes" | "dislikes" | null>(null);
  const close = useCallback(() => setShown(null), []);
  const data = query.data;
  if (!data && query.isError) return <Failure className="mt-6" error={query.error} onRetry={() => query.refetch()} />;
  const lists = [
    { key: "likes" as const, icon: ThumbsUp, label: s.admin.liked, people: data?.likes ?? [] },
    { key: "dislikes" as const, icon: ThumbsDown, label: s.admin.disliked, people: data?.dislikes ?? [] },
  ];
  return (
    <Group className="mt-6" aria-busy={!data}>
      {lists.map(({ key, icon: Icon, label, people }) => (
        <GroupRow
          key={key}
          disabled={!people.length}
          onClick={() => {
            haptic("light");
            setShown(key);
          }}
          className="min-h-12 px-4 py-3"
        >
          <Icon size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-2" />
          <span className="min-w-0 flex-1 truncate text-body">{label}</span>
          <span className="flex shrink-0 -space-x-2 transition-opacity duration-200" style={{ opacity: data ? 1 : 0 }}>
            {people.slice(0, 4).map((person) => (
              <Avatar key={person.id} src={person.photo} name={who(person)} size={24} className="ring-2 ring-card" />
            ))}
          </span>
          <span className="shrink-0 text-meta text-fg-3 tabular-nums">{data ? num(people.length) : "…"}</span>
          {people.length > 0 && <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />}
        </GroupRow>
      ))}
      {lists.map(({ key, label, people }) => people.length > 0 && (
        <Sheet key={key} open={shown === key} onClose={close} title={`${label} · ${num(people.length)}`}>
          <People people={people} onLeave={close} />
        </Sheet>
      ))}
    </Group>
  );
}

export function ModuleModeration({ id }: { id: string }) {
  const allowed = useMe((me) => me.admin).data;
  const stats = useQuery({ ...moduleStatsOptions(id), ...useLive(15_000), enabled: Boolean(allowed) });
  if (!allowed) return null;
  return <Voters query={stats} />;
}

export function CollectionModeration({ id }: { id: string }) {
  const allowed = useMe((me) => me.admin).data;
  const stats = useQuery({ ...collectionStatsOptions(id), ...useLive(15_000), enabled: Boolean(allowed) });
  if (!allowed) return null;
  return <Voters query={stats} />;
}
