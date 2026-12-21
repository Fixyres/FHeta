import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ConfirmSheet } from "@/blocks/ConfirmSheet";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { problem } from "@/lib/problem";
import { haptic } from "@/lib/telegram";
import type { MyBind, RepoMember } from "@/lib/types";

export const nameOf = (member: RepoMember) => member.name || (member.username ? `@${member.username}` : "FHeta");

export function useRemoval() {
  const { s } = useI18n();
  const client = useQueryClient();
  const [target, setTarget] = useState<RepoMember | null>(null);
  const [asking, setAsking] = useState(false);
  const remove = useMutation({
    mutationFn: (item: RepoMember) => api.removeMember(item.id),
    onSuccess: (_, item) => {
      haptic("success");
      setAsking(false);
      client.setQueryData<MyBind>(["bind"], (old) => old && { ...old, team: old.team?.filter((m) => m.id !== item.id) });
      if (!item.owned) {
        client.removeQueries({ queryKey: ["developer", item.repo] });
        client.removeQueries({ queryKey: ["stats", item.repo] });
      }
      void client.invalidateQueries({ queryKey: ["bind"] });
    },
    onError: () => void client.invalidateQueries({ queryKey: ["bind"] }),
  });
  const ask = (item: RepoMember) => {
    haptic("light");
    remove.reset();
    setTarget(item);
    setAsking(true);
  };
  const sheet = (
    <ConfirmSheet
      open={asking}
      title={target?.owned ? s.bind.removeTitle : s.bind.leaveTitle}
      text={target ? (target.owned ? s.bind.removeText(nameOf(target), target.repo) : s.bind.leaveText(target.repo)) : undefined}
      action={target?.owned ? s.bind.removeMember : s.bind.leave}
      busy={remove.isPending}
      error={problem(remove.error)}
      onClose={() => setAsking(false)}
      onConfirm={() => target && remove.mutate(target)}
    />
  );
  return { ask, sheet };
}
