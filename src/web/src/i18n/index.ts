import { useSyncExternalStore } from "react";
import { type Lang, langs } from "@/i18n/define";
import { admin } from "@/i18n/strings/admin";
import { banned } from "@/i18n/strings/banned";
import { bind } from "@/i18n/strings/bind";
import { cabinet } from "@/i18n/strings/cabinet";
import { collections } from "@/i18n/strings/collections";
import { comments } from "@/i18n/strings/comments";
import { common } from "@/i18n/strings/common";
import { connect } from "@/i18n/strings/connect";
import { feed } from "@/i18n/strings/feed";
import { module } from "@/i18n/strings/module";
import { profile } from "@/i18n/strings/profile";
import { telegramUser } from "@/lib/telegram";
import type { Localized } from "@/lib/types";

const groups = { banned, common, feed, module, comments, collections, connect, cabinet, bind, profile, admin };

type Strings = { [G in keyof typeof groups]: (typeof groups)[G]["en"] };

function pick(code: string | null | undefined): Lang | null {
  const short = (code ?? "").toLowerCase().slice(0, 2);
  const mapped = ({ ua: "uk", jp: "ja", kz: "kk", be: "ru" } as Record<string, string>)[short] ?? short;
  return langs.find((lang) => lang === mapped) ?? null;
}

function locale(lang: Lang) {
  const number = new Intl.NumberFormat(lang);
  const relative = new Intl.RelativeTimeFormat(lang, { numeric: "auto" });
  const clock = new Intl.DateTimeFormat(lang, { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
  const joined = new Intl.ListFormat(lang, { type: "conjunction" });
  const day = new Intl.DateTimeFormat(lang, { day: "numeric", month: "short" });
  const dated = new Intl.DateTimeFormat(lang, { day: "numeric", month: "short", year: "numeric" });
  const s = Object.fromEntries(Object.entries(groups).map(([name, group]) => [name, group[lang]])) as Strings;
  return {
    lang,
    s,
    num: (value: number | null | undefined) => number.format(value ?? 0),
    clock: (time: number) => clock.format(time),
    list: (items: string[]) => joined.format(items),
    text: (value: Localized | null | undefined) => {
      if (!value) return "";
      return value[lang] || value[({ uk: "ua", ja: "jp", kk: "kz" } as Record<string, string>)[lang] ?? lang] || value.default || value.en || value.ru || Object.values(value).find(Boolean) || "";
    },
    ago: (iso: string) => {
      const date = new Date(iso);
      const minutes = Math.round((Date.now() - date.getTime()) / 60000);
      if (minutes < 60) return relative.format(-Math.max(minutes, 0), "minute");
      if (minutes < 1440) return relative.format(-Math.round(minutes / 60), "hour");
      if (minutes < 10080) return relative.format(-Math.round(minutes / 1440), "day");
      return (date.getFullYear() === new Date().getFullYear() ? day : dated).format(date);
    },
  };
}

type Locale = ReturnType<typeof locale>;

let current = locale(pick(localStorage.getItem("fheta.lang")) ?? pick(telegramUser()?.language_code) ?? "en");
document.documentElement.lang = current.lang;
const listeners = new Set<() => void>();

export function setLang(code: string | null) {
  const lang = pick(code);
  if (!lang) return;
  localStorage.setItem("fheta.lang", lang);
  if (lang === current.lang) return;
  current = locale(lang);
  document.documentElement.lang = lang;
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const useI18n = (): Locale => useSyncExternalStore(subscribe, () => current);

export const i18n = (): Locale => current;
