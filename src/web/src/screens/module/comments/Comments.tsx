import { MessageCircle } from "lucide-react";
import { useMemo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import type { Comment, CommentTarget } from "@/lib/types";
import { CommentSheets } from "@/screens/module/comments/CommentSheets";
import { CommentTree } from "@/screens/module/comments/CommentThread";
import { build } from "@/screens/module/comments/tree";
import type { CommentsState } from "@/screens/module/comments/useComments";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";

export function Comments({ target, state, spacer }: { target: CommentTarget; state: CommentsState; spacer: number }) {
  const { s } = useI18n();
  const { query } = state;
  const [menu, setMenu] = useState<Comment | null>(null);
  const reveal = useReveal(`comments-${target.kind}-${target.id}`);
  const trees = useMemo(() => (query.data?.pages ?? []).flatMap((page) => page.items).map(build), [query.data]);

  return (
    <div>
      {query.isPending && <Pending className="min-h-48" />}
      {query.isError && <Failure error={query.error} onRetry={() => query.refetch()} />}
      {query.isSuccess && !trees.length && <EmptyState icon={MessageCircle} title={s.comments.none} hint={s.comments.noneHint} className="min-h-48" />}
      {trees.length > 0 && (
        <div className="divide-y divide-hair">
          {trees.map((node, index) => (
            <RevealItem key={node.comment.id} active={reveal} index={index}>
              <CommentTree node={node} state={state} onMenu={setMenu} />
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
      <div aria-hidden style={{ height: spacer }} />
      <CommentSheets target={menu} onClose={() => setMenu(null)} state={state} />
    </div>
  );
}
