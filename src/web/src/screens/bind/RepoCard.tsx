import { ArrowUpRight, ChevronRight, FolderGit2 } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { haptic, tg } from "@/lib/telegram";
import { Pressable } from "@/ui/Pressable";

type Props = { repo: string; url: string; meta?: ReactNode; label: string; inset?: boolean; className?: string };

export function RepoCard({ repo, url, meta, label, inset, className }: Props) {
  const Arrow = inset ? ChevronRight : ArrowUpRight;
  return (
    <Pressable
      flat={inset}
      aria-label={`${label} · ${repo}`}
      onClick={() => {
        haptic("light");
        tg.openLink(url);
      }}
      className={cn(
        "flex w-full items-center gap-3 p-3 text-left transition-colors duration-150 active:bg-surface-3",
        !inset && "rounded-xl bg-surface surface-ring",
        className,
      )}
    >
      <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg-2">
        <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-body font-semibold wrap-anywhere">{repo}</span>
        {meta && <span className="block text-meta text-fg-3 tabular-nums wrap-break-word">{meta}</span>}
      </span>
      <Arrow size={20} strokeWidth={1.75} aria-hidden className={cn("mr-1 shrink-0", inset ? "text-fg-3" : "text-fg-2")} />
    </Pressable>
  );
}
