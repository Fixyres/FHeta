import { lazy, memo, Suspense } from "react";
import type { Route, Tab } from "@/nav/routes";
import { Screen } from "@/nav/Screen";
import { BindScreen } from "@/screens/bind/BindScreen";
import { CabinetScreen } from "@/screens/cabinet/CabinetScreen";
import { CollectionScreen } from "@/screens/collection/CollectionScreen";
import { DeveloperScreen } from "@/screens/developer/DeveloperScreen";
import { FeedScreen } from "@/screens/feed/FeedScreen";
import { ModuleScreen } from "@/screens/module/ModuleScreen";

const AdminScreen = lazy(() => import("@/screens/admin/AdminScreen").then((found) => ({ default: found.AdminScreen })));

const ReviewScreen = lazy(() => import("@/screens/admin/ReviewScreen").then((found) => ({ default: found.ReviewScreen })));

const UserScreen = lazy(() => import("@/screens/admin/UserScreen").then((found) => ({ default: found.UserScreen })));

export const RootView = memo(function RootView({ tab }: { tab: Tab }) {
  switch (tab) {
    case "modules":
      return <FeedScreen />;
    case "cabinet":
      return <CabinetScreen />;
    case "admin":
      return (
        <Suspense fallback={<Screen />}>
          <AdminScreen />
        </Suspense>
      );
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
    case "person":
      return <DeveloperScreen person={route.key} />;
    case "bind":
      return <BindScreen />;
    case "review":
      return (
        <Suspense fallback={<Screen />}>
          <ReviewScreen id={route.id} />
        </Suspense>
      );
    case "adminUser":
      return (
        <Suspense fallback={<Screen />}>
          <UserScreen id={route.id} />
        </Suspense>
      );
  }
});
