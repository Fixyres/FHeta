import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, CodeXml, FileDiff, History as Clock, MessageCircle, PackageX, Share } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useDeferredValue, useEffect, useState } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { CollectSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { InstallButton } from "@/blocks/InstallButton";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { moduleOptions, ratingOptions } from "@/lib/queries";
import { duration, tween } from "@/lib/motion";
import { cast } from "@/lib/rating";
import { share } from "@/lib/share";
import { haptic } from "@/lib/telegram";
import type { ModuleCard, Rating, Vote } from "@/lib/types";
import type { ModuleTab } from "@/nav/routes";
import { Screen } from "@/nav/Screen";
import { About } from "@/screens/module/About";
import { Changes, History, Source, sourceOptions } from "@/screens/module/Code";
import { Comments } from "@/screens/module/comments/Comments";
import { Composer } from "@/screens/module/comments/Composer";
import { useComments } from "@/screens/module/comments/useComments";
import { Hero, type Shown } from "@/screens/module/Hero";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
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

type View = { tab: ModuleTab; revision?: string };

export function ModuleScreen({ id, tab }: { id: string; tab?: ModuleTab }) {
  const { s, num } = useI18n();
  const client = useQueryClient();
  const [view, setView] = useState<View>({ tab: tab ?? "comments" });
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

  const tabs: { value: ModuleTab; label: string; icon: LucideIcon }[] = [
    { value: "comments", label: s.module.comments, icon: MessageCircle },
    { value: "code", label: s.module.code, icon: CodeXml },
    { value: "diff", label: s.module.diff, icon: FileDiff },
    { value: "history", label: s.module.history, icon: Clock },
  ];

  const missing = module.error instanceof ApiError && module.error.status === 404;
  const writing = Boolean(data) && view.tab === "comments";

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
                <Segmented block className="mt-6" value={view.tab} options={tabs} onChange={(value) => setView({ tab: value })} />
                <AnimatePresence mode="wait" initial={false}>
                  <motion.div
                    key={`${view.tab}${view.revision ?? ""}`}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0, transition: tween(duration.base) }}
                    exit={{ opacity: 0, transition: tween(duration.fast) }}
                    className="mt-4"
                  >
                    {view.tab === "comments" && <Comments target={{ kind: "module", id }} state={comments} spacer={composer} />}
                    {view.tab === "code" && <Source module={data} />}
                    {view.tab === "diff" && <Changes id={id} revision={view.revision} />}
                    {view.tab === "history" && <History id={id} onPick={(revision) => setView({ tab: "diff", revision })} />}
                  </motion.div>
                </AnimatePresence>
              </>
            )}
            <CollectSheet module={data} open={collecting} onClose={() => setCollecting(false)} />
          </>
        )}
      </div>
    </Screen>
  );
}
