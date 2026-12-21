import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronRight, FolderGit2, LogOut, UserMinus } from "lucide-react";
import { useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { problem } from "@/lib/problem";
import { haptic } from "@/lib/telegram";
import type { MyBind, RepoMember } from "@/lib/types";
import { useProfile } from "@/screens/admin/Link";
import { Button } from "@/ui/Button";
import { Group, GroupRow } from "@/ui/Group";
import { Avatar } from "@/ui/Img";
import { Section } from "@/ui/Section";

function Member({ member, remove }: { member: RepoMember; remove: () => void }) {
  const { s } = useI18n();
  const link = useProfile(null, member.username, member.uid);
  return (
    <div className="flex items-center gap-2 pr-2">
      <GroupRow {...link} className="min-w-0 flex-1 px-4 py-3">
        <Avatar src={member.photo} name={member.name || member.username} size={32} />
        <span className="min-w-0 flex-1 truncate text-subhead font-medium">{member.name || (member.username ? `@${member.username}` : "FHeta")}</span>
        <ChevronRight size={16} aria-hidden className="shrink-0 text-fg-3" />
      </GroupRow>
      <Button variant="ghost" icon={UserMinus} aria-label={s.bind.removeMember} onClick={remove} />
    </div>
  );
}

type Props = { repo?: string | null; team: RepoMember[]; current?: string; select: (repo: string) => void };

export function RepoTeam({ repo, team, current, select }: Props) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [target, setTarget] = useState<RepoMember | null>(null);
  const members = team.filter((m) => m.owned);
  const shared = team.filter((m) => !m.owned);
  const active = shared.find((m) => m.repo === current);
  const action = target?.owned ? s.bind.removeMember : s.bind.leave;
  const remove = useMutation({
    mutationFn: (item: RepoMember) => api.removeMember(item.id),
    onSuccess: (_, item) => {
      haptic("success");
      setTarget(null);
      client.setQueryData<MyBind>(["bind"], (old) => old && { ...old, team: old.team?.filter((m) => m.id !== item.id) });
      if (!item.owned) {
        client.removeQueries({ queryKey: ["developer", item.repo] });
        client.removeQueries({ queryKey: ["stats", item.repo] });
      }
      void client.invalidateQueries({ queryKey: ["bind"] });
    },
    onError: () => void client.invalidateQueries({ queryKey: ["bind"] }),
  });
  const confirm = (item: RepoMember) => {
    remove.reset();
    setTarget(item);
  };
  return (
    <>
      {shared.length > 0 && (
        <Section title={s.admin.countRepos} className="mt-5">
          <Group>
            {[...(repo ? [repo] : []), ...shared.map((m) => m.repo)].map((name) => (
              <GroupRow key={name} aria-pressed={current === name} className="px-4 py-3" onClick={() => {
                haptic("select");
                select(name);
              }}>
                <FolderGit2 size={20} aria-hidden className="shrink-0 text-fg-2" />
                <span className="min-w-0 flex-1">
                  <span className="block text-subhead font-medium wrap-anywhere">{name}</span>
                  <span className="block text-footnote text-fg-2">{repo === name ? s.bind.owner : s.bind.coauthor}</span>
                </span>
                {current === name && <Check size={18} aria-hidden className="shrink-0 text-good" />}
              </GroupRow>
            ))}
          </Group>
          {active && (
            <div className="mt-2 flex items-center gap-2 pl-2">
              <span className="min-w-0 flex-1 text-footnote text-fg-2">{s.bind.access}</span>
              <Button size="sm" variant="ghost" icon={LogOut} onClick={() => confirm(active)}>{s.bind.leave}</Button>
            </div>
          )}
        </Section>
      )}
      {members.length > 0 && current === repo && (
        <Section title={s.bind.coauthors} className="mt-5">
          <Group>
            {members.map((member) => <Member key={member.id} member={member} remove={() => confirm(member)} />)}
          </Group>
        </Section>
      )}
      <ConfirmSheet
        open={!!target}
        title={action}
        text={target && target.owned ? [target.name, target.username && `@${target.username}`, target.repo].filter(Boolean).join(" · ") : target?.repo}
        action={action}
        busy={remove.isPending}
        error={problem(remove.error)}
        onClose={() => setTarget(null)}
        onConfirm={() => target && remove.mutate(target)}
      />
    </>
  );
}
