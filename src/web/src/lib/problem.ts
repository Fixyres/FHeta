import { i18n } from "@/i18n";
import { ApiError } from "@/lib/api";

export function problem(error: unknown, known: Record<string, string> = {}) {
  if (!error) return null;
  const { s } = i18n();
  if (error instanceof ApiError && error.status === 429) return s.common.slow;
  if (error instanceof ApiError && error.detail && known[error.detail]) return known[error.detail];
  return s.common.failed;
}
