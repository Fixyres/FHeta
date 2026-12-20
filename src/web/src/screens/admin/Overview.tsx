import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, KeyRound, RotateCcw } from "lucide-react";
import { useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin } from "@/lib/api";
import { problem } from "@/lib/problem";
import { haptic, telegramUser } from "@/lib/telegram";
import type { AdminPane } from "@/nav/routes";
import { PersonLink } from "@/screens/admin/Link";
import { who } from "@/screens/admin/Person";
import { refresh, summaryOptions, useLive } from "@/screens/admin/queries";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { Avatar } from "@/ui/Img";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { Group, GroupRow } from "@/ui/Group";
import { Sheet } from "@/ui/Sheet";

export function Overview({ onPane }: { onPane: (pane: AdminPane) => void }) {
  const { s, num } = useI18n();
  const client = useQueryClient();
  const summary = useQuery({ ...summaryOptions(), ...useLive(15_000) });
  const [revoking, setRevoking] = useState(false);
  const [team, setTeam] = useState(false);
  const me = telegramUser()?.id;
  const revoke = useMutation({
    mutationFn: admin.revokeKey,
    onSuccess: () => {
      haptic("success");
      setRevoking(false);
      void refresh(client);
    },
  });

  if (summary.isPending) return <Pending className="min-h-80" />;
  if (summary.isError) return <Failure error={summary.error} onRetry={() => summary.refetch()} />;
  const data = summary.data;
  const counts: { label: string; value: number; pane?: AdminPane }[] = [
    { label: s.admin.countReviews, value: data.reviews, pane: "reviews" },
    { label: s.admin.countBinds, value: data.binds, pane: "binds" },
    { label: s.admin.countModules, value: data.modules },
    { label: s.admin.countUsers, value: data.users },
    { label: s.admin.countUserbots, value: data.userbots },
    { label: s.admin.countBanned, value: data.banned, pane: "users" },
    { label: s.admin.countInstalls, value: data.installs },
    { label: s.admin.countInstalls30, value: data.installs_30d },
    { label: s.admin.likes, value: data.votes },
    { label: s.admin.comments, value: data.comments },
    { label: s.admin.collections, value: data.collections },
    { label: s.admin.countRepos, value: data.repos, pane: "repos" },
  ];

  const mine = data.team.find((member) => member.id === me);
  const keyed = data.team.filter((member) => member.key).length;

  return (
    <>
      <Group>
        <div className="grid grid-cols-3 gap-1 p-2">
          {counts.map(({ label, value, pane }) => {
            const body = (
              <>
                <p className="truncate text-title font-semibold tracking-tight tabular-nums">{num(value)}</p>
                <p className="truncate text-footnote text-fg-3">{label}</p>
              </>
            );
            return pane ? (
              <Pressable
                key={label}
                onClick={() => {
                  haptic("select");
                  onPane(pane);
                }}
                className="min-w-0 rounded-md p-2 text-left transition-colors duration-150 active:bg-surface-2"
              >
                {body}
              </Pressable>
            ) : (
              <div key={label} className="min-w-0 p-2">
                {body}
              </div>
            );
          })}
        </div>
        <p className="px-4 py-3 text-meta text-fg-2">{s.admin.quorum(data.needed, data.blocking)}</p>
        {mine && !mine.key && (
          <p className="flex items-start gap-2 px-4 py-3 text-meta text-warn">
            <KeyRound size={16} strokeWidth={1.75} aria-hidden className="mt-0.5 shrink-0" />
            {s.admin.keyMissing}
          </p>
        )}
        <GroupRow
          onClick={() => {
            haptic("light");
            setTeam(true);
          }}
          className="px-4 py-3"
        >
          <span className="flex shrink-0 -space-x-2">
            {data.team.slice(0, 5).map((member) => (
              <Avatar key={member.id} src={member.photo} name={who(member)} size={24} className="ring-2 ring-surface" />
            ))}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-body font-medium">{s.admin.team}</span>
            <span className="block truncate text-footnote text-fg-3 tabular-nums">
              {s.admin.hasKey} · {keyed}/{data.team.length}
            </span>
          </span>
          <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
        </GroupRow>
      </Group>
      <Sheet open={team} onClose={() => setTeam(false)} title={s.admin.team}>
        <div className="grid grid-cols-1 gap-2">
          {data.team.map((member) => (
            <div key={member.id} className="rounded-xl bg-surface p-3 surface-ring">
              <PersonLink inset person={member} trailing={member.id === me && <Badge>{s.admin.you}</Badge>} before={() => setTeam(false)} />
              <div className="mt-2 flex min-w-0 items-center gap-2 pl-13">
                {member.fingerprint ? (
                  <>
                    <Badge icon={KeyRound} tone="good">
                      {s.admin.hasKey}
                    </Badge>
                    <span className="min-w-0 truncate font-mono text-footnote text-fg-3">{member.fingerprint}</span>
                  </>
                ) : (
                  <Badge icon={KeyRound} tone="warn">
                    {s.admin.noKey}
                  </Badge>
                )}
              </div>
              {member.id === me && member.key && (
                <Button
                  size="sm"
                  variant="danger"
                  icon={RotateCcw}
                  block
                  className="mt-3"
                  onClick={() => {
                    setTeam(false);
                    setRevoking(true);
                  }}
                >
                  {s.admin.revokeKey}
                </Button>
              )}
            </div>
          ))}
        </div>
      </Sheet>
      <ConfirmSheet
        open={revoking}
        onClose={() => {
          setRevoking(false);
          revoke.reset();
        }}
        title={s.admin.revokeTitle}
        text={s.admin.revokeText}
        action={s.admin.revoke}
        busy={revoke.isPending}
        error={problem(revoke.error)}
        onConfirm={() => revoke.mutate()}
      />
    </>
  );
}
