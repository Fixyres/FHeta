import { useContext, useSyncExternalStore } from "react";
import { ForegroundContext, LayerContext } from "@/nav/layer";
import type { Route, Tab } from "@/nav/routes";
import { fromStart } from "@/nav/start";
import { calmIn, idle } from "@/lib/idle";
import { startParam } from "@/lib/telegram";

type Entry = { key: number; route: Route };

type State = { tab: Tab; stacks: Record<Tab, Entry[]>; seen: Tab[] };

let key = 0;
const start = fromStart(startParam());
const stacks: Record<Tab, Entry[]> = { modules: [], cabinet: [], admin: [] };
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

export function useShown() {
  const { tab, root } = useContext(LayerContext);
  const foreground = useContext(ForegroundContext);
  const top = useSyncExternalStore(subscribe, () => state.tab === tab && (!root || state.stacks[tab].length === 0));
  return foreground && top;
}

type Preview = { tab: Tab; entry: Entry } | null;

let preview: Preview = null;
let expiry = 0;
const previewers = new Set<() => void>();
const waiting = new Map<number, { promise: Promise<void>; resolve: () => void }>();

const identity = (route: Route) =>
  [route.name, "id" in route ? route.id : "", "repo" in route ? route.repo : "", "tab" in route ? (route.tab ?? "") : ""].join(":");

function showPreview(next: Preview) {
  if (preview && preview !== next && !ghosts.some((ghost) => ghost.entry === preview?.entry)) waiting.delete(preview.entry.key);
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

type Ghost = { tab: Tab; entry: Entry; links: number };

let ghosts: Ghost[] = [];

export const currentGhosts = () => ghosts;

function setGhosts(next: Ghost[]) {
  for (const ghost of ghosts) if (!next.includes(ghost)) waiting.delete(ghost.entry.key);
  ghosts = next;
  for (const listener of previewers) listener();
}

function expect(key: number) {
  let resolve = () => {};
  const promise = new Promise<void>((done) => {
    resolve = done;
  });
  waiting.set(key, { promise, resolve });
  return promise;
}

const ghostOf = (route: Route) => ghosts.find((ghost) => ghost.tab === state.tab && identity(ghost.entry.route) === identity(route));

export const nav = {
  push(route: Route) {
    const ghost = ghostOf(route);
    const ready = preview && preview.tab === state.tab && identity(preview.entry.route) === identity(route) ? preview.entry : (ghost?.entry ?? null);
    if (preview) showPreview(null);
    if (ghost) setGhosts(ghosts.filter((item) => item !== ghost));
    const stack = [...state.stacks[state.tab], ready ?? { key: ++key, route }];
    set({ ...state, stacks: { ...state.stacks, [state.tab]: stack } });
  },
  prepared(route: Route) {
    return Boolean(ghostOf(route) || (preview && preview.tab === state.tab && identity(preview.entry.route) === identity(route)));
  },
  prepare(route: Route): Promise<void> {
    const ghost = ghostOf(route);
    if (ghost) return waiting.get(ghost.entry.key)?.promise ?? Promise.resolve();
    if (preview && preview.tab === state.tab && identity(preview.entry.route) === identity(route)) {
      showPreview(preview);
      return waiting.get(preview.entry.key)?.promise ?? Promise.resolve();
    }
    const entry = { key: ++key, route };
    const promise = expect(entry.key);
    showPreview({ tab: state.tab, entry });
    return promise;
  },
  retain(tab: Tab, route: Route) {
    const id = identity(route);
    if (state.tab !== tab || state.stacks[tab].some((entry) => identity(entry.route) === id)) return;
    let ghost = ghostOf(route);
    if (!ghost) {
      const ahead = preview?.tab === tab && identity(preview.entry.route) === id;
      const entry = ahead && preview ? preview.entry : { key: ++key, route };
      if (!ahead) expect(entry.key);
      ghost = { tab, entry, links: 0 };
      setGhosts([...ghosts, ghost]);
    }
    const retained = ghost;
    retained.links++;
    return () => {
      if (--retained.links) return;
      const expire = () => {
        if (retained.links || !ghosts.includes(retained)) return;
        const busy = calmIn();
        if (busy) setTimeout(expire, busy + 20);
        else setGhosts(ghosts.filter((item) => item !== retained));
      };
      setTimeout(() => idle(expire, 800), 2000);
    };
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
  warm(admin: boolean) {
    const missing = (["modules", "cabinet", "admin"] as const).filter((tab) => (admin || tab !== "admin") && !state.seen.includes(tab));
    if (missing.length) set({ ...state, seen: [...state.seen, ...missing] });
  },
  scroller(tab: Tab, node: HTMLElement | null) {
    if (node) scrollers.set(tab, node);
    else scrollers.delete(tab);
  },
};
