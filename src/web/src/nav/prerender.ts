import { useCallback, useContext, useRef } from "react";
import { calmIn, idle } from "@/lib/idle";
import { LayerContext, useForeground } from "@/nav/layer";
import type { Route } from "@/nav/routes";
import { nav } from "@/nav/store";

export function createPrerender() {
  const mounts = new Set<() => void>();
  let scheduled = false;
  function pump() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => idle(() => {
      scheduled = false;
      const next = mounts.values().next().value;
      if (!next) return;
      if (calmIn() < 340) {
        mounts.delete(next);
        next();
      }
      if (mounts.size) pump();
    }, 350));
  }

  function schedule(mount: () => void) {
    mounts.add(mount);
    if (mounts.size === 1) pump();
    return () => mounts.delete(mount);
  }

  const links = new WeakMap<Element, (visible: boolean) => void>();
  const nearby = new Set<Element>();
  function sync(node: Element) {
    links.get(node)?.(nearby.has(node) && !node.closest('[aria-hidden="true"],[inert]'));
  }

  const observer = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) {
      if (!links.has(target)) continue;
      if (isIntersecting) nearby.add(target);
      else nearby.delete(target);
      sync(target);
    }
  }, { rootMargin: "80px 0px" });

  const changes = new MutationObserver((records) => {
    for (const node of nearby) {
      if (records.some(({ target }) => target.contains(node))) sync(node);
    }
  });
  let count = 0;
  function observe(node: Element, toggle: (visible: boolean) => void) {
    if (!count++) changes.observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ["aria-hidden", "inert"] });
    links.set(node, toggle);
    observer.observe(node);
    return () => {
      observer.unobserve(node);
      nearby.delete(node);
      links.delete(node);
      if (!--count) changes.disconnect();
    };
  }
  return { observe, schedule };
}

export function usePrerender(key: string, resolve: () => Route | null | Promise<Route | null>) {
  const { tab, previews } = useContext(LayerContext);
  const foreground = useForeground();
  const latest = useRef(resolve);
  latest.current = resolve;
  return useCallback((node: HTMLButtonElement | null) => {
    if (!node || !foreground || !key || !previews) return;
    let stop: (() => void) | undefined;
    const toggle = (visible: boolean) => {
      if (!visible) {
        stop?.();
        stop = undefined;
      } else if (!stop) {
        let cancelled = false;
        let release: (() => void) | undefined;
        let unschedule = () => {};
        const cancel = idle(async () => {
          const route = await latest.current();
          if (cancelled || !route) return;
          unschedule = previews.schedule(() => {
            release = nav.retain(tab, route);
          });
        }, 500);
        stop = () => {
          cancelled = true;
          cancel();
          unschedule();
          release?.();
        };
      }
    };
    const unobserve = previews.observe(node, toggle);
    return () => {
      stop?.();
      unobserve();
    };
  }, [foreground, tab, key, previews]);
}
