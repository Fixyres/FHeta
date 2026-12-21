import { Failure } from "@/blocks/Failure";
import { Screen } from "@/nav/Screen";
import { useChange } from "@/screens/bind/change";
import { useMyBind } from "@/screens/bind/repo";

export function BindScreen() {
  const bind = useMyBind();
  const { title, lead, body } = useChange(bind.data);
  return (
    <Screen>
      {bind.isError && !bind.data ? (
        <Failure fill error={bind.error} onRetry={() => bind.refetch()} />
      ) : (
        <div className="mx-auto w-full max-w-96 pt-6">
          <h1 className="text-center text-title font-semibold tracking-tight text-balance">{title}</h1>
          {lead && <p className="mt-2 text-center text-subhead text-fg-2 text-balance">{lead}</p>}
          <div className="mt-6">{body}</div>
        </div>
      )}
    </Screen>
  );
}
