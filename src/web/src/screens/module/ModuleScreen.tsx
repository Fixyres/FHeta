import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, PackageX, Share } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { type ReactNode, startTransition, useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { CollectSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { InstallButton } from "@/blocks/InstallButton";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { moduleOptions, ratingOptions } from "@/lib/queries";
import { cast } from "@/lib/rating";
import { share } from "@/lib/share";
import { haptic } from "@/lib/telegram";
import type { ModuleCard, ModuleDetail, Rating, Vote } from "@/lib/types";
import type { ModuleTab } from "@/nav/routes";
import { Screen } from "@/nav/Screen";
import { About } from "@/screens/module/About";
import { Changes, History, Source } from "@/screens/module/Code";
import { Comments } from "@/screens/module/comments/Comments";
import { Composer } from "@/screens/module/comments/Composer";
import { useComments } from "@/screens/module/comments/useComments";
import { Hero } from "@/screens/module/Hero";
import { Slide } from "@/ui/Slide";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Panes } from "@/ui/Panes";
import { Pending } from "@/ui/Pending";
import { Sheet } from "@/ui/Sheet";
import { Segmented } from "@/ui/Segmented";
import { VotePair } from "@/ui/VotePair";

type Pane = Exclude<ModuleTab, "diff" | "code">;

function RevisionSlide({ active, offset, children }: { active: boolean; offset: number; children: ReactNode }) {
  const scroll = useRef({ top: 0, left: 0 });
  const restore = useCallback((node: HTMLDivElement | null) => {
    if (!node) return;
    if (scroll.current.top) node.scrollTop = scroll.current.top;
    if (scroll.current.left) {
      const table = node.querySelector<HTMLElement>(".code");
      if (table) table.scrollLeft = scroll.current.left;
    }
    return () => {
      scroll.current = { top: node.scrollTop, left: node.querySelector<HTMLElement>(".code")?.scrollLeft ?? 0 };
    };
  }, []);

  return (
    <Slide active={active} offset={offset} className="absolute inset-0">
      {active && (
        <div ref={restore} className="no-scrollbar h-full overflow-y-auto overscroll-contain px-4 pb-4">
          {children}
        </div>
      )}
    </Slide>
  );
}

export function ModuleScreen({ id, tab, card }: { id: string; tab?: ModuleTab; card?: ModuleCard }) {
  const { s, num } = useI18n();
  const client = useQueryClient();
  const deep = tab === "diff" || tab === "code";
  const first = deep ? "history" : (tab ?? "comments");
  const [pane, setPane] = useState<Pane>(first);
  const [view, setView] = useState<{ pane: Pane; previous: Pane }>({ pane: first, previous: first });
  const [picked, setPicked] = useState<string | null>(deep ? "" : null);
  const [sheetPane, setSheetPane] = useState<"diff" | "code">(tab === "code" ? "code" : "diff");
  const [lone, setLone] = useState(false);
  const [collecting, setCollecting] = useState(false);
  const [composer, setComposer] = useState(0);
  const comments = useComments({ kind: "module", id });
  const settled = useDeferredValue(true, false);

  const module = useQuery({ ...moduleOptions(id), placeholderData: card });

  const rating = useQuery(ratingOptions(id));

  useEffect(() => {
    api.view(id).catch(() => undefined);
  }, [id]);

  const data = module.data;
  const latest = module.isPlaceholderData ? "" : (module.data as ModuleDetail | undefined)?.revision;
  const installRevision = picked || latest;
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
    { value: "comments", label: s.module.comments },
    { value: "history", label: s.module.history },
  ];
  const order = tabs.map((item) => item.value);

  const missing = module.error instanceof ApiError && module.error.status === 404;
  const writing = Boolean(data) && pane === "comments";

  const open = (next: Pane) => {
    setPane(next);
    startTransition(() => setView((current) => ({ pane: next, previous: current.pane })));
  };

  const pick = (revision: string, oldest: boolean) => {
    setLone(oldest);
    setSheetPane(oldest ? "code" : "diff");
    setPicked(revision);
  };

  const historyActive = view.pane === "history" && picked === null && !collecting;
  const content = {
    comments: (view.pane === "comments" || view.previous === "comments") && <Comments target={{ kind: "module", id }} state={comments} spacer={composer} />,
    history: useMemo(
      () => (view.pane === "history" || view.previous === "history") && <History id={id} active={historyActive} onPick={pick} />,
      [id, view, historyActive],
    ),
  };

  return (
    <Screen footer={<AnimatePresence>{writing && <Composer key="composer" state={comments} onHeight={setComposer} />}</AnimatePresence>}>
      {data && <Backdrop src={data.banner ?? data.icon} />}
      <div className="relative">
        {module.isPending && <Pending />}
        {module.isError && !data && (missing ? <EmptyState fill icon={PackageX} title={s.common.nothing} /> : <Failure fill error={module.error} onRetry={() => module.refetch()} />)}
        {data && (
          <>
            <Hero module={data} />
            <div className="relative mt-4 grid grid-cols-1 gap-2">
              <InstallButton target={{ module_id: data.id }} modules={[data.id]} label={s.module.install} done={s.module.installed} />
              <div className="flex items-center gap-2">
                <VotePair
                  likes={score.likes}
                  dislikes={score.dislikes}
                  vote={score.my_vote}
                  onVote={vote}
                  format={num}
                  labels={{ like: s.module.like, dislike: s.module.dislike }}
                />
                <Button icon={Bookmark} aria-label={s.module.toCollection} className="ml-auto" onClick={() => setCollecting(true)} />
                <Button
                  icon={Share}
                  aria-label={s.common.share}
                  onClick={() => {
                    haptic("light");
                    share("module", data.id, data.name);
                  }}
                />
              </div>
            </div>
            {settled && (
              <>
                <About module={data} />
                <Segmented block className="mt-6" value={pane} options={tabs} onChange={open} />
                <Panes order={order} view={{ ...view, visited: order }} content={content} className="mt-4" />
              </>
            )}
            <CollectSheet module={data} open={collecting} onClose={() => setCollecting(false)} />
            <Sheet
              tall
              open={picked !== null}
              onClose={() => setPicked(null)}
              head={
                !lone && (
                <Segmented
                  block
                  value={sheetPane}
                  options={[
                    { value: "diff", label: s.module.diff },
                    { value: "code", label: s.module.code },
                  ]}
                  onChange={setSheetPane}
                />
                )
              }
              footer={
                installRevision && <InstallButton target={{ module_id: id, revision: installRevision }} modules={[id]} label={s.module.pick} done={s.module.picked} />
              }
            >
              <div className="relative min-h-0 flex-1 overflow-clip">
                {(lone ? (["code"] as const) : (["diff", "code"] as const)).map((item) => {
                  const active = picked !== null && item === sheetPane;
                  return (
                    <RevisionSlide key={item} active={active} offset={item === "diff" ? -24 : 24}>
                      {item === "diff" ? <Changes id={id} revision={picked || undefined} /> : <Source module={data} revision={picked || undefined} />}
                    </RevisionSlide>
                  );
                })}
              </div>
            </Sheet>
          </>
        )}
      </div>
    </Screen>
  );
}
