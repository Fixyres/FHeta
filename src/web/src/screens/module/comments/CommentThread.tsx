import { CornerDownRight, Ellipsis, MessageCircleOff } from "lucide-react";
import { motion } from "motion/react";
import { memo, type ReactNode, useEffect, useRef } from "react";
import { useI18n } from "@/i18n";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import type { Comment, Vote } from "@/lib/types";
import { useProfile } from "@/screens/admin/Link";
import type { Node } from "@/screens/module/comments/tree";
import { type Store, useStore } from "@/screens/module/comments/useComments";
import { Avatar } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { VotePair } from "@/ui/VotePair";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";

export const authorName = (comment: Comment) => comment.author?.name || (comment.author?.username ? `@${comment.author.username}` : (comment.author?.repo ?? ""));

export type Shared = {
  fresh: Store<number | null>;
  admin: boolean;
  open: Store<ReadonlySet<number>>;
  vote: (comment: Comment, value: Vote) => void;
  reply: (comment: Comment) => void;
  expand: (id: number) => void;
  onMenu: (comment: Comment) => void;
};

function Profile({ comment, label, className, children }: { comment: Comment; label?: string; className: string; children: ReactNode }) {
  const repo = comment.author?.repo;
  const username = comment.author?.username;
  const key = comment.author?.key;
  const link = useProfile(repo, username, key);
  if (!repo && !username && !key) return <span className={className}>{children}</span>;
  return (
    <Pressable
      {...link}
      aria-label={label}
      className={className}
    >
      {children}
    </Pressable>
  );
}

function Branch({ last, children }: { last: boolean; children: ReactNode }) {
  return (
    <div className="relative">
      <span aria-hidden className="absolute top-0 -left-3 h-6 w-3 rounded-bl-sm border-b border-l border-line" />
      {!last && <span aria-hidden className="absolute top-4 bottom-0 -left-3 w-px bg-line" />}
      {children}
    </div>
  );
}

const Row = memo(function Row({ comment, depth, to, linked, shared }: { comment: Comment; depth: number; to: string; linked: boolean; shared: Shared }) {
  const { s, num, ago } = useI18n();
  const row = useRef<HTMLDivElement>(null);
  const fresh = useStore(shared.fresh, (value) => value === comment.id);
  const small = depth > 0;

  useEffect(() => {
    if (fresh) row.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [fresh]);

  const canManage = comment.mine || shared.admin;

  return (
    <motion.div
      ref={row}
      initial={fresh ? { opacity: 0, y: 8 } : false}
      animate={{ opacity: 1, y: 0 }}
      transition={tween(duration.slow)}
      className="relative flex gap-3 pt-3"
    >
      {linked && <span aria-hidden className={cn("absolute bottom-0 w-px bg-line", small ? "top-10 left-3" : "top-12 left-4")} />}
      {comment.deleted ? (
        <span aria-hidden className={cn("frame relative grid shrink-0 place-items-center rounded-full bg-surface text-fg-3", small ? "size-6" : "size-8")}>
          <MessageCircleOff size={small ? 12 : 16} strokeWidth={1.75} />
        </span>
      ) : (
        <Profile comment={comment} label={authorName(comment)} className="shrink-0 self-start rounded-full">
          <Avatar src={comment.author?.photo} name={authorName(comment)} size={small ? 24 : 32} />
        </Profile>
      )}
      <div className={cn("min-w-0 flex-1", comment.deleted && "pb-3")}>
        {comment.deleted ? (
          <p className={cn("text-subhead text-fg-3", small ? "leading-6" : "leading-8")}>{s.comments.deleted}</p>
        ) : (
          <>
            <div className="flex min-w-0 items-baseline gap-2">
              <Profile
                comment={comment}
                className="-mx-1.5 -my-0.5 min-w-0 truncate rounded-full px-1.5 py-0.5 text-left text-subhead font-semibold transition-colors duration-200 active:bg-surface-2"
              >
                {authorName(comment)}
              </Profile>
              {comment.author?.admin && <AdminMark className="self-center" />}
              {comment.author?.banned && <BanMark className="self-center" />}
              <span className="shrink-0 text-footnote text-fg-3 tabular-nums">
                {ago(comment.created_at)}
                {comment.edited_at && ` · ${s.comments.edited}`}
              </span>
            </div>
            {depth > 3 && to && (
              <p className="flex min-w-0 items-center gap-1 text-footnote text-fg-3">
                <CornerDownRight size={12} strokeWidth={2} aria-hidden className="shrink-0" />
                <span className="truncate">{to}</span>
              </p>
            )}
            <p className="mt-1 text-body whitespace-pre-wrap wrap-anywhere">{comment.body}</p>
            <div className="mt-1 flex items-center gap-1">
              <VotePair
                size="sm"
                likes={comment.likes}
                dislikes={comment.dislikes}
                vote={comment.my_vote}
                onVote={(value) => shared.vote(comment, value)}
                format={num}
                labels={{ like: s.common.like, dislike: s.common.dislike }}
              />
              <Pressable
                onClick={() => shared.reply(comment)}
                className="h-8 rounded-sm px-3 text-meta font-medium text-fg-2 active:bg-surface"
              >
                {s.comments.reply}
              </Pressable>
              {canManage && (
                <Pressable
                  aria-label={s.comments.actions}
                  onClick={() => shared.onMenu(comment)}
                  className="ml-auto grid size-8 place-items-center rounded-sm text-fg-3 active:bg-surface"
                >
                  <Ellipsis size={16} strokeWidth={2} aria-hidden />
                </Pressable>
              )}
            </div>
          </>
        )}
      </div>
    </motion.div>
  );
});

function Branches({ node, depth, shared, reveal }: { node: Node; depth: number; shared: Shared; reveal: boolean }) {
  const name = authorName(node.comment);
  const flat = depth >= 3;
  const list = node.children.map((child, index) => {
    const item = <CommentNode key={child.comment.id} node={child} depth={depth + 1} to={name} shared={shared} />;
    return flat ? item : (
      <Branch key={child.comment.id} last={index === node.children.length - 1}>
        {item}
      </Branch>
    );
  });
  return (
    <motion.div
      initial={reveal ? { opacity: 0, y: -4 } : false}
      animate={{ opacity: 1, y: 0 }}
      transition={tween(duration.slow)}
      className={cn(!flat && (depth === 0 ? "ml-4 pl-3" : "ml-3 pl-3"))}
    >
      {list}
    </motion.div>
  );
}

const CommentNode = memo(function CommentNode({ node, depth, to, shared }: { node: Node; depth: number; to: string; shared: Shared }) {
  const { s, num } = useI18n();
  const expanded = useStore(shared.open, (value) => value.has(node.comment.id));
  const has = node.children.length > 0;
  const folds = (depth === 2 || depth === 3) && has;
  const opened = !folds || expanded;
  const flat = depth >= 3;
  return (
    <div>
      <Row comment={node.comment} depth={depth} to={to} linked={has && !flat} shared={shared} />
      {opened && has && <Branches node={node} depth={depth} shared={shared} reveal={folds} />}
      {!opened && (
        <div className={cn(!flat && "ml-3 pl-3")}>
          {flat ? (
            <Toggle onClick={() => shared.expand(node.comment.id)} label={s.comments.showReplies} count={num(node.live)} />
          ) : (
            <Branch last>
              <Toggle onClick={() => shared.expand(node.comment.id)} label={s.comments.showReplies} count={num(node.live)} />
            </Branch>
          )}
        </div>
      )}
    </div>
  );
});

function Toggle({ onClick, label, count }: { onClick: () => void; label: string; count: string }) {
  return (
    <div className="pt-2">
      <Pressable onClick={onClick} className="flex h-8 items-center gap-1 rounded-sm px-2 text-meta font-medium text-fg-2 active:bg-surface">
        <span>{label}</span>
        <span className="text-fg-3">·</span>
        <span className="tabular-nums">{count}</span>
      </Pressable>
    </div>
  );
}

export const CommentTree = memo(function CommentTree({ node, shared, seen }: { node: Node; shared: Shared; seen: boolean }) {
  return (
    <div className={cn("pb-3 [contain-intrinsic-size:auto_160px]", seen && "[content-visibility:auto]")}>
      <CommentNode node={node} depth={0} to="" shared={shared} />
    </div>
  );
});
