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

export const nav = {
  push(route: Route) {
    const stack = [...state.stacks[state.tab], { key: ++key, route }];
    set({ ...state, stacks: { ...state.stacks, [state.tab]: stack } });
  },
  pop() {
    const stack = state.stacks[state.tab];
    if (stack.length) set({ ...state, stacks: { ...state.stacks, [state.tab]: stack.slice(0, -1) } });
  },
  tab(tab: Tab) {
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
