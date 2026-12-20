import type { ModuleCard } from "@/lib/types";

export function authors({ owner, coauthors }: Pick<ModuleCard, "owner" | "coauthors">) {
  if (!owner) return { owner, coauthors };
  const name = owner.name?.trim().toLowerCase();
  const same = (item: ModuleCard["coauthors"][number]) =>
    owner.username?.toLowerCase() === item.username.toLowerCase() || item.repo?.toLowerCase() === owner.repo.toLowerCase() || Boolean(name && item.name?.trim().toLowerCase() === name);
  const twin = coauthors.find(same);
  return {
    owner: { ...owner, name: owner.name || twin?.name || null, username: owner.username ?? twin?.username ?? null, photo: owner.photo ?? twin?.photo ?? null },
    coauthors: coauthors.filter((item) => !same(item)),
  };
}
