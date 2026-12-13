import { useSyncExternalStore } from "react";
import type { Route, Tab } from "@/nav/routes";
import { fromStart } from "@/nav/start";
import { startParam } from "@/lib/telegram";

type Entry = { key: number; route: Route };

type State = { tab: Tab; stacks: Record<Tab, Entry[]>; seen: Tab[] };

let key = 0;
const start = fromStart(startParam());
const stacks: Record<Tab, Entry[]> = { modules: [], collections: [], cabinet: [] };
if (start.route) stacks[start.tab] = [{ key: ++key, route: start.route }];
let state: State = { tab: start.tab, stacks, seen: [start.tab] };
const listeners = new Set<() => void>();
const scrollers = new Map<Tab, HTMLElement>();

function set(next: State) {
  state = next;
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export const useNav = () => useSyncExternalStore(subscribe, () => state);

type Preview = { tab: Tab; entry: Entry } | null;

let preview: Preview = null;
let expiry = 0;
const previewers = new Set<() => void>();
const waiting = new Map<number, { promise: Promise<void>; resolve: () => void }>();

const identity = (route: Route) =>
  [route.name, "id" in route ? route.id : "", "repo" in route ? route.repo : "", "tab" in route ? (route.tab ?? "") : ""].join(":");

function showPreview(next: Preview) {
  if (preview && preview !== next) waiting.delete(preview.entry.key);
  preview = next;
  clearTimeout(expiry);
  if (next) expiry = window.setTimeout(() => preview === next && showPreview(null), 6000);
  for (const listener of previewers) listener();
}

export function subscribePreview(listener: () => void) {
  previewers.add(listener);
  return () => {
    previewers.delete(listener);
  };
}

export const currentPreview = () => preview;

export const nav = {
  push(route: Route) {
    const ready = preview && preview.tab === state.tab && identity(preview.entry.route) === identity(route) ? preview.entry : null;
    if (preview) showPreview(null);
    const stack = [...state.stacks[state.tab], ready ?? { key: ++key, route }];
    set({ ...state, stacks: { ...state.stacks, [state.tab]: stack } });
  },
  prepare(route: Route): Promise<void> {
    if (preview && preview.tab === state.tab && identity(preview.entry.route) === identity(route)) {
      showPreview(preview);
      return waiting.get(preview.entry.key)?.promise ?? Promise.resolve();
    }
    const entry = { key: ++key, route };
    let resolve = () => {};
    const promise = new Promise<void>((done) => {
      resolve = done;
    });
    waiting.set(entry.key, { promise, resolve });
    showPreview({ tab: state.tab, entry });
    return promise;
  },
  ready(key: number) {
    waiting.get(key)?.resolve();
  },
  discard(route?: Route) {
    if (preview && (!route || identity(preview.entry.route) === identity(route))) showPreview(null);
  },
  pop() {
    const stack = state.stacks[state.tab];
    if (stack.length) set({ ...state, stacks: { ...state.stacks, [state.tab]: stack.slice(0, -1) } });
  },
  tab(tab: Tab) {
    if (preview) showPreview(null);
    if (tab !== state.tab) {
      set({ ...state, tab, seen: state.seen.includes(tab) ? state.seen : [...state.seen, tab] });
    } else if (state.stacks[tab].length) {
      set({ ...state, stacks: { ...state.stacks, [tab]: [] } });
    } else {
      scrollers.get(tab)?.scrollTo({ top: 0, behavior: "smooth" });
    }
  },
  warm() {
    const missing = (["modules", "collections", "cabinet"] as const).filter((tab) => !state.seen.includes(tab));
    if (missing.length) set({ ...state, seen: [...state.seen, ...missing] });
  },
  scroller(tab: Tab, node: HTMLElement | null) {
    if (node) scrollers.set(tab, node);
    else scrollers.delete(tab);
  },
};
