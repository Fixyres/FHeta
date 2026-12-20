import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, FolderGit2, KeyRound, Send, UserRoundCheck, UserRoundX } from "lucide-react";
import { useRef, useState } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { ApiError, admin } from "@/lib/api";
import { copy } from "@/lib/clipboard";
import { cn } from "@/lib/cn";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser, tg } from "@/lib/telegram";
import type { UserInfo } from "@/lib/types";
import { Screen } from "@/nav/Screen";
import { useTarget } from "@/screens/admin/Link";
import { LogList } from "@/screens/admin/Log";
import { who } from "@/screens/admin/Person";
import { refresh, summaryOptions, useLive, userOptions } from "@/screens/admin/queries";
import { AdminMark } from "@/ui/AdminMark";
import { Badge } from "@/ui/Badge";
import { BanMark } from "@/ui/BanMark";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { TextArea } from "@/ui/Field";
import { Glass } from "@/ui/Glass";
import { Group } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { RevealItem, useReveal } from "@/ui/Reveal";
import { Section } from "@/ui/Section";
import { Switch } from "@/ui/Switch";

type Known = Extract<UserInfo, { known: true }>;

function Hero({ user, onBan }: { user: UserInfo; onBan: () => void }) {
  const { s } = useI18n();
  const known = user.known ? user : null;
  const name = known ? who(known) : String(user.id);
  const self = telegramUser()?.id === user.id;
  const repo = useTarget(known?.repo ? { kind: "repo", repo: known.repo, bound: true } : null);
  return (
    <>
      <Backdrop src={known?.photo} />
      <div className="relative">
        <Glass behind={<Backdrop src={known?.photo} at={{ x: "0px", y: "var(--head)" }} />} className="flex items-center gap-3 rounded-2xl p-3">
          <Avatar src={known?.photo} name={name} size={72} />
          <div className="min-w-0 flex-1">
            <h1 className="clamp-2 text-title font-semibold tracking-tight wrap-anywhere">{name}</h1>
            {known && (known.admin || known.banned || self) && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                {known.admin && <AdminMark />}
                {known.banned && (
                  <Pressable aria-label={s.admin.banSection} onClick={onBan} className="rounded-full">
                    <BanMark />
                  </Pressable>
                )}
                {self && <Badge>{s.admin.you}</Badge>}
              </div>
            )}
            {known && (
              <div className="flex h-8 min-w-0 items-center gap-1">
                {known.name && known.username && <span className="min-w-0 truncate text-subhead font-medium text-fg-2">@{known.username}</span>}
                <Pressable
                  aria-label={s.common.copy}
                  onClick={() => void copy(String(user.id)).then(() => haptic("success"))}
                  className={cn(
                    "flex h-7 shrink-0 items-center gap-1.5 rounded-full px-2 text-meta text-fg-3 transition-colors duration-150 active:bg-surface-2",
                    !(known.name && known.username) && "-ml-2",
                  )}
                >
                  <span className="font-mono tabular-nums">{user.id}</span>
                  <Copy size={12} strokeWidth={2} aria-hidden className="shrink-0" />
                </Pressable>
              </div>
            )}
          </div>
        </Glass>
        {known && (known.username || known.repo) && (
          <div className="mt-4 flex gap-2">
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
              <Button icon={FolderGit2} {...repo} className="min-w-0 flex-1">
                {known.repo}
              </Button>
            )}
          </div>
        )}
      </div>
    </>
  );
}

function Stats({ user }: { user: Known }) {
  const { s, num, lang } = useI18n();
  const member = useQuery({ ...summaryOptions(), select: (data) => data.team.find((item) => item.id === user.id) ?? null, enabled: user.admin }).data;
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
      {user.joined_at && <p className="px-4 py-3 text-meta text-fg-2">{s.admin.joined(new Date(user.joined_at).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" }))}</p>}
      {user.admin && member !== undefined && (
        <div className="flex min-w-0 items-center gap-2 px-4 py-3">
          {member?.fingerprint ? (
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
      )}
    </Group>
  );
}

function Moderate({ user }: { user: Known }) {
  const { s, lang } = useI18n();
  const client = useQueryClient();
  const [banning, setBanning] = useState(false);
  const [reason, setReason] = useState("");
  const [purge, setPurge] = useState(false);
  const known = { already_banned: s.admin.alreadyBanned, cannot_ban_admin: s.admin.cannotBanAdmin, not_banned: s.admin.notBanned };
  const settle = (next: UserInfo) => {
    haptic("success");
    client.setQueryData(userOptions(user.id).queryKey, next);
    void refresh(client);
  };
  const ban = useMutation({
    mutationFn: () => admin.ban(user.id, { reason: reason.trim() || undefined, purge }),
    onSuccess: (next) => {
      settle(next);
      if (purge) for (const key of ["feed", "collections", "developer", "profile", "search", "module", "collection", "comments"]) void client.invalidateQueries({ queryKey: [key] });
      setBanning(false);
      setReason("");
      setPurge(false);
    },
    onError: (failure) => {
      if (failure instanceof ApiError && failure.detail === "cannot_ban_admin") void refresh(client);
    },
  });
  const unban = useMutation({ mutationFn: () => admin.unban(user.id), onSuccess: settle });
  const error = problem(unban.error, known);
  if (user.admin) return null;
  return (
    <>
      {user.banned ? (
        <Group>
          <div className="p-4">
            <p className="text-meta font-medium text-bad">
              {user.banned_at ? s.admin.bannedSince(new Date(user.banned_at).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" })) : s.admin.banSection}
            </p>
            <p className={user.ban_reason ? "mt-2 rounded-sm bg-surface-2 px-3 py-2 text-subhead text-fg-2 wrap-anywhere whitespace-pre-line" : "mt-1 text-subhead text-fg-3"}>
              {user.ban_reason ?? s.admin.noReason}
            </p>
            {error && (
              <p role="alert" className="mt-3 text-center text-meta text-bad">
                {error}
              </p>
            )}
            <Button block icon={UserRoundCheck} busy={unban.isPending} className="mt-4" onClick={() => unban.mutate()}>
              {s.admin.unban}
            </Button>
          </div>
        </Group>
      ) : (
        <Button
          variant="danger"
          block
          icon={UserRoundX}
          onClick={() => {
            haptic("light");
            ban.reset();
            setBanning(true);
          }}
        >
          {s.admin.ban}
        </Button>
      )}
      <ConfirmSheet
        open={banning}
        onClose={() => setBanning(false)}
        title={s.admin.banTitle(who(user))}
        action={s.admin.ban}
        busy={ban.isPending}
        error={problem(ban.error, known)}
        onConfirm={() => ban.mutate()}
      >
        <TextArea label={s.admin.reason} value={reason} onChange={setReason} maxLength={500} rows={3} />
        <div className="mt-3 flex items-center gap-3 rounded-md bg-surface p-3 surface-ring">
          <div className="min-w-0 flex-1">
            <p className="text-body font-medium">{s.admin.purge}</p>
            <p className="text-meta text-fg-3">{s.admin.purgeHint}</p>
          </div>
          <Switch checked={purge} onChange={setPurge} label={s.admin.purge} />
        </div>
      </ConfirmSheet>
    </>
  );
}

export function UserScreen({ id }: { id: number }) {
  const { s } = useI18n();
  const allowed = useMe((me) => me.admin).data;
  const reveal = useReveal(`admin-user-${id}`);
  const banned = useRef<HTMLElement>(null);
  const user = useQuery({ ...userOptions(id), ...useLive(15_000), enabled: Boolean(allowed) });
  const data = user.data;

  if (!data) {
    if (!user.isError) return <Screen />;
    const gone = user.error instanceof ApiError && user.error.status === 404;
    return <Screen>{gone ? <EmptyState fill icon={UserRoundX} title={s.admin.notFound} /> : <Failure fill error={user.error} onRetry={() => user.refetch()} />}</Screen>;
  }

  const known = data.known ? data : null;
  const jump = () => {
    haptic("light");
    banned.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  return (
    <Screen>
      <Hero user={data} onBan={jump} />
      {known ? (
        <>
          <RevealItem active={reveal} index={0}>
            <div className="mt-6">
              <Stats user={known} />
            </div>
          </RevealItem>
          {!known.admin && (
            <RevealItem active={reveal} index={1}>
              <section ref={banned} className="mt-6 scroll-mt-(--head)">
                {known.banned && <h2 className="mb-2 flex h-6 items-center px-3 text-subhead font-medium text-fg-2">{s.admin.banSection}</h2>}
                <Moderate user={known} />
              </section>
            </RevealItem>
          )}
          {known.admin && (
            <Section title={s.admin.actions} className="mt-6">
              <LogList actor={known.id} active self={known.id} empty={s.admin.noActions} />
            </Section>
          )}
        </>
      ) : (
        <EmptyState className="mt-6 min-h-40 rounded-2xl bg-surface surface-ring" icon={UserRoundX} title={s.admin.unknownUser} />
      )}
    </Screen>
  );
}
