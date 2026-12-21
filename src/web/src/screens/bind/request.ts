import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { useRateLimit } from "@/lib/rateLimit";
import { haptic } from "@/lib/telegram";
import type { BindRequest, MyBind } from "@/lib/types";
import { normalizeRepo } from "@/screens/bind/repo";

function update(client: ReturnType<typeof useQueryClient>, patch: Partial<MyBind>) {
  client.setQueryData<MyBind>(["bind"], (old) => ({ binding: null, pending: null, latest: null, ...old, ...patch }));
}

export function useRequest(initial: string, binding: BindRequest | null, onSent: () => void) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [value, setValue] = useState(initial);
  const repo = normalizeRepo(value);
  const same = Boolean(repo && binding && repo.toLowerCase() === binding.repo.toLowerCase());
  const send = useMutation({
    mutationFn: api.bind,
    onSuccess: (request) => {
      haptic("success");
      update(client, { pending: request });
      onSent();
    },
  });
  const limit = useRateLimit(send.error);
  const known: Record<string, string> = {
    invalid_repo: s.bind.invalid,
    repo_not_found: s.bind.notFound,
    repo_already_yours: s.bind.yours,
    repo_ignored: s.admin.repoIgnored,
  };
  const failure = send.error instanceof ApiError && send.error.detail ? known[send.error.detail] : undefined;
  const change = (next: string) => {
    setValue(next);
    if (send.isError && !limit.blocked) send.reset();
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!repo || same || send.isPending || limit.blocked) return;
    send.mutate(repo);
  };
  return { value, change, submit, repo, limit, error: failure ?? (same ? s.bind.yours : undefined), busy: send.isPending, ready: Boolean(repo) && !same && !limit.blocked };
}

export function useCancel() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: api.unbind,
    meta: { quiet: true },
    onSuccess: () => {
      haptic("success");
      update(client, { pending: null });
    },
    onError: (failure) => {
      if (failure instanceof ApiError && failure.status === 404) update(client, { pending: null });
      else haptic("error");
    },
  });
}
