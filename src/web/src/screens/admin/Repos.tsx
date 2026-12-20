import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUpRight, BadgeCheck, ChevronRight, FolderGit2, Link2Off, Plus, Search, Trash2, UserRound } from "lucide-react";
import { type FormEvent, memo, useDeferredValue, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { admin } from "@/lib/api";
import { problem } from "@/lib/problem";
import { haptic, tg } from "@/lib/telegram";
import type { AdminRepo } from "@/lib/types";
import { nav } from "@/nav/store";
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
            <Button variant="ghost" block onClick={() => setStep(null)}>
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
                  onClick={() => {
                    haptic("light");
                    onClose();
                    nav.push({ name: "developer", repo: repo.name });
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
  const shown = list.data?.filter((repo) => !needle || repo.name.toLowerCase().includes(needle)) ?? [];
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
          leading={<FolderGit2 size={18} strokeWidth={1.75} aria-hidden className="shrink-0" />}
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
        {list.data && !shown.length && <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" icon={FolderGit2} title={needle ? s.common.nothing : s.admin.noRepos} />}
        {shown.length > 0 && (
          <Group>
            {shown.map((repo) => (
              <GroupRow
                key={repo.name}
                onClick={() => {
                  haptic("light");
                  setPicked(repo);
                  setOpen(true);
                }}
                className="p-3 [contain-intrinsic-size:auto_64px] [content-visibility:auto]"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate text-body font-medium">{repo.name}</span>
                    {repo.official && <BadgeCheck size={16} strokeWidth={2} role="img" aria-label={s.common.official} className="shrink-0 text-fg-2" />}
                  </div>
                  <p className="truncate text-meta text-fg-3 tabular-nums">
                    {[s.common.moduleCount(repo.modules), repo.files !== null && s.admin.files(repo.files), repo.crawled_at && s.admin.crawled(ago(repo.crawled_at))].filter(Boolean).join(" · ")}
                  </p>
                </div>
                {!repo.enabled && <Badge tone="bad">{s.admin.off}</Badge>}
                {repo.bound && <Badge tone="good">{s.admin.bound}</Badge>}
                <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
              </GroupRow>
            ))}
          </Group>
        )}
      </div>
      <RepoSheet repo={picked} open={open} onClose={() => setOpen(false)} />
    </>
  );
});
