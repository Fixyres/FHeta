import { useState } from "react";
import { useMe } from "@/lib/queries";
import { Panes } from "@/ui/Panes";
import { Screen } from "@/nav/Screen";
import { useMyBind } from "@/screens/bind/repo";
import { Coauthors } from "@/screens/cabinet/Coauthors";
import { MyCollections } from "@/screens/cabinet/Collections";
import { Dashboard } from "@/screens/cabinet/Dashboard";
import { Profile } from "@/screens/cabinet/Profile";

export function CabinetScreen() {
  const me = useMe();
  const bind = useMyBind();
  const repo = bind.data ? (bind.data.binding?.repo ?? null) : me.data?.repo;
  const [view, setView] = useState<{ pane: string; previous: string } | null>(null);
  const team = bind.data?.team ?? [];
  const shared = team.filter((m) => !m.owned);
  const order = [...(repo ? [repo] : []), ...shared.map((m) => m.repo)];
  const current = view && order.includes(view.pane) ? view.pane : order[0];
  const select = (pane: string) => setView({ pane, previous: current ?? pane });
  const collections = <MyCollections />;
  return (
    <Screen>
      <Profile repo={repo} bind={bind.data} shared={shared} current={current} select={select} />
      <Coauthors members={team.filter((m) => m.owned)} shown={current === repo} />
      {current ? (
        <Panes
          order={order}
          view={{ pane: current, previous: view?.previous ?? current, visited: order }}
          content={Object.fromEntries(order.map((name) => [name, <Dashboard repo={name} collections={collections} />]))}
        />
      ) : (
        <div className="mt-6">{collections}</div>
      )}
    </Screen>
  );
}
