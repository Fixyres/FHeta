import { useEffect, useReducer } from "react";
import { useI18n } from "@/i18n";
import { ApiError } from "@/lib/api";

export function useRateLimit(error: unknown) {
  const { s, wait } = useI18n();
  const [, tick] = useReducer((n: number) => n + 1, 0);
  const limited = error instanceof ApiError && error.status === 429;
  const until = limited ? error.retryAt : null;
  const seconds = until ? Math.ceil((until - Date.now()) / 1000) : 0;
  const blocked = seconds > 0;
  useEffect(() => {
    if (!blocked) return;
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [blocked, until]);
  const message = blocked ? s.common.retryAfter(wait(seconds)) : limited && !until ? s.common.slow : null;
  return { message, blocked };
}
