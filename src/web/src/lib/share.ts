import { i18n } from "@/i18n";
import { api } from "@/lib/api";
import { shareLink, tg } from "@/lib/telegram";

export async function share(kind: "module" | "collection", id: string, name: string) {
  if (tg.shareMessage && tg.isVersionAtLeast("8.0")) {
    try {
      const prepared = await api.share({ kind, id, lang: i18n().lang });
      tg.shareMessage(prepared.id);
      return;
    } catch {}
  }
  shareLink(`${kind}_${id}`, name);
}
