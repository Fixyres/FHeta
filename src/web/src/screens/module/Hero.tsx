import { useQueryClient } from "@tanstack/react-query";
import { BadgeCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Backdrop } from "@/blocks/Backdrop";
import { useI18n } from "@/i18n";
import { authors } from "@/lib/authors";
import { cn } from "@/lib/cn";
import { imageState, loadImage } from "@/lib/images";
import { haptic, tg } from "@/lib/telegram";
import type { ModuleCard } from "@/lib/types";
import { developerIntent } from "@/lib/queries";
import { nav } from "@/nav/store";
import { Badge } from "@/ui/Badge";
import { Glass } from "@/ui/Glass";
import { Avatar, Img, ModuleIcon } from "@/ui/Img";
import { Pressable } from "@/ui/Pressable";
import { AdminMark } from "@/ui/AdminMark";
import { BanMark } from "@/ui/BanMark";

export type Shown = ModuleCard & { updated_at?: string };

function useBanner(src: string | null) {
  const [broken, setBroken] = useState(() => imageState(src) === "broken");
  useEffect(() => {
    if (!src) return;
    let alive = true;
    loadImage(src).catch(() => alive && setBroken(true));
    return () => {
      alive = false;
    };
  }, [src]);
  return src && !broken ? src : null;
}

const shape = (size: [number, number] | null) => (size ? Math.min(3, Math.max(4 / 3, size[0] / size[1])) : 2);

function Author({ name, photo, repo, username, banned, admin }: { name: string; photo: string | null; repo: string | null; username?: string; banned?: boolean; admin?: boolean }) {
  const client = useQueryClient();
  return (
    <Pressable
      {...developerIntent(client, repo)}
      onClick={() => {
        haptic("light");
        if (repo) nav.push({ name: "developer", repo });
        else tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/${username}`);
      }}
      className="flex h-8 max-w-full min-w-0 items-center gap-2 rounded-full py-1 pr-3 pl-1 transition-colors duration-200 active:bg-surface-2"
    >
      <Avatar src={photo} name={name} size={24} />
      <span className="min-w-0 truncate">{name}</span>
      {admin && <AdminMark />}
      {banned && <BanMark />}
    </Pressable>
  );
}

function Byline({ module }: { module: Shown }) {
  const { owner, coauthors } = authors(module);
  if (!owner && !coauthors.length)
    return module.author ? <p className="truncate text-subhead leading-8 font-medium text-fg-2">{module.author}</p> : null;
  return (
    <div className="-ml-1 flex max-w-full min-w-0 flex-wrap self-start text-subhead font-medium text-fg-2">
      {owner && <Author name={owner.name || (owner.username ? `@${owner.username}` : owner.repo)} photo={owner.photo} repo={owner.repo} banned={owner.banned} admin={owner.admin} />}
      {coauthors.map((item) => (
        <Author key={item.username} name={item.name || `@${item.username}`} photo={item.photo} repo={item.repo} username={item.username} />
      ))}
    </div>
  );
}

export function Hero({ module }: { module: Shown }) {
  const { s, ago, text } = useI18n();
  const banner = useBanner(module.banner);
  const description = text(module.description);
  const height = `100cqw / ${shape(module.banner_size)}`;
  return (
    <header className="@container">
      {banner && (
        <div className="frame relative overflow-hidden rounded-2xl bg-surface" style={{ aspectRatio: shape(module.banner_size) }}>
          <Img src={banner} />
        </div>
      )}
      <Glass
        behind={
          <>
            <Backdrop src={module.banner ?? module.icon} at={banner ? { x: "12px", y: `var(--head) + ${height} - 40px` } : { x: "0px", y: "var(--head)" }} />
            {banner && (
              <div
                className="absolute -left-3 w-[100cqw] overflow-hidden mask-b-from-[calc(100%-40px)]"
                style={{
                  height: `calc(${height} + 40px)`,
                  top: `calc(40px - ${height})`,
                }}
              >
                <div className="absolute -inset-6">
                  <Img src={banner} className="blur-[24px]" />
                </div>
              </div>
            )}
          </>
        }
        className={cn("rounded-2xl p-3", banner && "mx-3 -mt-10")}
      >
        <div className="flex items-center gap-3">
          <ModuleIcon module={module} size={72} />
          <div className="flex min-w-0 flex-1 flex-col">
            <h1 className="clamp-2 text-title font-semibold tracking-tight wrap-anywhere">{module.name}</h1>
            <Byline module={module} />
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-meta leading-5 text-fg-2 tabular-nums">
              {module.version && <span className="max-w-full truncate">v{module.version}</span>}
              {module.official && <Badge icon={BadgeCheck}>{s.common.official}</Badge>}
              {module.platform === "ataraxia" && <span>Ataraxia</span>}
              {module.updated_at && <span>{ago(module.updated_at)}</span>}
            </div>
          </div>
        </div>
        {description && <p className="mt-3 border-t border-hair pt-3 text-subhead leading-5 whitespace-pre-wrap text-fg-2 wrap-anywhere">{description}</p>}
      </Glass>
    </header>
  );
}
