import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban, ChevronRight, UserRoundCheck, UserRoundX } from "lucide-react";
import { type Ref, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { DecisionNote } from "@/blocks/DecisionNote";
import { useI18n } from "@/i18n";
import { ApiError, admin } from "@/lib/api";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import type { UserInfo, Who } from "@/lib/types";
import { useTarget } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { refresh, useLive, userOptions } from "@/screens/admin/queries";
import { Button } from "@/ui/Button";
import { TextArea } from "@/ui/Field";
import { Group } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { Switch } from "@/ui/Switch";

type Known = Extract<UserInfo, { known: true }>;

function Banner({ by, at }: { by: Who; at: string | null }) {
  const { s, lang } = useI18n();
  const link = useTarget({ kind: "user", id: by.id });
  return (
    <Pressable
      {...link}
      className="glass-flat relative flex w-full items-center gap-3 rounded-full py-1.5 pr-3 pl-1.5 text-left transition-colors duration-150 active:bg-surface-3"
    >
      <span className="relative shrink-0">
        <Avatar src={by.photo} name={who(by)} size={40} />
        <span className="absolute -right-1 -bottom-1 grid size-[18px] place-items-center rounded-full bg-bad text-ink ring-2 ring-card">
          <Ban size={11} strokeWidth={3} aria-hidden />
        </span>
      </span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-subhead font-medium">{who(by)}</span>
        <span className="block truncate text-footnote text-fg-3 tabular-nums">
          <span className="text-bad">{s.admin.bannedBy}</span>
          {at && ` · ${new Date(at).toLocaleDateString(lang, { day: "numeric", month: "long", year: "numeric" })}`}
        </span>
      </span>
      <ChevronRight size={18} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
    </Pressable>
  );
}

function Moderate({ user }: { user: Known }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [banning, setBanning] = useState(false);
  const [reason, setReason] = useState("");
  const [purge, setPurge] = useState(false);
  const known = { already_banned: s.admin.alreadyBanned, cannot_ban_admin: s.admin.cannotBanAdmin, not_banned: s.admin.notBanned };
  const settle = (next: UserInfo) => {
    haptic("success");
    client.setQueryData(userOptions(user.id).queryKey, next);
    void refresh(client);
    void client.invalidateQueries({ queryKey: ["profile"] });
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
  return (
    <>
      {user.banned ? (
        <Group>
          <div className="p-4">
            {user.banned_by && <Banner by={user.banned_by} at={user.banned_at} />}
            {user.ban_reason && <DecisionNote accepted={false} text={user.ban_reason} />}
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

export function Banning({ user, ref }: { user: Known; ref?: Ref<HTMLElement> }) {
  return (
    <section ref={ref} className="mt-6 scroll-mt-(--head)">
      <Moderate user={user} />
    </section>
  );
}

export function ProfileBan({ query }: { query: string }) {
  const allowed = useMe((me) => me.admin).data;
  const user = useQuery({ ...userOptions(query), ...useLive(15_000), enabled: Boolean(allowed) }).data;
  if (!allowed || !user?.known || user.admin || telegramUser()?.id === user.id) return null;
  return <Banning user={user} />;
}

