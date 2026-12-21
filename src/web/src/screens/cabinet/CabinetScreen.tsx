import { useState } from "react";
import { useMe } from "@/lib/queries";
import { Panes } from "@/ui/Panes";
import { Screen } from "@/nav/Screen";
import { useMyBind } from "@/screens/bind/repo";
import { MyCollections } from "@/screens/cabinet/Collections";
import { Dashboard } from "@/screens/cabinet/Dashboard";
import { Profile } from "@/screens/cabinet/Profile";
import { RepoTeam } from "@/screens/cabinet/RepoTeam";

export function CabinetScreen() {
  const me = useMe();
  const bind = useMyBind();
  const repo = bind.data ? (bind.data.binding?.repo ?? null) : me.data?.repo;
  const [view, setView] = useState<{ pane: string; previous: string } | null>(null);
  const team = bind.data?.team ?? [];
  const order = [...(repo ? [repo] : []), ...team.filter((m) => !m.owned).map((m) => m.repo)];
  const current = view && order.includes(view.pane) ? view.pane : order[0];
  const select = (pane: string) => setView({ pane, previous: current ?? pane });
  const collections = <MyCollections />;
  return (
    <Screen>
      <Profile repo={repo} bind={bind.data} viewingShared={current !== repo} />
      {team.length > 0 && <RepoTeam repo={repo} team={team} current={current} select={select} />}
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
