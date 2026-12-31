import { useI18n } from "@/i18n";
import { copy } from "@/lib/clipboard";
import { commandText } from "@/lib/commands";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import type { ModuleCard } from "@/lib/types";
import { Pressable } from "@/ui/Pressable";

export function About({ module }: { module: ModuleCard }) {
  const { s, text } = useI18n();
  const userbot = useMe((me) => me.userbot).data;
  if (!module.commands.length) return null;
  return (
    <div className="mt-6">
      <ul className="relative isolate divide-y divide-hair overflow-hidden rounded-xl bg-surface after:pointer-events-none after:absolute after:inset-0 after:z-10 after:rounded-[inherit] after:shadow-[inset_0_1px_0_var(--shine),inset_0_0_0_1px_var(--hair)] after:content-['']">
        {module.commands.map((command) => {
          const about = text(command.description);
          const line = commandText(command, userbot);
          const label = command.kind ? s.module[command.kind] : command.inline && !userbot?.bot && s.module.inline;
          return (
            <li key={`${command.kind}${command.inline}${command.name}`}>
              <Pressable
                flat
                onClick={() => copy(line).then(() => haptic("success"))}
                className="flex w-full min-w-0 flex-col items-start gap-1 p-3 text-left transition-colors duration-150 active:bg-surface-2"
              >
                <span className="flex max-w-full min-w-0 items-baseline gap-2">
                  <code className="min-w-0 truncate rounded-xs bg-accent-soft px-2 font-mono text-meta text-fg">{line}</code>
                  {label && <span className="shrink-0 text-footnote text-fg-3">{label}</span>}
                </span>
                {about && <span className="text-subhead text-fg-2 wrap-anywhere">{about}</span>}
              </Pressable>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
