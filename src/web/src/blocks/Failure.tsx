import { CloudOff } from "lucide-react";
import { useI18n } from "@/i18n";
import { ApiError } from "@/lib/api";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";

export function Failure({ error, onRetry, fill, className }: { error: unknown; onRetry: () => void; fill?: boolean; className?: string }) {
  const { s } = useI18n();
  const slow = error instanceof ApiError && error.status === 429;
  return (
    <EmptyState
      icon={CloudOff}
      fill={fill}
      className={className}
      title={slow ? s.common.slow : s.common.offline}
      action={
        <Button size="sm" onClick={onRetry}>
          {s.common.retry}
        </Button>
      }
    />
  );
}
