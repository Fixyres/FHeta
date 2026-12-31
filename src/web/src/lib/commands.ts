import type { Me, ModuleCard } from "@/lib/types";

type Command = ModuleCard["commands"][number];

export function commandText(command: Command, userbot: Me["userbot"] | undefined) {
  if (command.kind === "bot") return `/${command.name}`;
  if (!command.inline) return `${userbot?.prefix ?? "."}${command.name}`;
  return userbot?.bot ? `@${userbot.bot} ${command.name}` : command.name;
}
