import { ArrowUp, CornerUpLeft, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useI18n } from "@/i18n";
import { duration, tween, useSlide } from "@/lib/motion";
import { useRateLimit } from "@/lib/rateLimit";
import { authorName } from "@/screens/module/comments/CommentThread";
import { type CommentsState, useStore } from "@/screens/module/comments/useComments";
import { Glass } from "@/ui/Glass";
import { Pressable } from "@/ui/Pressable";
import { WaitNotice } from "@/ui/WaitNotice";

const tallest = 124;

export type Spacer = { ref: (node: HTMLDivElement | null) => void; set: (height: number) => void };

export function useSpacer(): Spacer {
  const node = useRef<HTMLDivElement | null>(null);
  const height = useRef(0);
  const timer = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);
  return useMemo(
    () => ({
      ref: (element) => {
        node.current = element;
        if (element) element.style.height = `${height.current}px`;
      },
      set: (value) => {
        height.current = value;
        clearTimeout(timer.current);
        timer.current = window.setTimeout(() => {
          if (node.current) node.current.style.height = `${height.current}px`;
        }, duration.base * 1000 + 40);
      },
    }),
    [],
  );
}

export function Composer({ state, onHeight }: { state: CommentsState; onHeight: (height: number) => void }) {
  const { s } = useI18n();
  const [body, setBody] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const slide = useSlide<HTMLDivElement>("none", { from: "translateY(100%)" });
  const report = useRef(onHeight);
  report.current = onHeight;
  const { send } = state;
  const replyTo = useStore(state.reply, (value) => value);
  const limit = useRateLimit(send.error);
  const text = body.trim();
  const disabled = !text || send.isPending || limit.blocked;

  useLayoutEffect(() => {
    const node = field.current;
    if (!node) return;
    node.style.height = "auto";
    node.style.height = `${Math.min(node.scrollHeight, tallest)}px`;
  }, [body]);

  useEffect(() => {
    const node = box.current;
    if (!node) return;
    const observer = new ResizeObserver(() => report.current(node.offsetHeight));
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (replyTo) field.current?.focus();
  }, [replyTo]);

  const submit = () => {
    if (disabled) return;
    send.mutate({ body: text, parent: replyTo }, { onSuccess: () => setBody("") });
  };

  return (
    <div ref={slide} className="pointer-events-none absolute inset-x-0 bottom-0 z-20 px-4 pb-[var(--floor)]">
      <div aria-hidden className="absolute inset-x-0 bottom-0 -z-10 h-[calc(var(--floor)+40px)] bg-linear-to-t from-bg/80 to-transparent" />
      <WaitNotice limit={limit} floating className="bottom-full mb-2" />
      <Glass
        ref={box}
        style={{ borderRadius: 28 }}
        className="pointer-events-auto mx-auto max-w-172 overflow-hidden p-1"
      >
        <AnimatePresence initial={false}>
          {replyTo && (
            <motion.div
              key={replyTo.id}
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 32 }}
              exit={{ opacity: 0, height: 0, transition: tween(duration.fast) }}
              transition={tween(duration.base)}
              className="flex items-center gap-2 overflow-hidden pl-3 text-meta text-fg-2"
            >
              <CornerUpLeft size={16} strokeWidth={1.75} aria-hidden className="shrink-0" />
              <span className="min-w-0 flex-1 truncate">{s.comments.replyingTo(authorName(replyTo))}</span>
              <Pressable
                aria-label={s.common.cancel}
                onClick={() => state.setReplyTo(null)}
                className="grid size-8 shrink-0 place-items-center rounded-full text-fg-3 active:bg-surface"
              >
                <X size={16} strokeWidth={2} aria-hidden />
              </Pressable>
            </motion.div>
          )}
        </AnimatePresence>
        <div className="flex items-end gap-1">
          <textarea
            ref={field}
            rows={1}
            value={body}
            maxLength={2000}
            placeholder={s.comments.write}
            aria-label={s.comments.write}
            onChange={(event) => setBody(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey)) return;
              event.preventDefault();
              submit();
            }}
            className="no-scrollbar block min-h-11 min-w-0 flex-1 resize-none bg-transparent px-3 py-3 text-input text-fg outline-none placeholder:text-fg-3"
          />
          <Pressable
            aria-label={s.comments.send}
            disabled={disabled}
            onClick={submit}
            className="mb-1 grid size-9 shrink-0 place-items-center rounded-full bg-accent text-ink transition-opacity duration-200 disabled:opacity-30"
          >
            <ArrowUp size={20} strokeWidth={2.25} aria-hidden />
          </Pressable>
        </div>
      </Glass>
    </div>
  );
}
