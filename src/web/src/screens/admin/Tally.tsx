import { ChevronDown } from "lucide-react";
import { memo, useMemo, useState } from "react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { duration, easing } from "@/lib/motion";
import { haptic } from "@/lib/telegram";
import type { AdminReview, Voter, Who } from "@/lib/types";
import { useProfile, useTarget } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { VoteRow } from "@/screens/admin/VoteRow";
import { Avatar } from "@/ui/Img";
import { Panes } from "@/ui/Panes";
import { Pressable } from "@/ui/Pressable";

function Bar({ label, value, total, tone, expanded }: { label?: string; expanded?: boolean; value: number; total: number; tone: "good" | "bad" }) {
  return (
    <span className="block min-w-0 flex-1">
      {label && (
        <span className="mb-1.5 flex items-baseline gap-1 text-meta">
          <span className={cn("mr-auto truncate transition-colors duration-200", expanded ? "text-fg" : "text-fg-2")}>{label}</span>
          <span className="shrink-0 font-medium tabular-nums">
            {value}/{total}
          </span>
          {expanded !== undefined && (
            <ChevronDown size={15} aria-hidden className={cn("shrink-0 self-center text-fg-3 transition-[rotate,color] duration-300", expanded && "rotate-180 text-fg")} />
          )}
        </span>
      )}
      <span className="block h-1.5 overflow-hidden rounded-full bg-surface-3">
        <span
          className={cn("block h-full rounded-full transition-[width] duration-500", tone === "good" ? "bg-good" : "bg-bad")}
          style={{ width: `${Math.min(100, (value / Math.max(1, total)) * 100)}%` }}
        />
      </span>
    </span>
  );
}

type Props = { review: Pick<AdminReview, "accepts" | "needed" | "rejects" | "blocking">; className?: string };

export function Tally({ review, className }: Props) {
  return (
    <div className={cn("flex gap-4", className)}>
      <Bar value={review.accepts} total={review.needed} tone="good" />
      <Bar value={review.rejects} total={review.blocking} tone="bad" />
    </div>
  );
}

type Vote = Omit<AdminReview["votes"][number], "admin"> & { admin: Who | Voter };
type TallyReview = Pick<AdminReview, "needed" | "blocking"> & { votes: Vote[] };
type RowProps = Omit<Vote, "admin" | "at"> & { at: string | null };

function voterName(admin: Who | Voter) {
  if ("id" in admin) return who(admin);
  if (admin.name && /[\p{L}\p{N}]/u.test(admin.name)) return admin.name;
  return admin.username ? `@${admin.username}` : "FHeta";
}

const AdminVote = memo(function AdminVote({ admin, ...props }: RowProps & { admin: Who }) {
  const profile = useTarget({ kind: "user", id: admin.id });
  return <VoteRow name={who(admin)} photo={admin.photo} profile={profile} {...props} />;
});

export const Moderator = memo(function Moderator({ admin, before, ...props }: RowProps & { admin: Voter; label?: string; before?: () => void }) {
  const profile = useProfile(admin.repo, admin.username, admin.key, before);
  return <VoteRow name={voterName(admin)} photo={admin.photo} profile={profile} {...props} />;
});

type Pane = Vote["verdict"] | "preview";

function VoteList({ votes, empty, active }: { votes: Vote[]; empty: string; active: boolean }) {
  return (
    <div className="divide-y divide-hair border-t border-hair">
      {votes.map(({ admin, ...vote }, index) => (
        <div
          key={"id" in admin ? admin.id : admin.key}
          className={cn("py-3", active ? "translate-y-0" : "translate-y-1")}
          style={{
            transitionProperty: "translate",
            transitionTimingFunction: easing,
            transitionDuration: `${duration.base}s`,
            transitionDelay: active ? `${Math.min(index, 4) * 14}ms` : "0ms",
          }}
        >
          {"id" in admin ? <AdminVote admin={admin} {...vote} /> : <Moderator admin={admin} {...vote} />}
        </div>
      ))}
      {!votes.length && <p className="py-4 text-center text-meta text-fg-2">{empty}</p>}
    </div>
  );
}

export const ReviewTally = memo(function ReviewTally({ review, inset = false }: { review: TallyReview; inset?: boolean }) {
  const { s } = useI18n();
  const [view, setView] = useState<{ pane: Pane; previous: Pane }>({ pane: "preview", previous: "preview" });
  const order: Pane[] = ["accept", "preview", "reject"];
  const groups = [
    { verdict: "accept", label: s.admin.signatures, empty: s.admin.noSignatures, total: review.needed, tone: "good" },
    { verdict: "reject", label: s.admin.rejections, empty: s.admin.noRejections, total: review.blocking, tone: "bad" },
  ] as const;
  const votes = useMemo(
    () => ({
      accept: review.votes.filter((vote) => vote.verdict === "accept"),
      reject: review.votes.filter((vote) => vote.verdict === "reject"),
    }),
    [review.votes],
  );
  const toggle = (verdict: Vote["verdict"]) => {
    haptic("select");
    setView(({ pane }) => ({ pane: pane === verdict ? "preview" : verdict, previous: pane }));
  };
  return (
    <div className={inset ? "-mb-3 mt-3 border-t border-hair" : "mt-3 rounded-2xl bg-surface px-4 surface-ring"}>
      <div className="flex gap-4">
        {groups.map(({ verdict, label, total, tone }) => (
          <Pressable key={verdict} aria-expanded={view.pane === verdict} className="min-w-0 flex-1 pt-4 pb-3 text-left" onClick={() => toggle(verdict)}>
            <Bar label={label} total={total} value={votes[verdict].length} tone={tone} expanded={view.pane === verdict} />
          </Pressable>
        ))}
      </div>
      <Panes
        order={order}
        view={{ ...view, visited: order }}
        content={{
          preview: (
            <div className="flex gap-4">
              {groups.map(({ verdict, label, empty }) => (
                <Pressable
                  key={verdict}
                  aria-label={label}
                  tabIndex={-1}
                  className="flex min-w-0 flex-1 items-center -space-x-1.5 pb-4 text-left text-footnote text-fg-3"
                  onClick={() => toggle(verdict)}
                >
                  {votes[verdict].slice(0, 4).map(({ admin }) => (
                    <Avatar key={"id" in admin ? admin.id : admin.key} src={admin.photo} name={voterName(admin)} size={24} className="ring-2 ring-card" />
                  ))}
                  {votes[verdict].length > 4 && <span className="pl-3 font-medium">+{votes[verdict].length - 4}</span>}
                  {!votes[verdict].length && <span className="flex min-h-6 items-center">{empty}</span>}
                </Pressable>
              ))}
            </div>
          ),
          accept: <VoteList votes={votes.accept} active={view.pane === "accept"} empty={s.admin.noSignatures} />,
          reject: <VoteList votes={votes.reject} active={view.pane === "reject"} empty={s.admin.noRejections} />,
        }}
      />
    </div>
  );
});
