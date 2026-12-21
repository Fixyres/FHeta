import { ArrowUpRight, Send } from "lucide-react";
import { Backdrop } from "@/blocks/Backdrop";
import { useI18n } from "@/i18n";
import { haptic, tg } from "@/lib/telegram";
import type { ModuleCard } from "@/lib/types";
import { Button } from "@/ui/Button";
import { Glass } from "@/ui/Glass";
import { Avatar } from "@/ui/Img";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";

export type Author = Omit<NonNullable<ModuleCard["owner"]>, "repo"> & { repo: string | null };

export function Hero({ author }: { author: Author }) {
  const { s } = useI18n();
  const name = author.name || (author.username ? `@${author.username}` : author.repo);
  const open = (url: string, telegram: boolean) => {
    haptic("light");
    if (telegram) tg.openTelegramLink(url);
    else tg.openLink(url);
  };
  return (
    <>
      <Backdrop src={author.photo} />
      <div className="relative">
        <Glass behind={<Backdrop src={author.photo} at={{ x: "0px", y: "var(--head)" }} />} className="flex items-center gap-3 rounded-2xl p-3">
          <Avatar src={author.photo} name={name} size={72} />
          <div className="min-w-0 flex-1">
            <h1 className="clamp-2 text-title font-semibold tracking-tight wrap-anywhere">{name}</h1>
            {(author.admin || author.banned) && (
              <div className="mt-1 flex gap-1.5">
                {author.admin && <AdminMark />}
                {author.banned && <BanMark />}
              </div>
            )}
            {author.name && author.username && <p className="truncate text-subhead leading-8 font-medium text-fg-2">@{author.username}</p>}
          </div>
        </Glass>
        <div className="mt-4 flex gap-2">
          {author.username && (
            <Button variant="primary" icon={Send} onClick={() => open(`${import.meta.env.VITE_TELEGRAM_URL}/${author.username}`, true)} className="flex-1">
              {s.profile.message}
            </Button>
          )}
          {author.repo && (
            <Button icon={ArrowUpRight} onClick={() => open(`${import.meta.env.VITE_GITHUB_URL}/${author.repo}`, false)} className="flex-1">
              {s.profile.repo}
            </Button>
          )}
        </div>
      </div>
    </>
  );
}
