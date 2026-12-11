import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, CircleAlert, FolderGit2, Pencil, RotateCcw, ShieldCheck, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { type FormEvent, type ReactNode, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { type PairState, RepoPair } from "@/blocks/RepoPair";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import { useMe } from "@/lib/queries";
import { haptic, telegramUser } from "@/lib/telegram";
import type { BindRequest, MyBind } from "@/lib/types";
import { RepoCard } from "@/screens/bind/RepoCard";
import { declined, normalizeRepo, useMyBind } from "@/screens/bind/repo";
import { Button } from "@/ui/Button";
import { TextField } from "@/ui/Field";

function Heading({ title, lead }: { title: string; lead?: string | null }) {
  return (
    <div className="text-center">
      <h1 className="text-title font-semibold tracking-tight text-balance">{title}</h1>
      {lead && <p className="mx-auto mt-2 max-w-80 text-subhead text-fg-2 text-balance">{lead}</p>}
    </div>
  );
}

function update(client: ReturnType<typeof useQueryClient>, patch: Partial<MyBind>) {
  client.setQueryData<MyBind>(["bind"], (old) => ({ binding: null, pending: null, latest: null, ...old, ...patch }));
}

type Message = { kind: "error" | "preview" | "hint"; content: ReactNode };

function Form({ initial, binding, onSent, onBack }: { initial: string; binding: BindRequest | null; onSent: () => void; onBack?: () => void }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [value, setValue] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const repo = normalizeRepo(value);
  const same = Boolean(repo && binding && repo.toLowerCase() === binding.repo.toLowerCase());
  const send = useMutation({
    mutationFn: api.bind,
    meta: { quiet: true },
    onSuccess: (request) => {
      haptic("success");
      update(client, { pending: request });
      onSent();
    },
    onError: (failure) => {
      const known: Record<string, string> = {
        invalid_repo: s.bind.invalid,
        repo_not_found: s.bind.notFound,
        repo_already_yours: s.bind.yours,
        bind_rate_limited: s.bind.limited,
      };
      const text = failure instanceof ApiError && failure.detail ? known[failure.detail] : undefined;
      haptic("error");
      if (text) setError(text);
    },
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!repo || same || send.isPending) return;
    send.mutate(repo);
  };

  const message: Message = error
    ? { kind: "error", content: error }
    : same
      ? { kind: "error", content: s.bind.yours }
      : repo
        ? {
            kind: "preview",
            content: (
              <>
                <span className="text-fg-3">github.com/</span>
                <span className="font-medium text-fg">{repo}</span>
              </>
            ),
          }
        : { kind: "hint", content: value.trim() ? s.bind.unknown : s.bind.formats };

  const Mark = message.kind === "error" ? CircleAlert : message.kind === "preview" ? Check : null;

  return (
    <form onSubmit={submit} className="w-full">
      <Heading title={binding ? s.bind.changeTitle : s.bind.title} lead={binding ? s.bind.changeLead(binding.repo) : s.bind.lead} />
      <TextField
        className="mt-8"
        value={value}
        onChange={(next) => {
          setValue(next);
          setError(null);
        }}
        invalid={message.kind === "error"}
        placeholder={s.bind.placeholder}
        aria-label={s.bind.placeholder}
        inputMode="url"
        enterKeyHint="send"
        autoCapitalize="off"
        maxLength={300}
        leading={<FolderGit2 size={20} strokeWidth={1.75} aria-hidden className="shrink-0" />}
        trailing={
          <AnimatePresence initial={false}>
            {value && (
              <motion.button
                type="button"
                aria-label={s.common.cancel}
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8 }}
                transition={tween(duration.fast)}
                onClick={() => {
                  setValue("");
                  setError(null);
                }}
                className="relative grid size-7 shrink-0 touch-manipulation place-items-center rounded-full bg-surface-2 text-fg-2"
              >
                <X size={14} strokeWidth={2.5} aria-hidden />
              </motion.button>
            )}
          </AnimatePresence>
        }
      />
      <div aria-live="polite" className="relative mt-2 min-h-10 text-meta">
        <AnimatePresence initial={false}>
          <motion.p
            key={message.kind}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={tween(duration.fast)}
            className={cn("absolute inset-x-0 top-0 clamp-2 px-2 text-center wrap-anywhere", message.kind === "error" ? "text-bad" : "text-fg-3")}
          >
            {Mark && <Mark size={16} strokeWidth={2} aria-hidden className={cn("mr-1.5 inline-block align-[-3px]", message.kind === "preview" && "text-good")} />}
            {message.content}
          </motion.p>
        </AnimatePresence>
      </div>
      <Button type="submit" variant="primary" block busy={send.isPending} disabled={!repo || same} className="mt-2">
        {s.bind.submit}
      </Button>
      {onBack && (
        <Button variant="ghost" block onClick={onBack} className="mt-2">
          {s.common.cancel}
        </Button>
      )}
      <p className="mt-4 flex items-center justify-center gap-2 text-footnote text-fg-3">
        <ShieldCheck size={14} strokeWidth={2} aria-hidden className="shrink-0" />
        {s.bind.manual}
      </p>
    </form>
  );
}

function Pending({ request, onChange }: { request: BindRequest; onChange: () => void }) {
  const { s, ago } = useI18n();
  const client = useQueryClient();
  const cancel = useMutation({
    mutationFn: api.unbind,
    meta: { quiet: true },
    onSuccess: () => {
      haptic("success");
      update(client, { pending: null });
    },
    onError: (failure) => {
      if (failure instanceof ApiError && failure.status === 404) update(client, { pending: null });
      else haptic("error");
    },
  });
  return (
    <div className="w-full">
      <Heading title={s.bind.pendingTitle} lead={s.bind.pendingLead} />
      <RepoCard className="mt-8" repo={request.repo} url={request.url} label={s.bind.open} meta={s.bind.sentAgo(ago(request.created_at))} />
      <div className="mt-4 grid grid-cols-1 gap-2">
        <Button block icon={Pencil} onClick={onChange}>
          {s.bind.change}
        </Button>
        <Button
          variant="ghost"
          block
          busy={cancel.isPending}
          className="text-bad"
          onClick={() => cancel.mutate()}
        >
          {s.bind.cancel}
        </Button>
      </div>
    </div>
  );
}

function Declined({ request, onRetry }: { request: BindRequest; onRetry: () => void }) {
  const { s, ago } = useI18n();
  const revoked = request.status === "revoked";
  return (
    <div className="w-full">
      <Heading title={revoked ? s.bind.revokedTitle : s.bind.rejectedTitle} lead={revoked ? s.bind.revokedLead(request.repo) : null} />
      <RepoCard className="mt-8" repo={request.repo} url={request.url} label={s.bind.open} meta={ago(request.decided_at ?? request.created_at)}>
        {!revoked && (
          <div className="mt-3 rounded-sm bg-surface-2 px-3 py-2">
            <p className="text-footnote text-fg-3">{s.cabinet.reason}</p>
            <p className={cn("text-subhead wrap-anywhere whitespace-pre-line", request.reason ? "text-fg" : "text-fg-3")}>{request.reason ?? s.bind.noReason}</p>
          </div>
        )}
      </RepoCard>
      <Button variant="primary" block icon={RotateCcw} onClick={onRetry} className="mt-4">
        {s.bind.retry}
      </Button>
    </div>
  );
}

export function BindFlow({ root }: { root?: boolean }) {
  const bind = useMyBind();
  const me = useMe();
  const user = telegramUser();
  const [draft, setDraft] = useState<string | null>(null);
  const data = bind.data;
  const gone = data ? declined(data) : null;
  const view = !data ? "loading" : draft !== null || (!data.pending && !gone) ? "form" : data.pending ? "pending" : "declined";
  const state: PairState = view === "pending" ? "wait" : view === "declined" ? "declined" : "link";

  let body: ReactNode = <div aria-busy className="h-64" />;
  if (data && view === "form") {
    body = (
      <Form
        initial={draft ?? ""}
        binding={data.binding}
        onSent={() => setDraft(null)}
        onBack={draft !== null && (data.pending || gone) ? () => setDraft(null) : undefined}
      />
    );
  } else if (data?.pending && view === "pending") {
    body = <Pending request={data.pending} onChange={() => setDraft("")} />;
  } else if (gone && view === "declined") {
    body = <Declined request={gone} onRetry={() => setDraft(gone.repo)} />;
  }

  if (bind.isError && !data) return <Failure fill error={bind.error} onRetry={() => bind.refetch()} />;

  return (
    <div
      className={cn(
        "mx-auto flex w-full max-w-96 flex-col items-center justify-center py-4",
        root ? "min-h-[calc(100dvh-var(--safe-top)-var(--floor)-var(--dock)-100px)]" : "min-h-[calc(100dvh-var(--safe-top)-var(--floor)-60px)]",
      )}
    >
      <RepoPair state={state} photo={me.data?.photo ?? user?.photo_url} name={user?.first_name ?? me.data?.name} />
      <div className="mt-6 w-full">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={view}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={tween(duration.base)}
            className="w-full"
          >
            {body}
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
