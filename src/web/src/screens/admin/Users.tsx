import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, ChevronRight, Search, UserRound, UserRoundX } from "lucide-react";
import { type FormEvent, memo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { ApiError, admin } from "@/lib/api";
import type { Account } from "@/lib/types";
import { PersonLink } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { bansOptions, useLive, userOptions } from "@/screens/admin/queries";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { TextField } from "@/ui/Field";
import { Group } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Pending } from "@/ui/Pending";
import { Section } from "@/ui/Section";

const Banned = memo(function Banned({ person }: { person: Account }) {
  const { s, ago } = useI18n();
  return (
    <PersonLink
      person={person}
      trailing={person.banned_at && <span className="shrink-0 self-start text-meta text-fg-3 tabular-nums">{ago(person.banned_at)}</span>}
      className="p-3 [contain-intrinsic-size:auto_64px] nth-[n+9]:[content-visibility:auto]"
    >
      {person.ban_reason && <p className="mt-1 ml-13 clamp-2 text-meta text-fg-2 wrap-anywhere">{person.ban_reason}</p>}
      {person.banned_by && (
        <p className="mt-1.5 ml-13 flex min-w-0 items-center gap-1.5 text-meta text-fg-3">
          <span className="shrink-0 text-bad">{s.admin.bannedBy}</span>
          <Avatar src={person.banned_by.photo} name={who(person.banned_by)} size={16} />
          <span className="min-w-0 truncate">{who(person.banned_by)}</span>
        </p>
      )}
    </PersonLink>
  );
});

function Bans({ active }: { active: boolean }) {
  const { s } = useI18n();
  const list = useQuery({ ...bansOptions(), ...useLive(15_000, active) });
  return (
    <Section title={s.admin.banned} className="mt-6">
      {list.isPending && <Pending className="min-h-32" />}
      {list.isError && <Failure error={list.error} onRetry={() => list.refetch()} />}
      {list.data && !list.data.length && <EmptyState className="min-h-32 rounded-2xl bg-surface surface-ring" icon={Ban} title={s.admin.noBans} />}
      {list.data && list.data.length > 0 && (
        <Group>
          {list.data.map((person) => (
            <Banned key={person.id} person={person} />
          ))}
        </Group>
      )}
    </Section>
  );
}

export const Users = memo(function Users({ active }: { active: boolean }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [value, setValue] = useState("");
  const [query, setQuery] = useState("");
  const user = useQuery({
    queryKey: ["admin", "user", query],
    queryFn: async () => {
      const found = await admin.user(query);
      if (found.known) client.setQueryData(userOptions(found.id).queryKey, found);
      return found;
    },
    enabled: Boolean(query),
    ...useLive(15_000, active),
  });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const clean = value.trim();
    if (!clean) return;
    setValue(clean);
    setQuery(clean.replace(/^https?:\/\/t\.me\//i, "@").replace(/^@?(\d+)$/, "$1"));
  };
  const missing = user.error instanceof ApiError && user.error.status === 404;
  const found = user.data;
  return (
    <>
      <form onSubmit={submit} className="flex gap-2">
        <TextField
          className="min-w-0 flex-1"
          value={value}
          onChange={setValue}
          placeholder={s.admin.userQuery}
          aria-label={s.admin.userQuery}
          enterKeyHint="search"
          autoCapitalize="off"
          maxLength={40}
          leading={<UserRound size={18} strokeWidth={1.75} aria-hidden className="shrink-0" />}
        />
        <Button type="submit" variant="primary" icon={Search} aria-label={s.common.search} disabled={!value.trim()} busy={user.isFetching} />
      </form>
      {query && (
        <div className="mt-3">
          {user.isPending && <Pending className="min-h-20" />}
          {user.isError &&
            (missing ? <EmptyState className="min-h-40 rounded-2xl bg-surface surface-ring" icon={UserRoundX} title={s.admin.notFound} /> : <Failure error={user.error} onRetry={() => user.refetch()} />)}
          {found &&
            (found.known ? (
              <Group>
                <PersonLink
                  person={found}
                  banned={found.banned}
                  admin={found.admin}
                  trailing={<ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />}
                  className="p-3"
                />
              </Group>
            ) : (
              <div className="rounded-2xl bg-surface p-4 surface-ring">
                <p className="font-mono text-body tabular-nums">{found.id}</p>
                <p className="text-meta text-fg-3">{s.admin.unknownUser}</p>
              </div>
            ))}
        </div>
      )}
      <Bans active={active} />
    </>
  );
});
