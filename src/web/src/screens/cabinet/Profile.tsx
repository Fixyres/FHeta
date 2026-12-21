import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Clock, FolderGit2, Link2Off, LogOut, X } from "lucide-react";
import { type ComponentProps, type ReactNode, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import type { MyBind, RepoMember } from "@/lib/types";
import { nav } from "@/nav/store";
import { useChange } from "@/screens/bind/change";
import { declined } from "@/screens/bind/repo";
import { useRemoval } from "@/screens/cabinet/removal";
import { Button } from "@/ui/Button";
import { Avatar } from "@/ui/Img";
import { Group, GroupRow } from "@/ui/Group";
import { Sheet } from "@/ui/Sheet";

function Status({ bad, children }: { bad?: boolean; children: ReactNode }) {
  const Icon = bad ? X : Clock;
  return (
    <span className={cn("flex items-center gap-1", bad && "text-bad")}>
      <Icon size={12} strokeWidth={2.25} aria-hidden className="shrink-0" />
      <span className="min-w-0 truncate">{children}</span>
    </span>
  );
}

type RowProps = ComponentProps<typeof GroupRow> & { name: string; caption: ReactNode; marked?: boolean; opens?: boolean; action?: ReactNode };

function RepoRow({ name, caption, marked, opens, action, ...props }: RowProps) {
  return (
    <div className={cn("flex items-center gap-2", action && "pr-2")}>
      <GroupRow {...props} className="min-w-0 flex-1 px-4 py-3">
        <span className={cn("grid size-10 shrink-0 place-items-center rounded-sm transition-colors duration-150", marked ? "bg-accent text-ink" : "bg-surface-2 text-fg-2")}>
          <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-footnote text-fg-3">{caption}</span>
          <span className="block text-body font-medium wrap-anywhere">{name}</span>
        </span>
        {opens && <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />}
      </GroupRow>
      {action}
    </div>
  );
}

type Props = { repo: string | null | undefined; bind: MyBind | undefined; shared: RepoMember[]; current?: string; select: (repo: string) => void };

export function Profile({ repo, bind, shared, current, select }: Props) {
  const { s } = useI18n();
  const me = useMe();
  const user = telegramUser();
  const name = user ? [user.first_name, user.last_name].filter(Boolean).join(" ") : me.data?.name;
  const username = user ? user.username : me.data?.username;
  const change = bind?.binding ? bind.pending : null;
  const refused = bind?.binding && !bind.pending ? declined(bind) : null;
  const waiting = bind?.pending ?? null;
  const lost = bind && !waiting ? declined(bind) : null;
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
  const { ask, sheet } = useRemoval();
  const [changing, setChanging] = useState(false);
  const swap = useChange(bind, () => setChanging(false));
  const several = shared.length + (repo ? 1 : 0) > 1;
  const pick = (name: string) => {
    if (name === current) return;
    haptic("select");
    select(name);
  };
  const open = () => {
    haptic("light");
    if (bind) setChanging(true);
    else nav.push({ name: "bind" });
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
        <RepoRow
          name={repo}
          caption={change ? <Status>{s.bind.changePending}</Status> : refused ? <Status bad>{s.bind.changeDeclined}</Status> : shared.length ? s.bind.owner : s.bind.linked}
          marked={several && current === repo}
          opens={current === repo}
          onClick={() => {
            if (current !== repo) return pick(repo);
            open();
          }}
          action={
            <Button
              variant="ghost"
              icon={Link2Off}
              aria-label={s.cabinet.unlink}
              onClick={() => {
                haptic("light");
                drop.reset();
                setTarget(repo);
                setUnlinking(true);
              }}
            />
          }
        />
      )}
      {shared.map((item) => (
        <RepoRow
          key={item.id}
          name={item.repo}
          caption={s.bind.coauthor}
          marked={several && current === item.repo}
          aria-pressed={current === item.repo}
          onClick={() => pick(item.repo)}
          action={<Button variant="ghost" icon={LogOut} aria-label={s.bind.leave} onClick={() => ask(item)} />}
        />
      ))}
      {repo === null && (
        waiting || lost ? (
          <RepoRow
            name={(waiting ?? lost)!.repo}
            caption={waiting ? <Status>{s.bind.pendingTitle}</Status> : <Status bad>{lost!.status === "revoked" ? s.bind.revokedTitle : s.bind.rejectedTitle}</Status>}
            opens
            onClick={open}
          />
        ) : (
          <GroupRow onClick={open} className="px-4 py-3">
            <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg-2">
              <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-body font-medium">{s.bind.connect}</span>
              <span className="block text-footnote text-fg-3">{s.bind.connectHint}</span>
            </span>
            <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
          </GroupRow>
        )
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
      {sheet}
      <Sheet open={changing} onClose={() => setChanging(false)} title={swap.title}>
        {swap.lead && <p className="text-center text-subhead text-fg-2 text-balance">{swap.lead}</p>}
        <div className={cn(swap.lead && "mt-4")}>{swap.body}</div>
      </Sheet>
    </Group>
  );
}
