import type { Route, Tab } from "@/nav/routes";

export function fromStart(start: string): { tab: Tab; route: Route | null } {
  const split = start.indexOf("_");
  const kind = split < 0 ? start : start.slice(0, split);
  const id = split < 0 ? "" : start.slice(split + 1);
  if ((kind === "module" || kind === "diff") && /^[a-z2-7]{12}$/.test(id)) {
    return { tab: "modules", route: kind === "diff" ? { name: "module", id, tab: "diff" } : { name: "module", id } };
  }
  if (kind === "collection" && /^[a-z2-7]{10}$/.test(id)) return { tab: "collections", route: { name: "collection", id } };
  if (start === "tab_collections") return { tab: "collections", route: null };
  if (start === "tab_cabinet") return { tab: "cabinet", route: null };
  if (start === "bind") return { tab: "cabinet", route: { name: "bind" } };
  return { tab: "modules", route: null };
}
