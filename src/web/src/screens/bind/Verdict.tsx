import { DecisionNote } from "@/blocks/DecisionNote";
import { useI18n } from "@/i18n";
import type { BindRequest } from "@/lib/types";
import { Moderator } from "@/screens/admin/Tally";

export function Verdict({ request, leave }: { request: BindRequest; leave?: () => void }) {
  const { s } = useI18n();
  const good = request.status === "approved";
  const reason = request.reason ?? null;
  if (request.judge) {
    return <Moderator admin={request.judge} verdict={good ? "accept" : "reject"} label={good ? s.bind.approvedBy : undefined} reason={reason} at={request.decided_at} before={leave} />;
  }
  return reason ? <DecisionNote accepted={good} text={reason} /> : null;
}
