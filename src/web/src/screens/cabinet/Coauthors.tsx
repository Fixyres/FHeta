import { ChevronRight, UserMinus } from "lucide-react";
import { useI18n } from "@/i18n";
import type { RepoMember } from "@/lib/types";
import { useProfile } from "@/screens/admin/Link";
import { nameOf, useRemoval } from "@/screens/cabinet/removal";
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
        <span className="min-w-0 flex-1 truncate text-subhead font-medium">{nameOf(member)}</span>
        <ChevronRight size={16} aria-hidden className="shrink-0 text-fg-3" />
      </GroupRow>
      <Button variant="ghost" icon={UserMinus} aria-label={s.bind.removeMember} onClick={remove} />
    </div>
  );
}

export function Coauthors({ members, shown }: { members: RepoMember[]; shown: boolean }) {
  const { s } = useI18n();
  const { ask, sheet } = useRemoval();
  return (
    <>
      {shown && members.length > 0 && (
        <Section title={s.bind.coauthors} className="mt-5">
          <Group>
            {members.map((member) => <Member key={member.id} member={member} remove={() => ask(member)} />)}
          </Group>
        </Section>
      )}
      {sheet}
    </>
  );
}
