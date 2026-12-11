import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { History as Clock, Layers, MessageCircle, SearchX } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { CollectionSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { ApiError } from "@/lib/api";
import { duration, tween } from "@/lib/motion";
import { collectionOptions } from "@/lib/queries";
import type { Collection, SearchResult } from "@/lib/types";
import { Screen } from "@/nav/Screen";
import { nav } from "@/nav/store";
import { Hero } from "@/screens/collection/Hero";
import { History } from "@/screens/collection/History";
import { Comments } from "@/screens/module/comments/Comments";
import { Composer } from "@/screens/module/comments/Composer";
import { useComments } from "@/screens/module/comments/useComments";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";
import { Segmented } from "@/ui/Segmented";

function cached(client: QueryClient, id: string): Collection | undefined {
  for (const [, list] of client.getQueriesData<Collection[]>({ queryKey: ["collections"] })) {
    const hit = list?.find((item) => item.id === id);
    if (hit) return hit;
  }
  for (const [, found] of client.getQueriesData<SearchResult>({ queryKey: ["search"] })) {
    const hit = found?.collections.find((item) => item.id === id);
    if (hit) return hit;
  }
  return undefined;
}

export function CollectionScreen({ id }: { id: string }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [early] = useState(() => cached(client, id));
  const [editing, setEditing] = useState(false);
  const [start, setStart] = useState<"details" | "modules">("details");
  const [composer, setComposer] = useState(0);
  const [tab, setTab] = useState<"comments" | "history">("comments");
  const reveal = useReveal(`collection-${id}`);
  const comments = useComments({ kind: "collection", id });
  const query = useQuery(collectionOptions(id));
  const data = query.data;
  const head = data ?? early;
  const edit = (stage: "details" | "modules") => {
    setStart(stage);
    setEditing(true);
  };

  if (!head) {
    if (!query.isError) return <Screen />;
    const gone = query.error instanceof ApiError && query.error.status === 404;
    return (
      <Screen>
        {gone ? <EmptyState fill icon={SearchX} title={s.common.nothing} /> : <Failure fill error={query.error} onRetry={() => query.refetch()} />}
      </Screen>
    );
  }

  return (
    <Screen footer={<AnimatePresence>{data && tab === "comments" && <Composer key="composer" state={comments} onHeight={setComposer} />}</AnimatePresence>}>
      <Hero
        collection={head}
        ids={data?.modules.map((module) => module.id) ?? []}
        ready={Boolean(data)}
        onEdit={data?.mine ? () => edit("details") : undefined}
      />
      <div className="mt-6">
        {query.isPending && <Pending />}
        {query.isError && <Failure error={query.error} onRetry={() => query.refetch()} />}
        {data &&
          (data.modules.length ? (
            <div className="grid grid-cols-1 gap-2">
              {data.modules.map((module, index) => (
                <RevealItem key={module.id} active={reveal} index={index}>
                  <ModuleCard module={module} />
                </RevealItem>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={Layers}
              title={s.collections.empty}
              hint={data.mine ? s.collections.emptyHint : null}
              action={
                data.mine && (
                  <Button variant="primary" onClick={() => edit("modules")}>
                    {s.collections.pick}
                  </Button>
                )
              }
            />
          ))}
      </div>
      <Segmented
        block
        className="mt-6"
        value={tab}
        options={[
          { value: "comments", label: s.module.comments, icon: MessageCircle },
          { value: "history", label: s.module.history, icon: Clock },
        ]}
        onChange={setTab}
      />
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={tab}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0, transition: tween(duration.base) }}
          exit={{ opacity: 0, transition: tween(duration.fast) }}
          className="mt-4"
        >
          {tab === "comments" ? <Comments target={{ kind: "collection", id }} state={comments} spacer={composer} /> : <History id={id} />}
        </motion.div>
      </AnimatePresence>
      {data?.mine && <CollectionSheet open={editing} onClose={() => setEditing(false)} collection={data} start={start} onDeleted={() => nav.pop()} />}
    </Screen>
  );
}
