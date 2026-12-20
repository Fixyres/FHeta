import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserRoundCheck, UserRoundX } from "lucide-react";
import { type Ref, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { useI18n } from "@/i18n";
import { ApiError, admin } from "@/lib/api";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import type { UserInfo } from "@/lib/types";
import { who } from "@/screens/admin/Person";
import { refresh, useLive, userOptions } from "@/screens/admin/queries";
import { Button } from "@/ui/Button";
import { TextArea } from "@/ui/Field";
import { Group } from "@/ui/Group";
import { Switch } from "@/ui/Switch";

type Known = Extract<UserInfo, { known: true }>;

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

export function Banning({ user, ref }: { user: Known; ref?: Ref<HTMLElement> }) {
  const { s } = useI18n();
  return (
    <section ref={ref} className="mt-6 scroll-mt-(--head)">
      {user.banned && <h2 className="mb-2 flex h-6 items-center px-3 text-subhead font-medium text-fg-2">{s.admin.banSection}</h2>}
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

