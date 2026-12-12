import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, PackageX, Share } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { startTransition, useDeferredValue, useEffect, useMemo, useState } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { CollectSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { InstallButton } from "@/blocks/InstallButton";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { idle } from "@/lib/idle";
import { moduleOptions, ratingOptions } from "@/lib/queries";
import { cast } from "@/lib/rating";
import { share } from "@/lib/share";
import { haptic } from "@/lib/telegram";
import type { ModuleCard, ModuleDetail, Rating, Vote } from "@/lib/types";
import type { ModuleTab } from "@/nav/routes";
import { Screen } from "@/nav/Screen";
import { About } from "@/screens/module/About";
import { Changes, History, Source, sourceOptions } from "@/screens/module/Code";
import { Comments } from "@/screens/module/comments/Comments";
import { Composer } from "@/screens/module/comments/Composer";
import { useComments } from "@/screens/module/comments/useComments";
import { Hero, type Shown } from "@/screens/module/Hero";
import { Slide } from "@/screens/module/Slide";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { Sheet } from "@/ui/Sheet";
import { Segmented } from "@/ui/Segmented";
import { VotePair } from "@/ui/VotePair";

function cached(client: QueryClient, id: string): Shown | undefined {
  const seen = new Set<unknown>();
  const visit = (value: unknown, depth: number): Shown | undefined => {
    if (!value || typeof value !== "object" || depth > 5 || seen.has(value)) return undefined;
    seen.add(value);
    if (!Array.isArray(value) && (value as ModuleCard).id === id && "install_url" in value) return value as Shown;
    for (const item of Array.isArray(value) ? value : Object.values(value)) {
      const found = visit(item, depth + 1);
      if (found) return found;
    }
    return undefined;
  };
  const lists = new Set(["feed", "search", "picker", "collection", "profile", "developer"]);
  for (const query of client.getQueryCache().findAll({ predicate: (query) => lists.has(String(query.queryKey[0])) })) {
    const found = visit(query.state.data, 0);
    if (found) return found;
  }
  return undefined;
}

type Pane = Exclude<ModuleTab, "diff" | "code">;

export function ModuleScreen({ id, tab }: { id: string; tab?: ModuleTab }) {
  const { s, num } = useI18n();
  const client = useQueryClient();
  const deep = tab === "diff" || tab === "code";
  const first = deep ? "history" : (tab ?? "comments");
  const [pane, setPane] = useState<Pane>(first);
  const [view, setView] = useState<{ pane: Pane; previous: Pane; visited: Pane[] }>({ pane: first, previous: first, visited: [first] });
  const [picked, setPicked] = useState<string | null>(deep ? "" : null);
  const [sheetPane, setSheetPane] = useState<"diff" | "code">(tab === "code" ? "code" : "diff");
  const [lone, setLone] = useState(false);
  const [shown, setShown] = useState("");
  if (picked !== null && picked !== shown) setShown(picked);
  const [collecting, setCollecting] = useState(false);
  const [composer, setComposer] = useState(0);
  const comments = useComments({ kind: "module", id });
  const settled = useDeferredValue(true, false);

  const module = useQuery({ ...moduleOptions(id), placeholderData: () => cached(client, id) });

  const rating = useQuery(ratingOptions(id));

  useEffect(() => {
    api.view(id).catch(() => undefined);
    const timer = setTimeout(() => void client.prefetchQuery(sourceOptions(id)), 900);
    return () => clearTimeout(timer);
  }, [id, client]);

  const data = module.data;
  const latest = module.isPlaceholderData ? "" : (module.data as ModuleDetail | undefined)?.revision;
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
  const place = (pane: Pane) => tabs.findIndex((item) => item.value === pane);
  const side = (pane: Pane, from: Pane) => Math.sign(place(pane) - place(from)) * 24;

  const missing = module.error instanceof ApiError && module.error.status === 404;
  const writing = Boolean(data) && pane === "comments";

  const open = (next: Pane) => {
    setPane(next);
    startTransition(() =>
      setView((current) => ({ pane: next, previous: current.pane, visited: current.visited.includes(next) ? current.visited : [...current.visited, next] })),
    );
  };

  useEffect(() => {
    if (!settled) return;
    return idle(
      () =>
        startTransition(() =>
          setView((current) => ({ ...current, visited: [...current.visited, ...(["history", "comments"] as const).filter((item) => !current.visited.includes(item))] })),
        ),
      2500,
    );
  }, [settled]);

  const pick = (revision: string, oldest: boolean) => {
    setLone(oldest);
    setSheetPane(oldest ? "code" : "diff");
    setPicked(revision);
  };

  const content = {
    comments: useMemo(() => <Comments target={{ kind: "module", id }} state={comments} spacer={composer} />, [id, comments, composer]),
    history: useMemo(() => <History id={id} onPick={pick} />, [id]),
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
                <div className="mt-4 grid grid-cols-1 overflow-clip">
                  {view.visited.map((item) => {
                    const active = item === view.pane;
                    return (
                      <Slide
                        key={item}
                        active={active}
                        offset={side(item, active ? view.previous : view.pane)}
                        instant={item !== view.pane && item !== view.previous}
                        style={{ contentVisibility: item === view.pane || item === view.previous ? "visible" : "hidden" }}
                        className="min-w-0 [grid-area:1/1]"
                      >
                        {content[item]}
                      </Slide>
                    );
                  })}
                </div>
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
                (shown || latest) && <InstallButton target={{ module_id: id, revision: shown || latest }} modules={[id]} label={s.module.pick} done={s.module.picked} />
              }
            >
              <div className="relative min-h-0 flex-1 overflow-clip">
                {(lone ? (["code"] as const) : (["diff", "code"] as const)).map((item) => {
                  const active = item === sheetPane;
                  return (
                    <Slide key={item} active={active} offset={item === "diff" ? -24 : 24} className="no-scrollbar absolute inset-0 overflow-y-auto overscroll-contain px-4 pb-4">
                      {item === "diff" ? <Changes id={id} revision={shown || undefined} /> : <Source module={data} revision={shown || undefined} />}
                    </Slide>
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
