import { useQuery } from "@tanstack/react-query";
import { Copy, KeyRound, Send, UserRoundX } from "lucide-react";
import { useRef } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { ApiError } from "@/lib/api";
import { copy } from "@/lib/clipboard";
import { cn } from "@/lib/cn";
import { personOptions, useMe } from "@/lib/queries";
import { haptic, telegramUser, tg } from "@/lib/telegram";
import type { UserInfo } from "@/lib/types";
import { repoUrl } from "@/lib/repo";
import { Screen } from "@/nav/Screen";
import { Works } from "@/screens/developer/DeveloperScreen";
import { Banning } from "@/screens/admin/Ban";
import { RepoCard } from "@/screens/bind/RepoCard";
import { LogList } from "@/screens/admin/Log";
import { full } from "@/screens/admin/Person";
import { summaryOptions, useLive, userOptions } from "@/screens/admin/queries";
import { AdminMark } from "@/ui/AdminMark";
import { Badge } from "@/ui/Badge";
import { BanMark } from "@/ui/BanMark";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Glass } from "@/ui/Glass";
import { Group } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { Section } from "@/ui/Section";

type Known = Extract<UserInfo, { known: true }>;

function Hero({ user, admin, onBan }: { user: UserInfo; admin: boolean; onBan: () => void }) {
  const { s } = useI18n();
  const known = user.known ? user : null;
  const name = known ? full(known) : String(user.id);
  const handle = known?.name && known.username;
  const self = telegramUser()?.id === user.id;
  return (
    <>
      <Backdrop src={known?.photo} />
      <div className="relative">
        <Glass behind={<Backdrop src={known?.photo} at={{ x: "0px", y: "var(--head)" }} />} className="flex items-center gap-3 rounded-2xl p-3">
          <Avatar src={known?.photo} name={name} size={72} />
          <div className="min-w-0 flex-1">
            <h1 className="clamp-2 text-title font-semibold tracking-tight wrap-anywhere">{name}</h1>
            {(admin || known?.banned || self) && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                {admin && <AdminMark />}
                {known?.banned && (
                  <Pressable aria-label={s.admin.banSection} onClick={onBan} className="rounded-full">
                    <BanMark />
                  </Pressable>
                )}
                {self && <Badge>{s.admin.you}</Badge>}
              </div>
            )}
            <div className="flex h-8 min-w-0 items-center gap-1">
              {handle && <span className="min-w-0 truncate text-subhead font-medium text-fg-2">@{handle}</span>}
              <Pressable
                aria-label={s.common.copy}
                onClick={() => void copy(String(user.id)).then(() => haptic("success"))}
                className={cn(
                  "flex h-7 shrink-0 items-center gap-1.5 rounded-full px-2 text-meta text-fg-3 transition-colors duration-150 active:bg-surface-2",
                  !handle && "-ml-2",
                )}
              >
                <span className="font-mono tabular-nums">{name === String(user.id) ? "ID" : user.id}</span>
                <Copy size={12} strokeWidth={2} aria-hidden className="shrink-0" />
              </Pressable>
            </div>
          </div>
        </Glass>
        {known && (known.username || known.repo) && (
          <div className="mt-4 grid grid-cols-1 gap-2">
            {known.username && (
              <Button
                variant="primary"
                icon={Send}
                onClick={() => {
                  haptic("light");
                  tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/${known.username}`);
                }}
                className="min-w-0 flex-1"
              >
                {s.profile.message}
              </Button>
            )}
            {known.repo && (
              <div className="overflow-hidden rounded-xl bg-surface surface-ring">
                <RepoCard inset repo={known.repo} url={repoUrl(known.repo)} label={s.bind.open} />
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
}

function useMember(id: number) {
  const allowed = useMe((me) => me.admin).data;
  return useQuery({ ...summaryOptions(), enabled: Boolean(allowed), select: (data) => data.team.find((item) => item.id === id) ?? null }).data;
}

function Key({ id }: { id: number }) {
  const { s } = useI18n();
  const member = useMember(id);
  if (!member) return null;
  return (
    <div className="flex min-w-0 items-center gap-2 px-4 py-3">
      {member.fingerprint ? (
        <>
          <Badge icon={KeyRound} tone="good">
            {s.admin.hasKey}
          </Badge>
          <span className="min-w-0 truncate font-mono text-footnote text-fg-3">{member.fingerprint}</span>
        </>
      ) : (
        <Badge icon={KeyRound} tone="warn">
          {s.admin.noKey}
        </Badge>
      )}
    </div>
  );
}

function Stats({ user }: { user: Known }) {
  const { s, num } = useI18n();
  const items = [
    { label: s.admin.comments, value: user.comments },
    { label: s.admin.collections, value: user.collections },
    { label: s.admin.likes, value: user.votes },
  ];
  return (
    <Group>
      <div className="grid grid-cols-3 gap-1 p-2">
        {items.map((item) => (
          <div key={item.label} className="min-w-0 p-2">
            <p className="truncate text-title font-semibold tracking-tight tabular-nums">{num(item.value)}</p>
            <p className="truncate text-footnote text-fg-3">{item.label}</p>
          </div>
        ))}
      </div>
      {user.admin && <Key id={user.id} />}
    </Group>
  );
}

function Profile({ person }: { person: string }) {
  const profile = useQuery(personOptions(person));
  if (profile.isError) return <Failure error={profile.error} onRetry={() => profile.refetch()} />;
  return profile.data ? <Works data={profile.data} /> : null;
}

export function UserScreen({ id }: { id: number }) {
  const { s } = useI18n();
  const allowed = useMe((me) => me.admin).data;
  const banned = useRef<HTMLElement>(null);
  const user = useQuery({ ...userOptions(id), ...useLive(15_000), enabled: Boolean(allowed) });
  const member = useMember(id);
  const data = user.data;

  if (!allowed) return <Screen />;
  if (!data) {
    if (!user.isError) return <Screen />;
    const gone = user.error instanceof ApiError && user.error.status === 404;
    return <Screen>{gone ? <EmptyState fill icon={UserRoundX} title={s.admin.notFound} /> : <Failure fill error={user.error} onRetry={() => user.refetch()} />}</Screen>;
  }

  const known = data.known ? data : null;
  const staff = Boolean(known?.admin || member);
  const jump = () => {
    haptic("light");
    banned.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  return (
    <Screen>
      <Hero user={data} admin={staff} onBan={jump} />
      {known ? (
        <div className="mt-6">
          <Stats user={known} />
        </div>
      ) : member ? (
        <Group className="mt-6">
          <Key id={id} />
        </Group>
      ) : (
        <EmptyState className="mt-6 min-h-40 rounded-2xl bg-surface surface-ring" icon={UserRoundX} title={s.admin.unknownUser} />
      )}
      {known && !staff && telegramUser()?.id !== known.id && (
        <Banning ref={banned} user={known} />
      )}
      {known && <Profile person={known.key} />}
      {staff && (
        <Section title={s.admin.actions} className="mt-6">
          <LogList actor={id} active self={id} empty={s.admin.noActions} />
        </Section>
      )}
    </Screen>
  );
}
