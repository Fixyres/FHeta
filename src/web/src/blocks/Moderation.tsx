import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { useI18n } from "@/i18n";
import { admin, api } from "@/lib/api";
import { problem } from "@/lib/problem";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import { nav } from "@/nav/store";
import { refresh } from "@/screens/admin/queries";
import { Button } from "@/ui/Button";

type Target = { kind: "module"; id: string; name: string; repo: string | null } | { kind: "collection"; id: string; name: string };

export function RemoveButton({ target }: { target: Target }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const allowed = useMe((me) => me.admin).data;
  const own = useMe((me) => target.kind === "module" && Boolean(me.repo && target.repo && me.repo.toLowerCase() === target.repo.toLowerCase())).data;
  const [confirming, setConfirming] = useState(false);
  const remove = useMutation({
    mutationFn: () => (target.kind === "collection" ? admin.deleteCollection(target.id) : own ? api.dropModule(target.id) : admin.deleteModule(target.id)),
    onSuccess: () => {
      haptic("success");
      setConfirming(false);
      nav.pop();
      client.removeQueries({ queryKey: [target.kind, target.id] });
      void refresh(client);
      for (const key of ["feed", "collections", "developer", "profile", "search", "stats"]) void client.invalidateQueries({ queryKey: [key] });
    },
  });
  if (!allowed && !own) return null;
  const module = target.kind === "module";
  const action = module ? (own ? s.cabinet.deleteModule : s.admin.deleteModule) : s.admin.deleteCollection;
  return (
    <>
      <Button
        variant="danger"
        icon={Trash2}
        aria-label={action}
        onClick={() => {
          haptic("light");
          remove.reset();
          setConfirming(true);
        }}
      />
      <ConfirmSheet
        open={confirming}
        onClose={() => setConfirming(false)}
        title={module ? (own ? s.cabinet.deleteTitle(target.name) : s.admin.confirmModule(target.name)) : s.admin.confirmCollection(target.name)}
        text={own ? s.cabinet.deleteText : s.admin.forever}
        action={action}
        busy={remove.isPending}
        error={problem(remove.error, { module_not_found: s.admin.moduleNotFound, collection_not_found: s.admin.collectionNotFound })}
        onConfirm={() => remove.mutate()}
      />
    </>
  );
}
