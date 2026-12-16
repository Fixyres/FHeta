import { useMe } from "@/lib/queries";
import { Screen } from "@/nav/Screen";
import { useMyBind } from "@/screens/bind/repo";
import { MyCollections } from "@/screens/cabinet/Collections";
import { Dashboard } from "@/screens/cabinet/Dashboard";
import { Profile } from "@/screens/cabinet/Profile";

export function CabinetScreen() {
  const me = useMe();
  const bind = useMyBind();
  const repo = bind.data ? (bind.data.binding?.repo ?? null) : me.data?.repo;
  const collections = <MyCollections />;
  return (
    <Screen>
      <Profile repo={repo} bind={bind.data} />
      {repo ? <Dashboard repo={repo} collections={collections} /> : <div className="mt-6">{collections}</div>}
    </Screen>
  );
}
