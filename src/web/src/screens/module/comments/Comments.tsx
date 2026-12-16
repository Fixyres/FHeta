import { MessageCircle } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { idle } from "@/lib/idle";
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
import { RevealItem, useReveal } from "@/ui/Reveal";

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
  const foreground = useForeground();
  const reveal = useReveal(`comments-${target.kind}-${target.id}`, foreground);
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
          {(limit === undefined ? trees : trees.slice(0, limit)).map((node, index) => (
            <RevealItem key={node.comment.id} active={reveal} held={!foreground} index={index}>
              <CommentTree node={node} shared={shared} />
            </RevealItem>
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
