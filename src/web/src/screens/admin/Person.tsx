import type { ReactNode } from "react";
import { useI18n } from "@/i18n";
import type { Who } from "@/lib/types";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";
import { Avatar } from "@/ui/Img";

export const who = (person: { id: number; name: string | null; username?: string | null } | null | undefined) =>
  person ? (person.name && /[\p{L}\p{N}]/u.test(person.name) ? person.name : person.username ? `@${person.username}` : String(person.id)) : "FHeta";

export function Person({ person, banned, admin, trailing }: { person: Who; banned?: boolean; admin?: boolean; trailing?: ReactNode }) {
  const { s } = useI18n();
  const known = person.name || person.username;
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Avatar src={person.photo} name={who(person)} size={40} />
      <div className="min-w-0 flex-1">
        <p className="flex min-w-0 items-center gap-1.5">
          <span className="truncate text-body font-medium">{who(person)}</span>
          {admin && <AdminMark />}
          {banned && <BanMark />}
        </p>
        <p className="truncate text-meta text-fg-3 tabular-nums">{known ? [person.username && `@${person.username}`, person.id].filter(Boolean).join(" · ") : s.admin.unseen}</p>
      </div>
      {trailing}
    </div>
  );
}
