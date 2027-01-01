import { useQuery } from "@tanstack/react-query";
import { useShown } from "@/nav/store";
import { bindOptions } from "@/lib/queries";
import type { BindRequest, MyBind } from "@/lib/types";

const pattern = /^(?:(?:https?:\/\/)?(?:www\.)?github\.com\/|git@github\.com:)?([a-z0-9][a-z0-9-]{0,38})\/([\w.-]{1,100}?)(?:\.git)?\/?(?:[/?#].*)?$/i;

export function normalizeRepo(value: string): string | null {
  const text = value.trim();
  const gitea = /^(?:https?:\/\/)?(git\.break\.wtf)\/([a-z0-9][\w.-]{0,38})\/([\w.-]{1,100}?)(?:\.git)?\/?(?:[/?#].*)?$/i.exec(text);
  const [, owner, name] = gitea?.slice(1) ?? pattern.exec(text) ?? [];
  if (!owner || !name || name === "." || name === "..") return null;
  return gitea ? `${gitea[1]!.toLowerCase()}/${owner}/${name}` : `${owner}/${name}`;
}

export function useMyBind() {
  const shown = useShown();
  return useQuery({ ...bindOptions(), refetchInterval: shown ? 20_000 : false, refetchOnWindowFocus: shown });
}

const after = (a: BindRequest, b: BindRequest) => a.created_at > b.created_at;

export function declined({ binding, latest }: MyBind): BindRequest | null {
  if (!latest || (latest.status !== "rejected" && latest.status !== "revoked")) return null;
  if (binding && (latest.status === "revoked" || !after(latest, binding))) return null;
  return latest;
}
