import { ArrowUp, CornerUpLeft, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useI18n } from "@/i18n";
import { duration, tween, useSlide } from "@/lib/motion";
import { authorName } from "@/screens/module/comments/CommentThread";
import type { CommentsState } from "@/screens/module/comments/useComments";
import { Glass } from "@/ui/Glass";
import { Pressable } from "@/ui/Pressable";

const tallest = 124;

export function Composer({ state, onHeight }: { state: CommentsState; onHeight: (height: number) => void }) {
  const { s } = useI18n();
  const [body, setBody] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const slide = useSlide<HTMLDivElement>("none", { from: "translateY(100%)" });
  const report = useRef(onHeight);
  report.current = onHeight;
  const { replyTo, send } = state;
  const text = body.trim();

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
    if (!text || send.isPending) return;
    send.mutate({ body: text, parent: replyTo }, { onSuccess: () => setBody("") });
  };

  return (
    <div ref={slide} className="pointer-events-none absolute inset-x-0 bottom-0 z-20 px-4 pb-[var(--floor)]">
      <div aria-hidden className="absolute inset-x-0 bottom-0 -z-10 h-[calc(var(--floor)+40px)] bg-linear-to-t from-bg/80 to-transparent" />
      <Glass
        ref={box}
        layout
        transition={tween(duration.base)}
        style={{ borderRadius: 28 }}
        className="pointer-events-auto mx-auto max-w-172 overflow-hidden p-1"
      >
        <AnimatePresence initial={false}>
          {replyTo && (
            <motion.div
              key={replyTo.id}
              layout="position"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0, transition: tween(duration.fast) }}
              transition={tween(duration.base)}
              className="flex h-8 items-center gap-2 pl-3 text-meta text-fg-2"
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
        <motion.div layout="position" transition={tween(duration.base)} className="flex items-end gap-1">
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
            disabled={!text || send.isPending}
            onClick={submit}
            className="mb-1 grid size-9 shrink-0 place-items-center rounded-full bg-accent text-ink transition-opacity duration-200 disabled:opacity-30"
          >
            <ArrowUp size={20} strokeWidth={2.25} aria-hidden />
          </Pressable>
        </motion.div>
      </Glass>
    </div>
  );
}
