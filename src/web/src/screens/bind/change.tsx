import { ArrowDown, ArrowUpRight, Clock, FolderGit2, Pencil, RotateCcw, X } from "lucide-react";
import { type ReactNode, useState } from "react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { haptic, tg } from "@/lib/telegram";
import type { BindRequest, MyBind } from "@/lib/types";
import { declined } from "@/screens/bind/repo";
import { useCancel, useRequest } from "@/screens/bind/request";
import { Verdict } from "@/screens/bind/Verdict";
import { Button } from "@/ui/Button";
import { WaitNotice } from "@/ui/WaitNotice";

const marks = { form: ArrowDown, wait: Clock, declined: X };

function Side({ caption, lit, action, request, leave, children }: { caption: string; lit?: boolean; action?: ReactNode; request?: BindRequest; leave?: () => void; children?: ReactNode }) {
  return (
    <>
      <div className="flex min-h-18 items-center gap-3 py-3.5 pr-2 pl-4">
        <span className={cn("grid size-10 shrink-0 place-items-center rounded-sm transition-colors duration-150", lit ? "bg-accent text-ink" : "bg-surface-2 text-fg-2")}>
          <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <span className="block truncate text-footnote text-fg-3">{caption}</span>
          {request ? <span className="block text-body font-medium wrap-anywhere">{request.repo}</span> : children}
        </div>
        {request ? <Open request={request} /> : action}
      </div>
      {request && (request.reason || (request.status === "rejected" && request.judge)) && (
        <div className="px-4 pb-4">
          <Verdict request={request} leave={leave} />
        </div>
      )}
    </>
  );
}

function Open({ request }: { request: BindRequest }) {
  const { s } = useI18n();
  return (
    <Button
      variant="ghost"
      icon={ArrowUpRight}
      aria-label={`${s.bind.open} · ${request.repo}`}
      onClick={() => {
        haptic("light");
        tg.openLink(request.url);
      }}
    />
  );
}

function Swap({ binding, mark, leave, children }: { binding: BindRequest | null; mark: keyof typeof marks; leave?: () => void; children: ReactNode }) {
  const { s } = useI18n();
  const Mark = marks[mark];
  return (
    <div className="rounded-xl bg-surface surface-ring">
      {binding && (
        <>
          <Side caption={s.bind.now} request={binding} leave={leave} />
          <div aria-hidden className="relative h-px">
            <span className="absolute inset-y-0 right-0 left-17 bg-hair" />
            <span className={cn("absolute top-1/2 left-6 grid size-6 -translate-y-1/2 place-items-center rounded-full bg-surface-2 surface-ring", mark === "declined" ? "text-bad" : "text-fg-2")}>
              <Mark size={14} strokeWidth={2.25} />
            </span>
          </div>
        </>
      )}
      {children}
    </div>
  );
}

function Form({ initial, binding, leave, onSent, onBack }: { initial: string; binding: BindRequest | null; leave?: () => void; onSent: () => void; onBack?: () => void }) {
  const { s } = useI18n();
  const { value, change, submit, repo, limit, error, busy, ready } = useRequest(initial, binding, onSent);
  return (
    <form onSubmit={submit}>
      <Swap binding={binding} mark="form" leave={leave}>
        <Side
          caption={binding ? s.bind.next : s.bind.repo}
          lit={Boolean(repo) && !error}
          action={value && <Button variant="ghost" icon={X} aria-label={s.common.cancel} onClick={() => change("")} />}
        >
          <input
            value={value}
            onChange={(event) => change(event.target.value)}
            placeholder={s.bind.placeholder}
            aria-label={binding ? s.bind.next : s.bind.repo}
            aria-invalid={Boolean(error) || undefined}
            inputMode="url"
            enterKeyHint="send"
            autoCapitalize="off"
            autoComplete="off"
            autoCorrect="off"
            spellCheck={false}
            maxLength={300}
            className="block w-full bg-transparent text-input font-medium text-fg outline-none placeholder:font-normal placeholder:text-fg-3"
          />
        </Side>
      </Swap>
      <div className="relative mt-3 min-h-5 text-center text-meta">
        <WaitNotice limit={limit} className="inset-y-0" />
        <p aria-live="polite" aria-hidden={limit.visible} className={cn("transition-opacity duration-150 text-balance", error ? "text-bad" : "text-fg-3", limit.visible && "opacity-0")}>
          {error ?? (value.trim() ? !repo && s.bind.unknown : s.bind.linkHint)}
        </p>
      </div>
      <div className="mt-3 grid grid-cols-1 gap-2">
        <Button type="submit" variant="primary" block busy={busy} disabled={!ready}>
          {s.bind.submit}
        </Button>
        {onBack && (
          <Button block onClick={onBack}>
            {s.common.cancel}
          </Button>
        )}
      </div>
    </form>
  );
}

export function useChange(data: MyBind | undefined, leave?: () => void) {
  const { s, ago } = useI18n();
  const cancel = useCancel();
  const [draft, setDraft] = useState<string | null>(null);
  if (!data) return { title: s.bind.connect, body: <div aria-busy className="h-48" /> };
  const { binding, pending } = data;
  const refused = declined(data);
  if (draft === null && pending) {
    return {
      title: s.bind.pendingTitle,
      lead: s.bind.pendingLead,
      body: (
        <>
          <Swap binding={binding} mark="wait" leave={leave}>
            <Side caption={s.bind.sentAgo(ago(pending.created_at))} request={pending} />
          </Swap>
          <div className="mt-4 grid grid-cols-1 gap-2">
            <Button block icon={Pencil} onClick={() => setDraft("")}>
              {s.bind.change}
            </Button>
            <Button variant="danger" block busy={cancel.isPending} onClick={() => cancel.mutate()}>
              {s.bind.cancel}
            </Button>
          </div>
        </>
      ),
    };
  }
  if (draft === null && refused) {
    const revoked = refused.status === "revoked";
    return {
      title: revoked ? s.bind.revokedTitle : s.bind.rejectedTitle,
      lead: revoked ? s.bind.revokedLead(refused.repo) : binding ? s.bind.stays(binding.repo) : undefined,
      body: (
        <>
          <Swap binding={binding} mark="declined" leave={leave}>
            <Side caption={s.bind.sentAgo(ago(refused.created_at))} request={refused} leave={leave} />
          </Swap>
          <Button variant="primary" block icon={RotateCcw} className="mt-4" onClick={() => setDraft(refused.repo)}>
            {s.bind.retry}
          </Button>
        </>
      ),
    };
  }
  return {
    title: binding ? s.bind.change : s.bind.connect,
    lead: binding ? s.bind.changeLead(binding.repo) : s.bind.lead,
    body: <Form initial={draft ?? ""} binding={binding} leave={leave} onSent={() => setDraft(null)} onBack={draft !== null ? () => setDraft(null) : undefined} />,
  };
}
