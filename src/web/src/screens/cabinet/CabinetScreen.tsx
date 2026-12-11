import { useMe } from "@/lib/queries";
import { Screen } from "@/nav/Screen";
import { BindFlow } from "@/screens/bind/BindFlow";
import { useMyBind } from "@/screens/bind/repo";
import { Dashboard } from "@/screens/cabinet/Dashboard";
import { Profile } from "@/screens/cabinet/Profile";

export function CabinetScreen() {
  const me = useMe();
  const bind = useMyBind();
  const repo = bind.data ? (bind.data.binding?.repo ?? null) : me.data?.repo;
  if (repo === null) {
    return (
      <Screen>
        <BindFlow root />
      </Screen>
    );
  }
  return (
    <Screen>
      <Profile repo={repo} bind={bind.data} />
      {repo && <Dashboard repo={repo} />}
    </Screen>
  );
}
