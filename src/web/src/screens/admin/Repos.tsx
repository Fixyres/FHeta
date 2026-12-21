import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, BadgeCheck, Ellipsis, FolderGit2, Link2Off, Plus, Search, Trash2, UserRound } from "lucide-react";
import { type FormEvent, memo, useDeferredValue, useMemo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin } from "@/lib/api";
import { problem } from "@/lib/problem";
import { haptic, tg } from "@/lib/telegram";
import type { AdminRepo } from "@/lib/types";
import { useProfile } from "@/screens/admin/Link";
import { refresh, reposOptions, useLive } from "@/screens/admin/queries";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { TextField } from "@/ui/Field";
import { Pending } from "@/ui/Pending";
import { Group, GroupRow } from "@/ui/Group";
import { Sheet } from "@/ui/Sheet";

type Step = "disable" | "unlink";

function RepoSheet({ repo, open, onClose }: { repo: AdminRepo | null; open: boolean; onClose: () => void }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const profile = useProfile(repo?.bound ? repo.name : null, null);
  const [step, setStep] = useState<Step | null>(null);
  const [shown, setShown] = useState(open);
  if (open !== shown) {
    setShown(open);
    if (open) setStep(null);
  }
  const act = useMutation({
    mutationFn: (next: Step) => (next === "disable" ? admin.disableRepo : admin.unlinkRepo)(repo!.name),
    onSuccess: () => {
      haptic("success");
      onClose();
      void refresh(client);
    },
  });
  const close = () => {
    onClose();
    act.reset();
  };
  const error = problem(act.error, { not_bound: s.admin.notBound, repo_not_found: s.admin.repoNotFound });
  const title = !repo ? "" : step === "disable" ? s.admin.disableTitle(repo.name) : step === "unlink" ? s.admin.unlinkTitle(repo.name) : repo.name;
  return (
    <Sheet open={open} onClose={close}>
      <h2 className="mt-1 text-center text-headline font-semibold text-balance wrap-anywhere">{title}</h2>
      {step && <p className="mt-2 text-center text-subhead text-fg-2 text-balance">{step === "disable" ? s.admin.disableText : s.admin.unlinkText}</p>}
      {error && (
        <p role="alert" className="mt-3 text-center text-meta text-bad">
          {error}
        </p>
      )}
      <div className="mt-4 grid grid-cols-1 gap-2">
        {step ? (
          <>
            <Button variant="danger" block busy={act.isPending} onClick={() => act.mutate(step)}>
              {step === "disable" ? s.admin.disable : s.admin.unlink}
            </Button>
            <Button variant="secondary" block onClick={() => setStep(null)}>
              {s.common.cancel}
            </Button>
          </>
        ) : (
          repo && (
            <>
              <Button
                block
                icon={ArrowUpRight}
                onClick={() => {
                  haptic("light");
                  tg.openLink(`${import.meta.env.VITE_GITHUB_URL}/${repo.name}`);
                }}
              >
                {s.admin.github}
              </Button>
              {repo.bound && (
                <Button
                  block
                  icon={UserRound}
                  {...profile}
                  onClick={() => {
                    onClose();
                    void profile.onClick();
                  }}
                >
                  {s.admin.developerProfile}
                </Button>
              )}
              {repo.bound && (
                <Button variant="danger" block icon={Link2Off} onClick={() => setStep("unlink")}>
                  {s.admin.unlink}
                </Button>
              )}
              {repo.enabled && (
                <Button variant="danger" block icon={Trash2} onClick={() => setStep("disable")}>
                  {s.admin.disable}
                </Button>
              )}
            </>
          )
        )}
      </div>
    </Sheet>
  );
}

export const Repos = memo(function Repos({ active }: { active: boolean }) {
  const { s, ago } = useI18n();
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const [filter, setFilter] = useState("");
  const [picked, setPicked] = useState<AdminRepo | null>(null);
  const [open, setOpen] = useState(false);
  const needle = useDeferredValue(filter.trim().toLowerCase());
  const list = useQuery({ ...reposOptions(), ...useLive(15_000, active) });
  const add = useMutation({
    mutationFn: admin.addRepo,
    onSuccess: () => {
      haptic("success");
      setDraft("");
      void refresh(client);
    },
  });
  const error = problem(add.error, { repo_not_found: s.admin.repoNotFound, repo_exists: s.admin.repoExists, invalid_repo: s.admin.invalidRepo, repo_ignored: s.admin.repoIgnored });
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (draft.trim() && !add.isPending) add.mutate(draft.trim());
  };
  const rows = useMemo(() => {
    const shown = list.data?.filter((repo) => !needle || repo.name.toLowerCase().includes(needle)) ?? [];
    return shown.map((repo) => (
      <div key={repo.name} className="flex items-center [contain-intrinsic-size:auto_88px] nth-[n+9]:[content-visibility:auto]">
        <GroupRow
          className="min-w-0 flex-1 p-3"
          onClick={() => {
            haptic("light");
            tg.openLink(`${import.meta.env.VITE_GITHUB_URL}/${repo.name}`);
          }}
        >
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5">
              <span className="text-body font-medium wrap-anywhere">{repo.name}</span>
              {repo.official && <BadgeCheck size={16} strokeWidth={2} role="img" aria-label={s.common.official} className="shrink-0 text-fg-2" />}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-meta text-fg-2 tabular-nums">
              <span>{[s.common.moduleCount(repo.modules), repo.files !== null && s.admin.files(repo.files)].filter(Boolean).join(" · ")}</span>
              {!repo.enabled && <Badge tone="bad">{s.admin.off}</Badge>}
              {repo.bound && <Badge tone="good">{s.admin.bound}</Badge>}
            </div>
            {repo.crawled_at && <p className="text-meta text-fg-3">{s.admin.crawled(ago(repo.crawled_at))}</p>}
          </div>
        </GroupRow>
        <Button
          variant="ghost"
          icon={Ellipsis}
          className="mr-1 rounded-full active:bg-surface-2"
          aria-label={`${s.admin.repoActions} · ${repo.name}`}
          onClick={() => {
            haptic("light");
            setPicked(repo);
            setOpen(true);
          }}
        />
      </div>
    ));
  }, [list.data, needle, s, ago]);
  return (
    <>
      <form onSubmit={submit} className="flex gap-2">
        <TextField
          className="min-w-0 flex-1"
          value={draft}
          onChange={(next) => {
            setDraft(next);
            if (add.isError) add.reset();
          }}
          invalid={Boolean(error)}
          placeholder={s.admin.repoAdd}
          aria-label={s.admin.repoAdd}
          inputMode="url"
          autoCapitalize="off"
          maxLength={300}
          leading={<FolderGit2 size={18} strokeWidth={1.75} aria-hidden className="shrink-0 max-[360px]:hidden" />}
        />
        <Button type="submit" variant="primary" icon={Plus} aria-label={s.admin.add} busy={add.isPending} disabled={!draft.trim()} />
      </form>
      {error && (
        <p role="alert" className="mt-2 px-1 text-meta text-bad">
          {error}
        </p>
      )}
      <TextField
        className="mt-3"
        value={filter}
        onChange={setFilter}
        placeholder={s.admin.repoSearch}
        aria-label={s.admin.repoSearch}
        autoCapitalize="off"
        maxLength={140}
        leading={<Search size={18} strokeWidth={2} aria-hidden className="shrink-0" />}
      />
      <div className="mt-3">
        {list.isPending && <Pending />}
        {list.isError && <Failure error={list.error} onRetry={() => list.refetch()} />}
        {list.data && !rows.length && <EmptyState className="min-h-40 rounded-2xl bg-surface surface-ring" icon={FolderGit2} title={needle ? s.common.nothing : s.admin.noRepos} />}
        {rows.length > 0 && <Group>{rows}</Group>}
      </div>
      <RepoSheet repo={picked} open={open} onClose={() => setOpen(false)} />
    </>
  );
});
