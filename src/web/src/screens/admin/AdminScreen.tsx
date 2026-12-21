import { ClipboardCheck, FolderGit2, Link2, ScrollText, Users as UsersIcon } from "lucide-react";
import { startTransition, useCallback, useState } from "react";
import { useI18n } from "@/i18n";
import { useMe } from "@/lib/queries";
import type { AdminPane } from "@/nav/routes";
import { Screen } from "@/nav/Screen";
import { startPane } from "@/nav/start";
import { Binds } from "@/screens/admin/Binds";
import { Log } from "@/screens/admin/Log";
import { Overview } from "@/screens/admin/Overview";
import { Repos } from "@/screens/admin/Repos";
import { Reviews } from "@/screens/admin/Reviews";
import { Users } from "@/screens/admin/Users";
import { Panes } from "@/ui/Panes";
import { Pending } from "@/ui/Pending";
import { Segmented } from "@/ui/Segmented";

export function AdminScreen() {
  const { s } = useI18n();
  const allowed = useMe((me) => me.admin).data;
  const [pane, setPane] = useState<AdminPane>(startPane);
  const [view, setView] = useState({ pane, previous: pane });
  const open = useCallback((next: AdminPane) => {
    setPane(next);
    startTransition(() => setView((current) => current.pane === next ? current : { pane: next, previous: current.pane }));
  }, []);

  const [jump, setJump] = useState<{ id?: number; decided: boolean } | null>(null);
  const openBind = useCallback((id: number | undefined, decided: boolean) => {
    setJump({ id, decided });
    open("binds");
  }, [open]);

  if (!allowed) return <Screen>{allowed === undefined && <Pending />}</Screen>;

  const options = [
    { value: "reviews" as const, label: s.admin.reviews, icon: ClipboardCheck },
    { value: "binds" as const, label: s.admin.binds, icon: Link2 },
    { value: "users" as const, label: s.admin.users, icon: UsersIcon },
    { value: "repos" as const, label: s.admin.repos, icon: FolderGit2 },
    { value: "log" as const, label: s.admin.log, icon: ScrollText },
  ];
  const order = options.map((option) => option.value);
  const content = {
    reviews: <Reviews active={view.pane === "reviews"} />,
    binds: <Binds active={view.pane === "binds"} jump={jump} />,
    users: <Users active={view.pane === "users"} />,
    repos: <Repos active={view.pane === "repos"} />,
    log: <Log active={view.pane === "log"} onBind={openBind} />,
  };

  return (
    <Screen>
      <Overview onPane={open} />
      <Segmented block className="mt-6" value={pane} options={options} onChange={open} />
      <Panes order={order} view={{ ...view, visited: order }} content={content} className="mt-4" />
    </Screen>
  );
}
