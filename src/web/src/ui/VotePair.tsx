import { ThumbsDown, ThumbsUp } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import { Pressable } from "@/ui/Pressable";

type Vote = "like" | "dislike";

type Props = {
  likes: number;
  dislikes: number;
  vote: Vote | null;
  onVote: (vote: Vote) => void;
  format: (value: number) => string;
  labels: Record<Vote, string>;
  size?: "md" | "sm";
};

const sizes = {
  md: { box: "h-11 rounded-md bg-surface-2 surface-ring", button: "min-w-11 gap-2 px-3 text-body", icon: 20, divider: true },
  sm: { box: "-ml-2 h-8 gap-1", button: "min-w-8 gap-1 rounded-sm px-2 text-meta active:bg-surface", icon: 16, divider: false },
};

function Count({ value, text }: { value: number; text: string }) {
  return (
    <span className="inline-grid overflow-hidden tabular-nums">
      <AnimatePresence initial={false}>
        <motion.span
          key={value}
          initial={{ opacity: 0, y: "60%" }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: "-60%" }}
          transition={tween(duration.base)}
          className="[grid-area:1/1]"
        >
          {text}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

export function VotePair({ likes, dislikes, vote, onVote, format, labels, size = "md" }: Props) {
  const scale = sizes[size];
  const items = [
    { kind: "like" as const, icon: ThumbsUp, value: likes },
    { kind: "dislike" as const, icon: ThumbsDown, value: dislikes },
  ];
  return (
    <div className={cn("inline-flex shrink-0", scale.box)}>
      {items.map(({ kind, icon: Icon, value }, index) => {
        const active = vote === kind;
        return (
          <Pressable
            key={kind}
            aria-label={labels[kind]}
            aria-pressed={active}
            onClick={() => onVote(kind)}
            className={cn(
              "relative inline-flex h-full items-center justify-center font-medium transition-colors duration-200",
              scale.button,
              active ? "text-fg" : "text-fg-2",
              scale.divider && index > 0 && "shadow-[inset_1px_0_0_var(--hair)]",
            )}
          >
            <Icon size={scale.icon} strokeWidth={1.75} fill={active ? "currentColor" : "none"} aria-hidden className="shrink-0" />
            <Count value={value} text={format(value)} />
          </Pressable>
        );
      })}
    </div>
  );
}
