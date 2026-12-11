type Scheme = "light" | "dark";

type Haptic = "light" | "medium" | "heavy" | "select" | "success" | "warning" | "error";

export type TelegramUser = {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  language_code?: string;
  photo_url?: string;
};

type WebApp = {
  initData: string;
  initDataUnsafe: { user?: TelegramUser; start_param?: string };
  colorScheme: Scheme;
  platform: string;
  ready(): void;
  expand(): void;
  disableVerticalSwipes?(): void;
  setHeaderColor?(color: string): void;
  setBackgroundColor?(color: string): void;
  setBottomBarColor?(color: string): void;
  onEvent(event: "themeChanged" | "activated", handler: () => void): void;
  onEvent(event: "viewportChanged", handler: (event: { isStateStable: boolean }) => void): void;
  openTelegramLink(url: string): void;
  openLink(url: string): void;
  shareMessage?(id: string, callback?: (sent: boolean) => void): void;
  downloadFile?(params: { url: string; file_name: string }, callback?: (accepted: boolean) => void): void;
  isVersionAtLeast(version: string): boolean;
  BackButton: { show(): void; hide(): void; onClick(handler: () => void): void; offClick(handler: () => void): void };
  HapticFeedback?: {
    impactOccurred(style: "light" | "medium" | "heavy"): void;
    notificationOccurred(type: "success" | "warning" | "error"): void;
    selectionChanged(): void;
  };
};

declare global {
  interface Window {
    Telegram?: { WebApp?: WebApp };
  }
}

const app = window.Telegram?.WebApp;

export const inTelegram = Boolean(app?.initData);

const bot = document.querySelector<HTMLMetaElement>('meta[name="bot"]')?.content ?? "";

if (!inTelegram) location.replace(`${import.meta.env.VITE_TELEGRAM_URL}/${bot}?startapp`);

export const tg = app as WebApp;

export function shareLink(start: string, text: string) {
  const link = `${import.meta.env.VITE_TELEGRAM_URL}/${bot}?startapp=${start}`;
  tg.openTelegramLink(`${import.meta.env.VITE_TELEGRAM_URL}/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`);
}

export const telegramUser = (): TelegramUser | undefined => app?.initDataUnsafe.user;

export const startParam = (): string => app?.initDataUnsafe.start_param ?? "";

export function haptic(kind: Haptic) {
  const feedback = tg.HapticFeedback;
  if (!feedback) return;
  if (kind === "select") feedback.selectionChanged();
  else if (kind === "light" || kind === "medium" || kind === "heavy") feedback.impactOccurred(kind);
  else feedback.notificationOccurred(kind);
}

function paint() {
  const root = document.documentElement;
  root.dataset.theme = tg.colorScheme === "light" ? "light" : "dark";
  const bg = getComputedStyle(root).getPropertyValue("--bg").trim();
  tg.setHeaderColor?.(bg);
  tg.setBackgroundColor?.(bg);
  tg.setBottomBarColor?.(bg);
}

export function boot() {
  if (tg.platform === "android") document.documentElement.dataset.os = "android";
  tg.ready();
  tg.expand();
  tg.disableVerticalSwipes?.();
  paint();
  tg.onEvent("themeChanged", paint);
}
