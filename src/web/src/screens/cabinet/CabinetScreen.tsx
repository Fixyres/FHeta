import { useState } from "react";
import { useMe } from "@/lib/queries";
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
  const [selection, select] = useState<string | null>(null);
  const team = bind.data?.team ?? [];
  const shared = team.filter((m) => !m.owned);
  const current = selection && (repo === selection || shared.some((m) => m.repo === selection)) ? selection : repo ?? shared[0]?.repo;
  const collections = <MyCollections />;
  return (
    <Screen>
      <Profile repo={repo} bind={bind.data} viewingShared={current !== repo} />
      {team.length > 0 && <RepoTeam repo={repo} team={team} current={current} select={select} />}
      {current ? <Dashboard key={current} repo={current} collections={collections} /> : <div className="mt-6">{collections}</div>}
    </Screen>
  );
}
