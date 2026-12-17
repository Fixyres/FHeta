import { CalendarClock, type LucideIcon, MessageSquareWarning, Send, ShieldBan } from "lucide-react";
import { type ReactNode, useEffect } from "react";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { type Ban, setBan } from "@/lib/banned";
import { tg } from "@/lib/telegram";
import { Button } from "@/ui/Button";
import { Glass } from "@/ui/Glass";

function Row({ icon: Icon, label, children }: { icon: LucideIcon; label: string; children: ReactNode }) {
  return (
    <div className="flex items-start gap-3 px-3 py-2.5">
      <Icon size={20} strokeWidth={1.75} aria-hidden className="mt-2 shrink-0 text-fg-3" />
      <div className="min-w-0 flex-1">
        <p className="text-footnote text-fg-3">{label}</p>
        <p className="mt-0.5 text-body text-fg break-words">{children}</p>
      </div>
    </div>
  );
}

export function Banned({ ban }: { ban: Ban }) {
  const { s, lang } = useI18n();
  useEffect(() => {
    api.me().then(() => setBan(null), () => undefined);
  }, []);
  const at = new Intl.DateTimeFormat(lang, { dateStyle: "medium", timeStyle: "short" }).format(new Date(ban.at));
  return (
    <main className="flex min-h-dvh flex-col px-4 pt-[var(--safe-top)] pb-[var(--floor)]">
      <div className="flex flex-1 flex-col items-center justify-center py-8 text-center">
        <div className="grid size-20 place-items-center rounded-full bg-surface-2 text-fg-2">
          <ShieldBan size={36} strokeWidth={1.75} aria-hidden />
        </div>
        <h1 className="mt-5 text-title font-semibold tracking-tight text-fg">{s.banned.title}</h1>
        <p className="mt-2 max-w-xs text-subhead text-fg-3">{s.banned.hint}</p>
        <Glass className="mt-6 w-full max-w-sm rounded-2xl p-1 text-left">
          <Row icon={MessageSquareWarning} label={s.banned.reason}>
            {ban.reason || s.banned.noReason}
          </Row>
          <div className="mx-3 border-t border-hair" />
          <Row icon={CalendarClock} label={s.banned.date}>
            <span className="tabular-nums">{at}</span>
          </Row>
        </Glass>
      </div>
      <Button
        variant="primary"
        block
        icon={Send}
        className="mx-auto max-w-sm"
        onClick={() => tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/Fixyres`)}
      >
        {s.banned.contact}
      </Button>
    </main>
  );
}
