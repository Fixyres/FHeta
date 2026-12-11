import { Send } from "lucide-react";
import { useEffect } from "react";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { type Ban, setBan } from "@/lib/banned";
import { tg } from "@/lib/telegram";
import { Button } from "@/ui/Button";

export function Banned({ ban }: { ban: Ban }) {
  const { s, lang } = useI18n();
  useEffect(() => {
    api.me().then(() => setBan(null), () => undefined);
  }, []);
  const at = new Intl.DateTimeFormat(lang, { dateStyle: "medium", timeStyle: "short" }).format(new Date(ban.at));
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center px-6 pt-[var(--safe-top)] pb-[var(--floor)] text-center">
      <h1 className="text-title font-semibold text-fg">{s.banned.title}</h1>
      <dl className="mt-6 grid w-full max-w-sm gap-3 rounded-lg bg-surface p-4 text-left surface-ring">
        <div>
          <dt className="text-footnote text-fg-3">{s.banned.reason}</dt>
          <dd className="mt-0.5 text-body text-fg break-words">{ban.reason || s.banned.noReason}</dd>
        </div>
        <div>
          <dt className="text-footnote text-fg-3">{s.banned.date}</dt>
          <dd className="mt-0.5 text-body text-fg tabular-nums">{at}</dd>
        </div>
      </dl>
      <p className="mt-5 max-w-sm text-subhead text-fg-3">{s.banned.hint}</p>
      <Button className="mt-4" icon={Send} onClick={() => tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/Fixyres`)}>
        {s.banned.contact}
      </Button>
    </main>
  );
}
