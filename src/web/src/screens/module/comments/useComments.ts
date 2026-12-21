import { type InfiniteData, useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api } from "@/lib/api";
import { commentsOptions, useMe } from "@/lib/queries";
import { cast } from "@/lib/rating";
import { haptic } from "@/lib/telegram";
import type { Comment, CommentPage, CommentTarget, Thread, Vote } from "@/lib/types";
import { dropStartComment, startComment } from "@/nav/start";
import { ancestors, prune } from "@/screens/module/comments/tree";

type Pages = InfiniteData<CommentPage, number>;

const holds = (thread: Thread, id: number) => thread.id === id || thread.replies.some((reply) => reply.id === id);

const change = (thread: Thread, id: number, apply: (comment: Comment) => Comment): Thread =>
  thread.id === id
    ? { ...thread, ...apply(thread), replies: thread.replies }
    : {
        ...thread,
        replies: thread.replies.map((reply) => (reply.id === id ? apply(reply) : reply)),
      };

function createStore<T>(initial: T) {
  let value = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    set: (update: (current: T) => T) => {
      const resolved = update(value);
      if (resolved === value) return;
      value = resolved;
      for (const listener of listeners) listener();
    },
    subscribe: (listener: () => void) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

export type Store<T> = ReturnType<typeof createStore<T>>;

export const useStore = <T, R>(store: Store<T>, select: (value: T) => R) => useSyncExternalStore(store.subscribe, () => select(store.get()));

export function useComments(target: CommentTarget, enabled = true) {
  const client = useQueryClient();
  const admin = useMe((me) => me.admin).data;
  const options = commentsOptions(target);
  const key = options.queryKey;
  const [reply] = useState(() => createStore<Comment | null>(null));
  const [open] = useState(() => createStore<ReadonlySet<number>>(new Set()));
  const [fresh] = useState(() => createStore<number | null>(null));
  const setReplyTo = useCallback((comment: Comment | null) => reply.set(() => comment), [reply]);
  const [focus, setFocus] = useState(() => startComment(target));

  const query = useInfiniteQuery({ ...options, enabled });
  const { data, hasNextPage, isFetchingNextPage, fetchNextPage } = query;

  useEffect(() => {
    if (focus === null || !data) return;
    const thread = data.pages.flatMap((page) => page.items).find((item) => holds(item, focus));
    if (!thread && hasNextPage) {
      if (!isFetchingNextPage) fetchNextPage();
      return;
    }
    dropStartComment();
    setFocus(null);
    if (!thread) return;
    open.set((value) => new Set([...value, ...ancestors(thread, focus)]));
    fresh.set(() => focus);
  }, [focus, data, hasNextPage, isFetchingNextPage, fetchNextPage, open, fresh]);

  const patch = (update: (threads: Thread[], page: number) => Thread[], delta = 0) =>
    client.setQueryData<Pages>(
      key,
      (data) =>
        data && {
          ...data,
          pages: data.pages.map((page, index) => ({
            ...page,
            total: page.total + delta,
            items: update(page.items, index),
          })),
        },
    );

  const edit = (target: number, apply: (comment: Comment) => Comment) =>
    patch((threads) => threads.map((thread) => (holds(thread, target) ? change(thread, target, apply) : thread)));

  const threads = () => client.getQueryData<Pages>(key)?.pages.flatMap((page) => page.items) ?? [];

  const send = useMutation({
    mutationFn: ({ body, parent }: { body: string; parent: Comment | null }) => api.comment(target, { body, parent_id: parent?.id ?? null }),
    onSuccess: (created, { parent }) => {
      haptic("success");
      setReplyTo(null);
      fresh.set(() => created.id);
      if (!parent) {
        patch((items, index) => (index === 0 ? [{ ...created, parent_id: null, root_id: null, replies: [] }, ...items] : items), 1);
        return;
      }
      const thread = threads().find((item) => holds(item, parent.id));
      if (!thread) return void query.refetch();
      const reply = { ...created, parent_id: parent.id, root_id: thread.id };
      open.set((value) => new Set([...value, parent.id, ...ancestors(thread, parent.id)]));
      patch((items) => items.map((item) => (item.id === thread.id ? { ...item, replies: [...item.replies, reply] } : item)), 1);
    },
  });

  const rate = async (comment: Comment, value: Vote) => {
    haptic("light");
    const before = {
      likes: comment.likes,
      dislikes: comment.dislikes,
      my_vote: comment.my_vote,
    };
    const next = cast(before, value);
    edit(comment.id, (item) => ({ ...item, ...next }));
    try {
      const saved = await api.rateComment(comment.id, next.my_vote);
      edit(comment.id, (item) => ({ ...item, ...saved }));
    } catch {
      edit(comment.id, (item) => ({ ...item, ...before }));
      haptic("error");
    }
  };

  const rating = useRef(rate);
  rating.current = rate;
  const vote = useCallback((comment: Comment, value: Vote) => rating.current(comment, value), []);
  const expand = useCallback((target: number) => open.set((value) => new Set([...value, target])), [open]);

  const save = useMutation({
    mutationFn: ({ target, body }: { target: number; body: string }) => api.editComment(target, body),
    onSuccess: (saved) => {
      haptic("success");
      edit(saved.id, (item) => ({
        ...item,
        body: saved.body,
        edited_at: saved.edited_at,
      }));
    },
  });

  const remove = (comment: Comment) =>
    api.deleteComment(comment.id).then(
      () => {
        haptic("success");
        reply.set((current) => (current?.id === comment.id ? null : current));
        edit(comment.id, (item) => ({
          ...item,
          deleted: true,
          body: "",
          author: null,
          likes: 0,
          dislikes: 0,
          my_vote: null,
        }));
        patch((items) => items.flatMap((thread) => (holds(thread, comment.id) ? (prune(thread) ?? []) : [thread])), -1);
      },
      () => haptic("error"),
    );

  return {
    query,
    admin: Boolean(admin),
    reply,
    setReplyTo,
    open,
    expand,
    fresh,
    send,
    save,
    vote,
    remove,
  };
}

export type CommentsState = ReturnType<typeof useComments>;
