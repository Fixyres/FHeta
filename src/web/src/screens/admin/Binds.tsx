import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronRight, FolderGit2, UserPlus, X } from "lucide-react";
import { memo, useEffect, useRef, useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin } from "@/lib/api";
import { duration, prefersReduced } from "@/lib/motion";
import { problem } from "@/lib/problem";
import { haptic } from "@/lib/telegram";
import type { AdminBind } from "@/lib/types";
import { RepoCard } from "@/screens/bind/RepoCard";
import { Chip, PersonLink, useTarget } from "@/screens/admin/Link";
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
import { Queues, type QueueProps, useQueue } from "@/screens/admin/Queues";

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
          title={s.bind.transferTitle}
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

function Outcome({ status }: { status: AdminBind["status"] }) {
  const { s } = useI18n();
  if (status === "shared") return <Badge tone="good" icon={UserPlus}>{s.bind.coauthor}</Badge>;
  if (status === "approved") return <Badge tone="good" icon={Check}>{s.bind.owner}</Badge>;
  if (status === "rejected") return <Badge tone="bad" icon={X}>{s.admin.status(status)}</Badge>;
  return <Badge>{s.admin.status(status === "unlinked" ? "revoked" : status)}</Badge>;
}

function Resolution({ bind }: { bind: AdminBind }) {
  const { s, ago } = useI18n();
  const admin = bind.decided_by;
  const link = useTarget(admin ? { kind: "user", id: admin.id } : null);
  if (!admin && !bind.reason && !bind.decided_at) return null;
  return (
    <div className="mt-3 px-1">
      <div className="flex items-center justify-between gap-2">
        {admin && (
          <Pressable
            {...link}
            aria-label={`${s.admin.decidedBy} · ${who(admin)}`}
            className="-my-1 -ml-1 flex min-w-0 items-center gap-2 rounded-full p-1 pr-2 transition-colors duration-150 active:bg-surface-2"
          >
            <Avatar src={admin.photo} name={who(admin)} size={24} />
            <span className="truncate text-meta font-medium">{who(admin)}</span>
            <ChevronRight size={14} strokeWidth={2} aria-hidden className="shrink-0 text-fg-3" />
          </Pressable>
        )}
        {bind.decided_at && <time dateTime={bind.decided_at} className="shrink-0 text-footnote text-fg-3 tabular-nums">{ago(bind.decided_at)}</time>}
      </div>
      {bind.reason && (
        <p className="mt-1.5 text-subhead text-fg-2 wrap-anywhere whitespace-pre-wrap">
          <span className="sr-only">{bind.status === "rejected" ? s.admin.reason : s.admin.note}: </span>
          {bind.reason}
        </p>
      )}
    </div>
  );
}

const Card = memo(function Card({ bind }: { bind: AdminBind }) {
  const { s, ago } = useI18n();
  const owner = bind.target.owner;
  const rivals = bind.target.rivals.filter((rival) => rival.id !== bind.id);
  const other = bind.binding && bind.binding.repo.toLowerCase() !== bind.repo.toLowerCase() ? bind.binding.repo : null;
  return (
    <div data-bind={bind.id} className="rounded-2xl bg-surface p-3 surface-ring [contain-intrinsic-size:auto_220px] nth-[n+9]:[content-visibility:auto]">
      <PersonLink
        inset
        person={bind.user}
        banned={bind.user.banned}
        trailing={
          bind.status === "pending" ? (
            <span className="shrink-0 self-start text-meta text-fg-3 tabular-nums">{ago(bind.created_at)}</span>
          ) : (
            <span className="shrink-0" title={s.bind.sentAgo(ago(bind.created_at))}>
              <Outcome status={bind.status} />
            </span>
          )
        }
      />
      <div className="mt-3 overflow-hidden rounded-xl bg-surface-2 surface-ring">
        <RepoCard inset repo={bind.repo} url={bind.url} label={s.bind.open} />
        {owner && owner.id !== bind.user.id && <Owner owner={owner} />}
      </div>
      {other && (
        <div className="mt-2 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 px-1 text-meta text-fg-2">
          <span className="shrink-0">{s.admin.hasRepo}</span>
          <Chip target={{ kind: "repo", repo: other }} label={other} icon={FolderGit2} />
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
        <Resolution bind={bind} />
      )}
    </div>
  );
});

export const Binds = memo(function Binds({ active, jump }: { active: boolean; jump: { id?: number; decided: boolean } | null }) {
  const client = useQueryClient();
  const box = useRef<HTMLDivElement>(null);
  const { view, select } = useQueue();
  useEffect(() => {
    if (!jump) return;
    const resolved = client.getQueryData(bindsOptions("decided").queryKey)?.some((item) => item.id === jump.id);
    select(jump.decided || resolved ? "decided" : "pending");
    const timer = setTimeout(() => {
      const card = box.current?.querySelector<HTMLElement>(`[data-bind="${jump.id}"]`);
      (card ?? box.current)?.scrollIntoView({ block: card ? "center" : "start", behavior: prefersReduced() ? "instant" : "smooth" });
    }, prefersReduced() ? 0 : duration.slow * 1000);
    return () => clearTimeout(timer);
  }, [client, jump, select]);
  return (
    <div ref={box}>
      <Queues active={active} list={List} view={view} select={select} />
    </div>
  );
});

const List = memo(function List({ state, active }: QueueProps) {
  const { s } = useI18n();
  const list = useQuery({ ...bindsOptions(state), ...useLive(state === "pending" ? 5000 : 15_000, active) });
  return (
    <>
      {list.isPending && <Pending />}
      {list.isError && <Failure error={list.error} onRetry={() => list.refetch()} />}
      {list.data && !list.data.length && <EmptyState className="min-h-40 rounded-2xl bg-surface surface-ring" icon={FolderGit2} title={s.admin.noBinds} />}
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
