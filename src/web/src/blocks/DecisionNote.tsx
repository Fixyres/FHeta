import { useI18n } from "@/i18n";

export function DecisionNote({ accepted, text }: { accepted: boolean; text: string }) {
  const { s } = useI18n();
  return (
    <div className="mt-2 rounded-md bg-surface-2 px-3 py-2 first:mt-0">
      <p className="text-footnote font-medium text-fg-2">{accepted ? s.admin.note : s.admin.reason}</p>
      <p className="mt-0.5 text-subhead text-fg wrap-anywhere whitespace-pre-wrap">{text}</p>
    </div>
  );
}
