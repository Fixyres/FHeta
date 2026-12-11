import { useEffect, useState } from "react";

export function useDebounced<T>(value: T, delay: number, instant?: (value: T) => boolean): T {
  const [settled, setSettled] = useState(value);
  const now = instant?.(value) ?? false;
  useEffect(() => {
    if (now) {
      setSettled(value);
      return;
    }
    const timer = window.setTimeout(() => setSettled(value), delay);
    return () => window.clearTimeout(timer);
  }, [value, delay, now]);
  return now ? value : settled;
}
