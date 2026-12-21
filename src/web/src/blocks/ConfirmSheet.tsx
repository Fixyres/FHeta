import type { ReactNode } from "react";
import { useI18n } from "@/i18n";
import { Button } from "@/ui/Button";
import { Sheet } from "@/ui/Sheet";

type Props = {
  open: boolean;
  onClose: () => void;
  title: string;
  text?: string;
  action: string;
  busy?: boolean;
  error?: string | null;
  onConfirm: () => void;
  children?: ReactNode;
};

export function ConfirmSheet({ open, onClose, title, text, action, busy, error, onConfirm, children }: Props) {
  const { s } = useI18n();
  return (
    <Sheet open={open} onClose={onClose}>
      <h2 className="mt-1 text-center text-headline font-semibold text-balance wrap-anywhere">{title}</h2>
      {text && <p className="mt-2 text-center text-subhead text-fg-2 text-balance">{text}</p>}
      {children && <div className="mt-4">{children}</div>}
      {error && (
        <p role="alert" className="mt-3 text-center text-meta text-bad wrap-anywhere">
          {error}
        </p>
      )}
      <div className="mt-4 grid grid-cols-1 gap-2">
        <Button variant="danger" block busy={busy} onClick={onConfirm}>
          {action}
        </Button>
        <Button variant="secondary" block onClick={onClose}>
          {s.common.cancel}
        </Button>
      </div>
    </Sheet>
  );
}
