import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, PackageX, Share } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { type RefObject, startTransition, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { CollectSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { InstallButton } from "@/blocks/InstallButton";
import { ModuleModeration, RemoveButton } from "@/blocks/Moderation";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { duration } from "@/lib/motion";
import { moduleOptions, ratingOptions } from "@/lib/queries";
import { cast } from "@/lib/rating";
import { share } from "@/lib/share";
import { useStaged } from "@/lib/idle";
import { haptic } from "@/lib/telegram";
import type { ModuleCard, Rating, Vote } from "@/lib/types";
import { useForeground } from "@/nav/layer";
import type { ModuleTab } from "@/nav/routes";
import { Screen } from "@/nav/Screen";
import { About } from "@/screens/module/About";
import { History } from "@/screens/module/Code";
import { Comments } from "@/screens/module/comments/Comments";
import { Composer, useSpacer } from "@/screens/module/comments/Composer";
import { useComments } from "@/screens/module/comments/useComments";
import { Hero } from "@/screens/module/Hero";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Panes } from "@/ui/Panes";
import { Pending } from "@/ui/Pending";
import { Segmented } from "@/ui/Segmented";
import { VotePair } from "@/ui/VotePair";

type Pane = Exclude<ModuleTab, "diff" | "code">;

function Viewed({ id }: { id: string }) {
  const foreground = useForeground();
  const done = useRef(false);
  useEffect(() => {
    if (!foreground || done.current) return;
    const timer = setTimeout(() => {
      done.current = true;
      api.view(id).catch(() => undefined);
    }, duration.slow * 1000 + 120);
    return () => clearTimeout(timer);
  }, [id, foreground]);
  return null;
}

function Collect({ module, control, onToggle }: { module: ModuleCard; control: RefObject<(open: boolean) => void>; onToggle: (open: boolean) => void }) {
  const [open, setOpen] = useState(false);
  useLayoutEffect(() => {
    control.current = (value) => {
      setOpen(value);
      onToggle(value);
    };
  }, [control, onToggle]);
  return <CollectSheet module={module} open={open} onClose={() => control.current(false)} />;
}

export function ModuleScreen({ id, tab, card }: { id: string; tab?: ModuleTab; card?: ModuleCard }) {
  const { s, num } = useI18n();
  const client = useQueryClient();
  const deep = tab === "diff" || tab === "code";
  const first = deep ? "history" : (tab ?? "comments");
  const [pane, setPane] = useState<Pane>(first);
  const [view, setView] = useState<{ pane: Pane; previous: Pane }>({ pane: first, previous: first });
  const [collecting, setCollecting] = useState(false);
  const collect = useRef<(open: boolean) => void>(() => {});
  const shown = useRef(first);
  shown.current = pane;
  const toggle = useCallback((value: boolean) => {
    if (!value || shown.current === "history") setCollecting(value);
  }, []);
  const spacer = useSpacer();
  const comments = useComments({ kind: "module", id });
  const stage = useStaged(8);

  const module = useQuery({ ...moduleOptions(id), placeholderData: card });

  const rating = useQuery(ratingOptions(id));

  const data = module.data;
  const score: Rating = rating.data ?? { likes: data?.likes ?? 0, dislikes: data?.dislikes ?? 0, my_vote: null };

  const vote = async (value: Vote) => {
    haptic("light");
    const before = score;
    void client.cancelQueries({ queryKey: ["rating", id] });
    client.setQueryData<Rating>(["rating", id], cast(before, value));
    try {
      client.setQueryData<Rating>(["rating", id], await api.rate(id, cast(before, value).my_vote));
    } catch {
      client.setQueryData<Rating>(["rating", id], before);
      haptic("error");
    }
  };

  const tabs: { value: Pane; label: string }[] = [
    { value: "comments", label: s.common.comments },
    { value: "history", label: s.module.history },
  ];
  const order = tabs.map((item) => item.value);

  const missing = module.error instanceof ApiError && module.error.status === 404;
  const writing = Boolean(data) && pane === "comments";

  const open = (next: Pane) => {
    setPane(next);
    startTransition(() => setView((current) => ({ pane: next, previous: current.pane })));
  };

  const header = useMemo(
    () =>
      data && (
        <>
          <Hero module={data} />
          <div className="relative mt-4 grid grid-cols-1 gap-2">
            <InstallButton target={{ module_id: data.id }} modules={[data.id]} label={s.common.install} done={s.module.installed} />
            <div className="flex items-center gap-2">
              <VotePair
                likes={score.likes}
                dislikes={score.dislikes}
                vote={score.my_vote}
                onVote={vote}
                format={num}
                labels={{ like: s.common.like, dislike: s.common.dislike }}
              />
              <Button icon={Bookmark} aria-label={s.module.toCollection} className="ml-auto" onClick={() => collect.current(true)} />
              <Button
                icon={Share}
                aria-label={s.common.share}
                onClick={() => {
                  haptic("light");
                  share("module", data.id, data.name);
                }}
              />
              <RemoveButton target={{ kind: "module", id: data.id, name: data.name, repo: data.owner?.repo ?? null }} />
            </div>
          </div>
        </>
      ),
    [data, score.likes, score.dislikes, score.my_vote, s, num],
  );

  const content = {
    comments: <Comments target={{ kind: "module", id }} state={comments} spacer={spacer} limit={stage >= 8 ? undefined : (stage - 2) * 4 + 4} />,
    history: data && stage >= 3 && (
      <History
        key={id}
        module={data}
        active={pane === "history" && !collecting}
        visible={view.pane === "history" || view.previous === "history"}
        deep={deep ? tab : undefined}
      />
    ),
  };

  return (
    <Screen footer={<AnimatePresence>{writing && <Composer key="composer" state={comments} onHeight={spacer.set} />}</AnimatePresence>}>
      <Viewed id={id} />
      {data && <Backdrop src={data.banner ?? data.icon} />}
      <div className="relative">
        {module.isPending && <Pending />}
        {module.isError && !data && (missing ? <EmptyState fill icon={PackageX} title={s.common.nothing} /> : <Failure fill error={module.error} onRetry={() => module.refetch()} />)}
        {data && (
          <>
            {header}
            {stage >= 1 && <About module={data} />}
            {stage >= 1 && <ModuleModeration id={id} />}
            {stage >= 2 && (
              <>
                <Segmented block className="mt-6" value={pane} options={tabs} onChange={open} />
                <Panes order={order} view={{ ...view, visited: order }} content={content} className="mt-4" />
              </>
            )}
            <Collect module={data} control={collect} onToggle={toggle} />
          </>
        )}
      </div>
    </Screen>
  );
}
