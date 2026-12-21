import { Copy } from "lucide-react";
import { useState } from "react";
import { useI18n } from "@/i18n";
import { copy } from "@/lib/clipboard";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import { Button } from "@/ui/Button";
import { Sheet } from "@/ui/Sheet";

export function ConnectSheet({ open, legacy, onClose }: { open: boolean; legacy?: boolean; onClose: () => void }) {
  const { s } = useI18n();
  const me = useMe();
  const [checking, setChecking] = useState(false);
  const command = `.dlm ${import.meta.env.VITE_MODULE_URL}`;

  const check = async () => {
    setChecking(true);
    const result = await me.refetch();
    setChecking(false);
    if (result.isError) return haptic("error");
    if (result.data?.connected && !(legacy && result.data.legacy)) {
      haptic("success");
      onClose();
    } else haptic("warning");
  };

  return (
    <Sheet open={open} onClose={onClose} title={legacy ? s.connect.updateTitle : s.connect.title}>
      <p className="text-center text-subhead text-fg-2 text-balance">{legacy ? s.connect.updateStep : s.connect.step}</p>
      <div className="mt-4 flex items-center gap-2 rounded-md bg-surface py-2 pr-2 pl-3 surface-ring">
        <code className="min-w-0 flex-1 font-mono text-meta wrap-anywhere text-fg">{command}</code>
        <Button
          size="sm"
          icon={Copy}
          aria-label={s.common.copy}
          onClick={() => copy(command).then(() => haptic("success"))}
        />
      </div>
      <Button variant="primary" block className="mt-4" busy={checking} onClick={check}>
        {s.connect.check}
      </Button>
    </Sheet>
  );
}
