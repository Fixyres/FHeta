import { createContext, type RefObject, useContext } from "react";
import type { Tab } from "@/nav/routes";

export const LayerContext = createContext<{ tab: Tab; root: boolean }>({ tab: "modules", root: true });

export const ScrollContext = createContext<RefObject<HTMLDivElement | null>>({ current: null });

export const useScroller = () => useContext(ScrollContext);

export const ForegroundContext = createContext(true);

export const useForeground = () => useContext(ForegroundContext);
