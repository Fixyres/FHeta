import { ArrowUpRight, FolderGit2 } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { haptic, tg } from "@/lib/telegram";
import { Pressable } from "@/ui/Pressable";

type Props = { repo: string; url: string; meta?: ReactNode; label: string; className?: string; children?: ReactNode };

export function RepoCard({ repo, url, meta, label, className, children }: Props) {
  return (
    <div className={cn("rounded-xl bg-surface p-3 text-left surface-ring", className)}>
      <div className="flex items-center gap-3">
        <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg-2">
          <FolderGit2 size={20} strokeWidth={1.75} aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-body font-semibold wrap-anywhere">{repo}</p>
          {meta && <p className="text-meta text-fg-3 tabular-nums wrap-break-word">{meta}</p>}
        </div>
        <Pressable
          aria-label={label}
          onClick={() => {
            haptic("light");
            tg.openLink(url);
          }}
          className="grid size-10 shrink-0 place-items-center rounded-sm text-fg-2 active:bg-surface-2"
        >
          <ArrowUpRight size={20} strokeWidth={1.75} aria-hidden />
        </Pressable>
      </div>
      {children}
    </div>
  );
}
