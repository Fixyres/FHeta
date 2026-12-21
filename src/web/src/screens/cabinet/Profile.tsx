import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Clock, FolderGit2, Link2Off, X } from "lucide-react";
import { useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { intent } from "@/lib/intent";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import type { MyBind } from "@/lib/types";
import { usePrerender } from "@/nav/prerender";
import { nav } from "@/nav/store";
import { declined } from "@/screens/bind/repo";
import { Avatar } from "@/ui/Img";
import { Group, GroupRow } from "@/ui/Group";

export function Profile({ repo, bind, viewingShared }: { viewingShared: boolean; repo: string | null | undefined; bind: MyBind | undefined }) {
  const { s } = useI18n();
  const me = useMe();
  const user = telegramUser();
  const name = user ? [user.first_name, user.last_name].filter(Boolean).join(" ") : me.data?.name;
  const username = user ? user.username : me.data?.username;
  const change = bind?.binding ? bind.pending : null;
  const refused = bind?.binding && !bind.pending ? declined(bind) : null;
  const client = useQueryClient();
  const [unlinking, setUnlinking] = useState(false);
  const [target, setTarget] = useState("");
  const drop = useMutation({
    mutationFn: api.dropRepo,
    onSuccess: () => {
      haptic("success");
      setUnlinking(false);
      client.setQueryData<MyBind>(["bind"], (old) => old && { ...old, binding: null, team: old.team?.filter((m) => !m.owned) });
      void client.invalidateQueries({ queryKey: ["bind"] });
      void client.invalidateQueries({ queryKey: ["me"] });
      void client.invalidateQueries({ queryKey: ["developer"] });
      void client.invalidateQueries({ queryKey: ["profile", target.toLowerCase()] });
    },
  });
  const ref = usePrerender("bind", () => ({ name: "bind" }));
  const open = () => {
    haptic("light");
    nav.push({ name: "bind" });
  };
  return (
    <Group>
      <div className="flex items-center gap-3 p-4">
        <Avatar src={me.data?.photo ?? user?.photo_url} name={name} size={56} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-headline font-semibold">{name}</p>
          {username && <p className="truncate text-subhead text-fg-2">@{username}</p>}
        </div>
      </div>
      {repo && (
        <GroupRow ref={ref} onClick={open} {...intent(() => void nav.prepare({ name: "bind" }), 90, () => nav.discard({ name: "bind" }))} className="px-4 py-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg-2">
            <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-footnote text-fg-3">{s.bind.linked}</span>
            <span className="block text-body font-medium wrap-anywhere">{repo}</span>
            {(change || refused) && (
              <span className="mt-1 flex items-start gap-1 text-footnote text-fg-2">
                {change ? <Clock size={12} strokeWidth={2.25} aria-hidden className="mt-0.5 shrink-0" /> : <X size={12} strokeWidth={2.25} aria-hidden className="mt-0.5 shrink-0 text-bad" />}
                <span className="min-w-0 wrap-break-word">{change ? s.bind.changePending(change.repo) : refused && s.bind.changeDeclined(refused.repo)}</span>
              </span>
            )}
          </span>
          <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
        </GroupRow>
      )}
      {repo && !viewingShared && (
        <GroupRow
          onClick={() => {
            haptic("light");
            drop.reset();
            setTarget(repo);
            setUnlinking(true);
          }}
          className="px-4 py-3 text-bad"
        >
          <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2">
            <Link2Off size={20} strokeWidth={1.75} aria-hidden />
          </span>
          <span className="min-w-0 flex-1 truncate text-body font-medium">{s.cabinet.unlink}</span>
        </GroupRow>
      )}
      {repo === null && (
        <GroupRow ref={ref} onClick={open} {...intent(() => void nav.prepare({ name: "bind" }), 90, () => nav.discard({ name: "bind" }))} className="px-4 py-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg-2">
            <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-body font-medium">{bind?.pending ? bind.pending.repo : s.bind.connect}</span>
            {bind?.pending ? (
              <span className="mt-1 flex items-center gap-1 text-footnote text-fg-2">
                <Clock size={12} strokeWidth={2.25} aria-hidden className="shrink-0" />
                <span className="min-w-0 truncate">{s.bind.pendingTitle}</span>
              </span>
            ) : (
              <span className="block text-footnote text-fg-3">{s.bind.connectHint}</span>
            )}
          </span>
          <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
        </GroupRow>
      )}
      <ConfirmSheet
        open={unlinking}
        onClose={() => setUnlinking(false)}
        title={s.cabinet.unlinkTitle(target)}
        text={s.cabinet.unlinkText}
        action={s.cabinet.unlink}
        busy={drop.isPending}
        error={problem(drop.error, { not_bound: s.admin.notBound })}
        onConfirm={() => drop.mutate()}
      />
    </Group>
  );
}
