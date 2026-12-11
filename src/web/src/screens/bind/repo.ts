import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { BindRequest, MyBind } from "@/lib/types";

const pattern = /^(?:(?:https?:\/\/)?(?:www\.)?github\.com\/|git@github\.com:)?([a-z0-9][a-z0-9-]{0,38})\/([\w.-]{1,100}?)(?:\.git)?\/?(?:[/?#].*)?$/i;

export function normalizeRepo(value: string): string | null {
  const match = pattern.exec(value.trim());
  const [, owner, name] = match ?? [];
  if (!owner || !name || name === "." || name === "..") return null;
  return `${owner}/${name}`;
}

export const useMyBind = () => useQuery({ queryKey: ["bind"], queryFn: api.myBind, staleTime: 15_000 });

const after = (a: BindRequest, b: BindRequest) => a.created_at > b.created_at;

export function declined({ binding, latest }: MyBind): BindRequest | null {
  if (!latest || (latest.status !== "rejected" && latest.status !== "revoked")) return null;
  if (binding && (latest.status === "revoked" || !after(latest, binding))) return null;
  return latest;
}
