import { startParam } from "@/lib/telegram";
import type { CommentTarget } from "@/lib/types";
import type { AdminPane, Route, Tab } from "@/nav/routes";

let comment = /^(module|collection)_([a-z2-7]+)_(\d+)$/.exec(startParam());

export function fromStart(start: string): { tab: Tab; route: Route | null } {
  const split = start.indexOf("_");
  const kind = split < 0 ? start : start.slice(0, split);
  const id = split < 0 ? "" : start.slice(split + 1).replace(/_\d+$/, "");
  if ((kind === "module" || kind === "diff") && /^[a-z2-7]{12}$/.test(id)) {
    return { tab: "modules", route: kind === "diff" ? { name: "module", id, tab: "diff" } : { name: "module", id } };
  }
  if (kind === "collection" && /^[a-z2-7]{10}$/.test(id)) return { tab: "modules", route: { name: "collection", id } };
  if (start === "tab_collections") return { tab: "cabinet", route: null };
  if (start === "tab_cabinet") return { tab: "cabinet", route: null };
  if (start === "bind") return { tab: "cabinet", route: { name: "bind" } };
  const review = /^admin_review_(\d+)$/.exec(start);
  if (review) return { tab: "admin", route: { name: "review", id: Number(review[1]) } };
  const user = /^admin_user_(\d{1,16})$/.exec(start);
  if (user) return { tab: "admin", route: { name: "adminUser", id: Number(user[1]) } };
  if (start === "admin" || start === "admin_binds" || start === "admin_log") return { tab: "admin", route: null };
  return { tab: "modules", route: null };
}

export const startPane = (): AdminPane => (startParam() === "admin_binds" ? "binds" : startParam() === "admin_log" ? "log" : "reviews");

export const startComment = (target: CommentTarget): number | null =>
  comment && comment[1] === target.kind && comment[2] === target.id ? Number(comment[3]) : null;

export function dropStartComment() {
  comment = null;
}
