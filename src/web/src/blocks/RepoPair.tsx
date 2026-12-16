import { Check, Clock, FolderGit2, Link2, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import { Avatar, Img } from "@/ui/Img";

const icons = { link: Link2, wait: Clock, declined: X, approved: Check };

const tones = { link: "text-fg-2", wait: "text-fg-2", declined: "text-bad", approved: "text-good" };

export type PairState = keyof typeof icons;

type Props = { state: PairState; photo: string | null | undefined; name: string | null | undefined; repoPhoto?: string | null };

export function RepoPair({ state, photo, name, repoPhoto }: Props) {
  const Icon = icons[state];
  return (
    <div aria-hidden className="flex items-center justify-center">
      <Avatar src={photo} name={name} size={56} />
      <span className="h-px w-3 bg-hair-2" />
      <span className={cn("relative size-8 rounded-full bg-surface-2 surface-ring transition-colors duration-200", tones[state])}>
        <AnimatePresence initial={false}>
          <motion.span
            key={state}
            initial={{ opacity: 0, scale: 0.6 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.6 }}
            transition={tween(duration.base)}
            className="absolute inset-0 grid place-items-center"
          >
            <Icon size={16} strokeWidth={2.25} />
          </motion.span>
        </AnimatePresence>
      </span>
      <span className="h-px w-3 bg-hair-2" />
      <span className="frame relative grid size-14 place-items-center overflow-hidden rounded-lg bg-surface-2 text-fg">
        <Img src={repoPhoto} fallback={<FolderGit2 size={24} strokeWidth={1.75} />} />
      </span>
    </div>
  );
}
