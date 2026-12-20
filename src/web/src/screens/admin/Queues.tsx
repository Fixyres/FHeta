import { type ComponentType, useState } from "react";
import { useI18n } from "@/i18n";
import { Panes } from "@/ui/Panes";
import { Segmented } from "@/ui/Segmented";

type State = "pending" | "decided";
export type QueueProps = { state: State; active: boolean };

export function Queues({ active, list: List }: { active: boolean; list: ComponentType<QueueProps> }) {
  const order: State[] = ["pending", "decided"];
  const { s } = useI18n();
  const [view, setView] = useState<{ pane: State; previous: State }>({ pane: "pending", previous: "pending" });
  return (
    <>
      <Segmented
        block
        value={view.pane}
        onChange={(pane) => setView((old) => ({ pane, previous: old.pane }))}
        options={order.map((value) => ({ value, label: s.admin[value] }))}
      />
      <Panes
        animateResize
        className="mt-3"
        order={order}
        view={{ ...view, visited: order }}
        content={{
          pending: <List state="pending" active={active && view.pane === "pending"} />,
          decided: <List state="decided" active={active && view.pane === "decided"} />,
        }}
      />
    </>
  );
}
