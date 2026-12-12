import { memo } from "react";
import type { Route, Tab } from "@/nav/routes";
import { BindScreen } from "@/screens/bind/BindScreen";
import { CabinetScreen } from "@/screens/cabinet/CabinetScreen";
import { CollectionScreen } from "@/screens/collection/CollectionScreen";
import { CollectionsScreen } from "@/screens/collections/CollectionsScreen";
import { DeveloperScreen } from "@/screens/developer/DeveloperScreen";
import { FeedScreen } from "@/screens/feed/FeedScreen";
import { ModuleScreen } from "@/screens/module/ModuleScreen";

export const RootView = memo(function RootView({ tab }: { tab: Tab }) {
  switch (tab) {
    case "modules":
      return <FeedScreen />;
    case "collections":
      return <CollectionsScreen />;
    case "cabinet":
      return <CabinetScreen />;
  }
});

export const RouteView = memo(function RouteView({ route }: { route: Route }) {
  switch (route.name) {
    case "module":
      return <ModuleScreen id={route.id} card={route.card} tab={route.tab} />;
    case "collection":
      return <CollectionScreen id={route.id} card={route.card} />;
    case "developer":
      return <DeveloperScreen repo={route.repo} />;
    case "bind":
      return <BindScreen />;
  }
});
