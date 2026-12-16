import { useEffect, useReducer } from "react";
import { ApiError } from "@/lib/api";

export function useRateLimit(error: unknown) {
  const [, refresh] = useReducer((n: number) => n + 1, 0);
  const limited = error instanceof ApiError && error.status === 429;
  const until = limited ? error.retryAt : null;
  const blocked = until !== null && until > Date.now();

  useEffect(() => {
    if (!blocked || until === null) return;
    const timer = setTimeout(refresh, Math.max(0, until - Date.now()) + 1);
    const resume = () => {
      if (!document.hidden && Date.now() >= until) refresh();
    };
    document.addEventListener("visibilitychange", resume);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", resume);
    };
  }, [blocked, until]);

  return { until, blocked, visible: blocked || (limited && until === null) };
}
