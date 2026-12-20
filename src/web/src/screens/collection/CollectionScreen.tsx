import { useQuery, useQueryClient } from "@tanstack/react-query";
import { History as Clock, Layers, MessageCircle, SearchX } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { startTransition, useEffect, useState } from "react";
import { CollectionSheet } from "@/blocks/CollectionSheet";
import { CollectionModeration, RemoveButton } from "@/blocks/Moderation";
import { Failure } from "@/blocks/Failure";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { ApiError } from "@/lib/api";
import { collectionOptions, crawlModules } from "@/lib/queries";
import type { Collection } from "@/lib/types";
import { Screen } from "@/nav/Screen";
import { nav } from "@/nav/store";
import { Hero } from "@/screens/collection/Hero";
import { History } from "@/screens/collection/History";
import { Comments } from "@/screens/module/comments/Comments";
import { Composer, useSpacer } from "@/screens/module/comments/Composer";
import { useComments } from "@/screens/module/comments/useComments";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Panes } from "@/ui/Panes";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";
import { Segmented } from "@/ui/Segmented";

type Pane = "comments" | "history";

export function CollectionScreen({ id, card }: { id: string; card?: Collection }) {
  const { s } = useI18n();
  const [editing, setEditing] = useState(false);
  const [start, setStart] = useState<"details" | "modules">("details");
  const spacer = useSpacer();
  const [tab, setTab] = useState<Pane>("comments");
  const [view, setView] = useState<{ pane: Pane; previous: Pane; visited: Pane[] }>({ pane: "comments", previous: "comments", visited: ["comments"] });
  const reveal = useReveal(`collection-${id}`);
  const query = useQuery(collectionOptions(id));
  const data = query.data;
  const head = data ?? card;
  const open = head?.public !== false;
  const comments = useComments({ kind: "collection", id }, open);
  const crawler = useQueryClient();
  useEffect(() => {
    if (data) crawlModules(crawler, data.modules);
  }, [crawler, data]);
  const show = (next: Pane) => {
    setTab(next);
    startTransition(() =>
      setView((current) => ({ pane: next, previous: current.pane, visited: current.visited.includes(next) ? current.visited : [...current.visited, next] })),
    );
  };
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
    <Screen footer={<AnimatePresence>{data && open && tab === "comments" && <Composer key="composer" state={comments} onHeight={spacer.set} />}</AnimatePresence>}>
      <Hero
        collection={head}
        ids={data?.modules.map((module) => module.id) ?? []}
        ready={Boolean(data)}
        onEdit={data?.mine ? () => edit("details") : undefined}
        tools={!head.mine && <RemoveButton target={{ kind: "collection", id, name: head.name }} />}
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
      <CollectionModeration id={id} />
      {open ? (
        <>
          <Segmented
            block
            className="mt-6"
            value={tab}
            options={[
              { value: "comments", label: s.common.comments, icon: MessageCircle },
              { value: "history", label: s.module.history, icon: Clock },
            ]}
            onChange={show}
          />
          <Panes
            order={["comments", "history"]}
            view={view}
            content={{ comments: <Comments target={{ kind: "collection", id }} state={comments} spacer={spacer} />, history: <History id={id} /> }}
            className="mt-4"
          />
        </>
      ) : (
        <div className="mt-6">
          <History id={id} />
        </div>
      )}
      {data?.mine && <CollectionSheet open={editing} onClose={() => setEditing(false)} collection={data} start={start} onDeleted={() => nav.pop()} />}
    </Screen>
  );
}
