export const tabs = ["modules", "collections", "cabinet"] as const;

export type Tab = (typeof tabs)[number];

export type ModuleTab = "comments" | "code" | "diff" | "history";

export type Route =
  | { name: "module"; id: string; tab?: ModuleTab }
  | { name: "collection"; id: string }
  | { name: "developer"; repo: string }
  | { name: "bind" };
