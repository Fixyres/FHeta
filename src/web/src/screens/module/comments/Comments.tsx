import { MessageCircle } from "lucide-react";
import { startTransition, useEffect, useMemo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { calmIn, idle } from "@/lib/idle";
import { prefetchComments } from "@/lib/queries";
import { useForeground } from "@/nav/layer";
import type { Comment, CommentTarget, Thread } from "@/lib/types";
import { CommentSheets } from "@/screens/module/comments/CommentSheets";
import { CommentTree, type Shared } from "@/screens/module/comments/CommentThread";
import { build, type Node } from "@/screens/module/comments/tree";
import type { Spacer } from "@/screens/module/comments/Composer";
import type { CommentsState } from "@/screens/module/comments/useComments";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";

function Lookahead({ target, offset }: { target: CommentTarget; offset: number }) {
  const foreground = useForeground();
  useEffect(() => {
    if (!foreground) return;
    return idle(() => prefetchComments(target, offset), 1500);
  }, [foreground, offset, target]);
  return null;
}

export function Comments({ target, state, spacer, limit }: { target: CommentTarget; state: CommentsState; spacer: Spacer; limit?: number }) {
  const { s } = useI18n();
  const { query } = state;
  const [menu, setMenu] = useState<Comment | null>(null);
  const [built] = useState(() => new WeakMap<Thread, Node>());
  const trees = useMemo(
    () =>
      (query.data?.pages ?? []).flatMap((page) => page.items).map((thread) => {
        const known = built.get(thread);
        if (known) return known;
        const node = build(thread);
        built.set(thread, node);
        return node;
      }),
    [query.data, built],
  );
  const shown = limit === undefined ? trees : trees.slice(0, limit);
  const count = limit === undefined ? shown.length : 0;
  const [seen, setSeen] = useState(0);
  useEffect(() => {
    if (count <= seen) return;
    let cancel = () => {};
    const settle = () => {
      const wait = calmIn();
      if (wait > 0) {
        const timer = window.setTimeout(settle, wait + 30);
        cancel = () => clearTimeout(timer);
        return;
      }
      cancel = idle(() => startTransition(() => setSeen(count)), 1500);
    };
    settle();
    return () => cancel();
  }, [count, seen]);
  const { fresh, admin, open, vote, setReplyTo, expand } = state;
  const pages = query.data?.pages;
  const next = query.hasNextPage && pages ? pages.reduce((sum, page) => sum + page.items.length, 0) : null;
  const shared = useMemo<Shared>(() => ({ fresh, admin, open, vote, reply: setReplyTo, expand, onMenu: setMenu }), [fresh, admin, open, vote, setReplyTo, expand]);

  return (
    <div>
      {query.isPending && <Pending className="min-h-48" />}
      {query.isError && <Failure error={query.error} onRetry={() => query.refetch()} />}
      {query.isSuccess && !trees.length && <EmptyState icon={MessageCircle} title={s.comments.none} hint={s.comments.noneHint} className="min-h-48" />}
      {trees.length > 0 && (
        <div className="divide-y divide-hair">
          {shown.map((node, index) => (
            <CommentTree key={node.comment.id} node={node} shared={shared} seen={index > 3 && index < seen} />
          ))}
        </div>
      )}
      {query.hasNextPage && (
        <div className="flex justify-center pt-3">
          <Button size="sm" disabled={query.isFetchingNextPage} onClick={() => query.fetchNextPage()}>
            {s.comments.more}
          </Button>
        </div>
      )}
      <div aria-hidden ref={spacer.ref} />
      {next !== null && <Lookahead target={target} offset={next} />}
      <CommentSheets target={menu} onClose={() => setMenu(null)} state={state} />
    </div>
  );
}
