import { BadgeCheck, Check, ThumbsDown, ThumbsUp } from "lucide-react";
import { memo, type ReactNode } from "react";
import { useI18n } from "@/i18n";
import { useQueryClient } from "@tanstack/react-query";
import { authors } from "@/lib/authors";
import { intent } from "@/lib/intent";
import { usePrerender } from "@/nav/prerender";
import { nav } from "@/nav/store";
import { exclusive, platformNames } from "@/lib/platforms";
import { open, prepare, warmModule, useMe } from "@/lib/queries";
import type { ModuleCard as Module } from "@/lib/types";
import { Avatar, ModuleIcon } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";

type Credited = Pick<Module, "owner" | "coauthors" | "author">;

export function useByline(module: Credited) {
  const { list } = useI18n();
  const { owner, coauthors } = authors(module);
  const names = coauthors.map((item) => item.name || `@${item.username}`);
  return owner?.name ? list([owner.name, ...names]) : !owner && names.length ? list(names) : module.author;
}

export function Faces({ module }: { module: Credited }) {
  const { owner, coauthors } = authors(module);
  const people = [...(owner ? [{ key: owner.repo, name: owner.name || owner.username, photo: owner.photo }] : []), ...coauthors.map((item) => ({ key: item.username, name: item.name || item.username, photo: item.photo }))];
  if (!people.length) return null;
  return (
    <span className="flex shrink-0 -space-x-1">
      {people.slice(0, 3).map((person) => (
        <Avatar key={person.key} src={person.photo} name={person.name} size={16} className="ring-1 ring-card" />
      ))}
    </span>
  );
}

export const ModuleCard = memo(function ModuleCard({ module, extra }: { module: Module; extra?: ReactNode }) {
  const { s, num, text } = useI18n();
  const description = text(module.description);
  const author = useByline(module);
  const installed = useMe((me) => me.installed.includes(module.id)).data;
  const client = useQueryClient();
  const ref = usePrerender(module.id, async () => {
    await warmModule(client, module.id);
    return { name: "module", id: module.id, card: module };
  });
  return (
    <Pressable
      ref={ref}
      {...intent(() => void prepare(client, { name: "module", id: module.id, card: module }), 90, () => nav.discard({ name: "module", id: module.id, card: module }))}
      onClick={() => void open(client, { name: "module", id: module.id, card: module })}
      className="flex w-full items-start gap-3 rounded-xl bg-surface p-3 text-left surface-ring"
    >
      <ModuleIcon module={module} size={48} />
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-baseline gap-1">
          <span className="truncate text-body font-semibold">{module.name}</span>
          {module.version && <span className="max-w-[40%] shrink-0 truncate text-meta text-fg-3 tabular-nums">v{module.version}</span>}
          {module.official && <BadgeCheck size={16} strokeWidth={2} role="img" aria-label={s.common.official} className="shrink-0 self-center text-fg-2" />}
          {installed && !module.official && <Check size={16} strokeWidth={2} role="img" aria-label={s.module.installed} className="shrink-0 self-center text-fg-2" />}
        </div>
        {author && (
          <p className="flex min-w-0 items-center gap-1.5 text-meta text-fg-3">
            <Faces module={module} />
            <span className="truncate">{author}</span>
            {module.owner?.admin && <AdminMark />}
            {module.owner?.banned && <BanMark />}
          </p>
        )}
        {description && <p className="mt-1 clamp-2 text-subhead text-fg-2 wrap-anywhere">{description}</p>}
        <div className="mt-2 flex min-h-5 flex-wrap items-center gap-x-3 gap-y-1 text-meta leading-4 text-fg-3 tabular-nums">
          {extra}
          <span className="inline-flex items-center gap-1">
            <ThumbsUp size={14} strokeWidth={1.75} aria-hidden />
            {num(module.likes)}
          </span>
          <span className="inline-flex items-center gap-1">
            <ThumbsDown size={14} strokeWidth={1.75} aria-hidden />
            {num(module.dislikes)}
          </span>
          {exclusive(module.platform) && <span>{platformNames[module.platform]}</span>}
        </div>
      </div>
    </Pressable>
  );
});
