import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, FolderGit2, X } from "lucide-react";
import { memo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin } from "@/lib/api";
import { problem } from "@/lib/problem";
import { haptic } from "@/lib/telegram";
import type { AdminBind } from "@/lib/types";
import { RepoCard } from "@/screens/bind/RepoCard";
import { Chip, PersonLink, UserChip, useTarget } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { bindsOptions, refresh, useLive } from "@/screens/admin/queries";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { TextArea } from "@/ui/Field";
import { BanMark } from "@/ui/BanMark";
import { Avatar } from "@/ui/Img";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { Segmented } from "@/ui/Segmented";

function Rival({ rival }: { rival: AdminBind["target"]["rivals"][number] }) {
  const { s } = useI18n();
  const link = useTarget({ kind: "user", id: rival.user.id });
  return (
    <Pressable flat {...link} className="flex min-w-0 items-center gap-2 rounded-sm bg-surface-2 px-2 py-1.5 text-left text-meta transition-colors duration-150 active:bg-surface-3">
      <Avatar src={rival.user.photo} name={who(rival.user)} size={24} />
      <span className="min-w-0 flex-1 truncate">{who(rival.user)}</span>
      {rival.user.banned && <BanMark />}
      <span className="shrink-0 text-fg-3">{s.admin.status(rival.status)}</span>
    </Pressable>
  );
}

const Card = memo(function Card({ bind }: { bind: AdminBind }) {
  const { s, ago } = useI18n();
  const client = useQueryClient();
  const [reason, setReason] = useState("");
  const decide = useMutation({
    mutationFn: (approve: boolean) => admin.decideBind(bind.id, { approve, reason: reason.trim() || undefined }),
    onSuccess: () => {
      haptic("success");
      setReason("");
      void refresh(client);
    },
  });
  const error = problem(decide.error, { own_bind: s.admin.ownBind });
  const owner = bind.target.owner;
  const rivals = bind.target.rivals.filter((rival) => rival.id !== bind.id);
  const other = bind.binding && bind.binding.repo.toLowerCase() !== bind.repo.toLowerCase() ? bind.binding.repo : null;
  return (
    <div className="rounded-2xl bg-surface p-3 surface-ring [contain-intrinsic-size:auto_220px] [content-visibility:auto]">
      <PersonLink
        inset
        person={bind.user}
        banned={bind.user.banned}
        trailing={<span className="shrink-0 self-start text-meta text-fg-3 tabular-nums">{ago(bind.created_at)}</span>}
      />
      <RepoCard className="mt-3 bg-surface-2" repo={bind.repo} url={bind.url} label={s.bind.open} />
      {owner && owner.id !== bind.user.id && (
        <div className="mt-2 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 px-1 text-meta text-warn">
          <span className="shrink-0">{s.admin.boundTo}</span>
          <UserChip person={owner} />
        </div>
      )}
      {other && (
        <div className="mt-2 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 px-1 text-meta text-warn">
          <span className="shrink-0">{s.admin.hasRepo}</span>
          <Chip target={{ kind: "repo", repo: other, bound: true }} label={other} icon={FolderGit2} />
        </div>
      )}
      {rivals.length > 0 && (
        <div className="mt-3">
          <p className="px-1 text-footnote font-medium text-fg-3">{s.admin.rivals}</p>
          <div className="mt-1 grid grid-cols-1 gap-1">
            {rivals.map((rival) => (
              <Rival key={rival.id} rival={rival} />
            ))}
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-3 text-center text-meta text-bad">
          {error}
        </p>
      )}
      {bind.status === "pending" && bind.own ? (
        <p className="mt-3 rounded-sm bg-surface-2 px-3 py-2 text-center text-subhead text-fg-2 text-balance">{s.admin.ownBind}</p>
      ) : bind.status === "pending" ? (
        <>
          <TextArea className="mt-3" value={reason} onChange={setReason} placeholder={s.admin.reasonOptional} aria-label={s.admin.reasonOptional} maxLength={500} rows={1} />
          <div className="mt-2 grid grid-cols-2 gap-2">
            <Button variant="good" icon={Check} busy={decide.isPending && decide.variables} disabled={decide.isPending} onClick={() => decide.mutate(true)}>
              {s.admin.approve}
            </Button>
            <Button variant="danger" icon={X} busy={decide.isPending && !decide.variables} disabled={decide.isPending} onClick={() => decide.mutate(false)}>
              {s.admin.reject}
            </Button>
          </div>
        </>
      ) : (
        <div className="mt-3 flex min-w-0 items-center gap-2 px-1">
          <Badge tone={({ pending: "neutral", approved: "good", rejected: "bad", cancelled: "neutral", replaced: "neutral", revoked: "warn" } as const)[bind.status]}>{s.admin.status(bind.status)}</Badge>
          {bind.decided_by && (
            <span className="flex min-w-0 items-center gap-1.5 text-meta text-fg-2">
              <span className="shrink-0">{s.admin.decidedBy}</span>
              <UserChip person={{ ...bind.decided_by, username: null }} className="min-w-0 shrink" />
            </span>
          )}
          {bind.decided_at && <span className="ml-auto shrink-0 text-meta text-fg-3 tabular-nums">{ago(bind.decided_at)}</span>}
        </div>
      )}
    </div>
  );
});

export const Binds = memo(function Binds({ active }: { active: boolean }) {
  const { s } = useI18n();
  const [state, setState] = useState<"pending" | "decided">("pending");
  const list = useQuery({ ...bindsOptions(state), ...useLive(state === "pending" ? 5000 : 15_000, active) });
  return (
    <>
      <Segmented
        block
        value={state}
        onChange={setState}
        options={[
          { value: "pending", label: s.admin.pending },
          { value: "decided", label: s.admin.decided },
        ]}
      />
      <div className="mt-3">
        {list.isPending && <Pending />}
        {list.isError && <Failure error={list.error} onRetry={() => list.refetch()} />}
        {list.data && !list.data.length && <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" icon={FolderGit2} title={s.admin.noBinds} />}
        {list.data && list.data.length > 0 && (
          <div className="grid grid-cols-1 gap-2">
            {list.data.map((bind) => (
              <Card key={bind.id} bind={bind} />
            ))}
          </div>
        )}
      </div>
    </>
  );
});
