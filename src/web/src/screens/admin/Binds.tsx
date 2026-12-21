import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronRight, FolderGit2, UserPlus, X } from "lucide-react";
import { memo, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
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
import { Sheet } from "@/ui/Sheet";
import { Segmented } from "@/ui/Segmented";
import { Queues, type QueueProps } from "@/screens/admin/Queues";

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

function Owner({ owner }: { owner: NonNullable<AdminBind["target"]["owner"]> }) {
  const { s } = useI18n();
  const link = useTarget({ kind: "user", id: owner.id });
  return (
    <Pressable flat {...link} className="flex w-full items-center gap-3 border-t border-hair px-3 py-2.5 text-left transition-colors active:bg-surface-3">
      <span className="grid size-10 shrink-0 place-items-center">
        <Avatar src={owner.photo} name={who(owner)} size={32} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-footnote text-fg-2">{s.bind.owner}</span>
        <span className="block truncate text-subhead font-medium">{who(owner)}</span>
      </span>
      <ChevronRight size={18} strokeWidth={1.75} aria-hidden className="mr-1 shrink-0 text-fg-3" />
    </Pressable>
  );
}

function Decision({ bind }: { bind: AdminBind }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const owner = bind.target.owner;
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [action, setAction] = useState<"approve" | "share" | "reject">(owner ? "share" : "approve");
  const [reason, setReason] = useState("");
  const rejecting = action === "reject";
  const fieldLabel = rejecting ? s.admin.reasonOptional : s.admin.commentOptional;
  const transfer = !!owner && action === "approve";
  const decide = useMutation({
    mutationFn: () =>
      admin.decideBind(bind.id, {
        approve: action === "share" ? "coauthor" : !rejecting,
        owner_id: owner?.bind_id,
        reason: reason.trim() || undefined,
      }),
    onError: () => void refresh(client),
    onSuccess: () => {
      haptic("success");
      setConfirm(false);
      setOpen(false);
      void refresh(client);
    },
  });
  const error = problem(decide.error, { own_bind: s.admin.ownBind, owner_changed: s.bind.changed });
  const show = (reject: boolean) => {
    haptic("light");
    decide.reset();
    setReason("");
    setAction(reject ? "reject" : owner ? "share" : "approve");
    setOpen(true);
  };
  return (
    <>
      <div className="mt-3 grid grid-cols-2 gap-2">
        <Button variant="primary" className="px-2 max-[350px]:text-subhead" onClick={() => show(false)} disabled={decide.isPending}>
          {s.bind.review}
        </Button>
        <Button variant="danger" className="px-2 max-[350px]:text-subhead" onClick={() => show(true)} disabled={decide.isPending}>
          {s.admin.reject}
        </Button>
      </div>
      <Sheet heavy open={open && !confirm} onClose={() => setOpen(false)} title={rejecting ? s.bind.decline : s.bind.accessTitle}>
        <div className="flex items-center gap-3 px-1 py-2">
          <Avatar src={bind.user.photo} name={who(bind.user)} size={40} />
          <div className="min-w-0 flex-1">
            <p className="truncate text-body font-semibold">{who(bind.user)}</p>
            <p className="text-meta text-fg-2 wrap-anywhere">{bind.repo}</p>
          </div>
        </div>
        {owner && !rejecting && (
          <>
            <Segmented
              block
              className="mt-3"
              value={action}
              options={[{ value: "share", label: s.bind.coauthor }, { value: "approve", label: s.bind.owner }]}
              onChange={(next) => {
                if (!decide.isPending) setAction(next);
              }}
            />
            <p className="mt-2 px-1 text-meta text-fg-2">{transfer ? s.bind.transferHint : s.bind.access}</p>
          </>
        )}
        <TextArea className="mt-4" value={reason} onChange={setReason} placeholder={fieldLabel} aria-label={fieldLabel} maxLength={500} rows={2} />
        {error && !confirm && <p role="alert" className="mt-3 text-center text-meta text-bad">{error}</p>}
        <Button
          block
          className="mt-4"
          variant={rejecting || transfer ? "danger" : "good"}
          icon={rejecting ? X : action === "share" ? UserPlus : Check}
          busy={decide.isPending}
          onClick={() => transfer ? setConfirm(true) : decide.mutate()}
        >
          {rejecting ? s.admin.reject : transfer ? s.bind.transfer : action === "share" ? s.bind.addAuthor : s.admin.approve}
        </Button>
      </Sheet>
      {owner && (
        <ConfirmSheet
          open={confirm}
          onClose={() => setConfirm(false)}
          title={s.bind.transfer}
          text={s.bind.transferHint}
          action={s.bind.transfer}
          busy={decide.isPending}
          error={error}
          onConfirm={() => decide.mutate()}
        >
          <p className="text-center text-meta text-fg-2 wrap-anywhere">{who(owner)} → {who(bind.user)}</p>
        </ConfirmSheet>
      )}
    </>
  );
}

const Card = memo(function Card({ bind }: { bind: AdminBind }) {
  const { s, ago } = useI18n();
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
      <div className="mt-3 overflow-hidden rounded-xl bg-surface-2 surface-ring">
        <RepoCard inset repo={bind.repo} url={bind.url} label={s.bind.open} />
        {owner && owner.id !== bind.user.id && <Owner owner={owner} />}
      </div>
      {other && (
        <div className="mt-2 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 px-1 text-meta text-fg-2">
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
      {bind.status === "pending" && bind.own ? (
        <p className="mt-3 rounded-sm bg-surface-2 px-3 py-2 text-center text-subhead text-fg-2 text-balance">{s.admin.ownBind}</p>
      ) : bind.status === "pending" ? (
        <Decision key={owner?.bind_id ?? "free"} bind={bind} />
      ) : (
        <div className="mt-3 flex min-w-0 items-center gap-2 px-1">
          <Badge tone={({ shared: "good", unlinked: "neutral", pending: "neutral", approved: "good", rejected: "bad", cancelled: "neutral", replaced: "neutral", revoked: "warn" } as const)[bind.status]}>{bind.status === "shared" ? s.bind.coauthor : s.admin.status(bind.status === "unlinked" ? "revoked" : bind.status)}</Badge>
          {bind.decided_by && (
            <span className="flex min-w-0 items-center gap-1.5 text-meta text-fg-2">
              <span className="shrink-0">{s.admin.decidedBy}</span>
              <UserChip person={bind.decided_by} className="min-w-0 shrink" />
            </span>
          )}
          {bind.decided_at && <span className="ml-auto shrink-0 text-meta text-fg-3 tabular-nums">{ago(bind.decided_at)}</span>}
        </div>
      )}
    </div>
  );
});

export const Binds = memo(function Binds({ active }: { active: boolean }) {
  return <Queues active={active} list={List} />;
});

const List = memo(function List({ state, active }: QueueProps) {
  const { s } = useI18n();
  const list = useQuery({ ...bindsOptions(state), ...useLive(state === "pending" ? 5000 : 15_000, active) });
  return (
    <>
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
    </>
  );
});
