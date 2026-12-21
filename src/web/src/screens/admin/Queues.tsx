import { type ComponentType, useCallback, useState } from "react";
import { useI18n } from "@/i18n";
import { Panes } from "@/ui/Panes";
import { Segmented } from "@/ui/Segmented";

type State = "pending" | "decided";
export type QueueProps = { state: State; active: boolean };

export function useQueue() {
  const [view, setView] = useState<{ pane: State; previous: State }>({ pane: "pending", previous: "pending" });
  const select = useCallback((pane: State) => {
    setView((current) => current.pane === pane ? current : { pane, previous: current.pane });
  }, []);
  return { view, select };
}

type Props = { active: boolean; list: ComponentType<QueueProps> } & ReturnType<typeof useQueue>;

export function Queues({ active, list: List, view, select }: Props) {
  const order: State[] = ["pending", "decided"];
  const { s } = useI18n();
  return (
    <>
      <Segmented
        block
        value={view.pane}
        onChange={select}
        options={order.map((value) => ({ value, label: s.admin[value] }))}
      />
      <Panes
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
