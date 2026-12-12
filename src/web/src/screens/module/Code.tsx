import { queryOptions, useQuery } from "@tanstack/react-query";
import { ChevronRight, Copy, Download, FileCode, GitCompare } from "lucide-react";
import { memo, type ReactNode, useEffect, useMemo, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { InstallButton } from "@/blocks/InstallButton";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { copy } from "@/lib/clipboard";
import { cn } from "@/lib/cn";
import { idle } from "@/lib/idle";
import { useMe } from "@/lib/queries";
import { haptic, tg } from "@/lib/telegram";
import type { ModuleDetail } from "@/lib/types";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";

const short = (revision: string) => revision.slice(0, 10);

type Line = { kind: "context" | "added" | "removed" | "hunk"; old?: number | null; new?: number | null; html: string };

const tints = {
  context: "",
  added: "[--tint:color-mix(in_srgb,var(--good)_14%,transparent)]",
  removed: "[--tint:color-mix(in_srgb,var(--bad)_14%,transparent)]",
};

const marks = { context: "", added: "+", removed: "-" };

const Rows = memo(function Rows({ lines, columns, width }: { lines: Line[]; columns: 1 | 2; width: string }) {
  return (
    <table className="w-full border-collapse font-mono text-footnote leading-5">
      <tbody>
        {lines.map((line, index) =>
          line.kind === "hunk" ? (
            <tr key={index}>
              <td colSpan={2} className="bg-surface-2 px-3 py-1 whitespace-pre text-fg-3">
                {line.html}
              </td>
            </tr>
          ) : (
            <tr key={index} className={cn(tints[line.kind], "bg-(--tint)")}>
              <td
                style={{ width }}
                className="sticky left-0 px-3 text-right align-top whitespace-nowrap text-fg-3 tabular-nums select-none [background:linear-gradient(var(--tint,transparent),var(--tint,transparent)),linear-gradient(var(--surface),var(--surface)),var(--bg)]"
              >
                {(columns === 1 ? [line.new] : [line.old, line.new]).map((number, column) => (
                  <span key={column} className={cn("inline-block min-w-[3ch]", column > 0 && "ml-2")}>
                    {number ?? ""}
                  </span>
                ))}
              </td>
              <td className="pr-4 align-top whitespace-pre text-fg">
                {columns === 2 && <span className={cn("inline-block w-4 select-none", line.kind === "added" ? "text-good" : "text-bad")}>{marks[line.kind]}</span>}
                <span dangerouslySetInnerHTML={{ __html: line.html || " " }} />
              </td>
            </tr>
          ),
        )}
      </tbody>
    </table>
  );
});

function Table({ lines, columns }: { lines: Line[]; columns: 1 | 2 }) {
  const [shown, setShown] = useState(2);
  const parts = useMemo(() => Array.from({ length: Math.ceil(lines.length / 120) }, (_, index) => lines.slice(index * 120, (index + 1) * 120)), [lines]);
  const width = useMemo(() => {
    const digits = String(lines.reduce((top, line) => Math.max(top, line.old ?? 0, line.new ?? 0), 0)).length;
    return `calc(${Math.max(digits, 3) * columns}ch + ${columns === 2 ? "0.5rem + " : ""}1.5rem)`;
  }, [lines, columns]);

  useEffect(() => (shown < parts.length ? idle(() => setShown((value) => value + 3), 120) : undefined), [shown, parts.length]);

  return (
    <div className="relative rounded-lg after:pointer-events-none after:absolute after:inset-0 after:rounded-[inherit] after:shadow-[inset_0_1px_0_var(--shine),inset_0_0_0_1px_var(--hair)] after:content-['']">
      <div className="code selectable no-scrollbar overflow-x-auto overscroll-x-contain rounded-lg bg-surface">
        <div className="w-max min-w-full">
          {parts.slice(0, shown).map((part, index) => (
            <div key={index} className="[content-visibility:auto]" style={{ containIntrinsicBlockSize: `auto ${part.length * 20}px` }}>
              <Rows lines={part} columns={columns} width={width} />
            </div>
          ))}
          {shown < parts.length && <div style={{ height: (lines.length - shown * 120) * 20 }} />}
        </div>
      </div>
    </div>
  );
}

function Meta({ left, right, children }: { left: string; right?: string; children?: ReactNode }) {
  return (
    <div className="mb-2 flex items-center gap-3 text-meta text-fg-3">
      <span className="min-w-0 flex-1 truncate font-mono tabular-nums">{left}</span>
      {right && <span className="shrink-0 tabular-nums">{right}</span>}
      {children && <div className="-my-1.5 -mr-2 flex shrink-0">{children}</div>}
    </div>
  );
}

export const sourceOptions = (id: string) =>
  queryOptions({
    queryKey: ["source", id],
    queryFn: async () => {
      const found = await api.source(id);
      return { ...found, numbered: found.lines.map((html, index): Line => ({ kind: "context", new: index + 1, html })) };
    },
    staleTime: 10 * 60_000,
  });

type File = Pick<ModuleDetail, "id" | "name" | "install_url"> & Partial<Pick<ModuleDetail, "path">>;

export function Source({ module }: { module: File }) {
  const { s, ago } = useI18n();
  const source = useQuery(sourceOptions(module.id));
  if (source.isPending) return <Pending />;
  if (source.isError) return <Failure error={source.error} onRetry={() => source.refetch()} />;
  const { revision, lines } = source.data;
  const name = module.path?.split("/").pop() || `${module.name}.py`;
  const text = () => {
    const template = document.createElement("template");
    template.innerHTML = lines.join("\n");
    return `${template.content.textContent ?? ""}\n`;
  };
  const download = () => {
    haptic("light");
    const url = new URL(module.install_url, location.href);
    url.searchParams.set("revision", revision);
    url.searchParams.set("download", "true");
    if (url.protocol === "https:" && tg.downloadFile && tg.isVersionAtLeast("8.0")) {
      tg.downloadFile({ url: url.href, file_name: name }, (accepted) => accepted && haptic("success"));
      return;
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text()], { type: "text/x-python" }));
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  return (
    <>
      <Meta left={short(revision)} right={ago(source.data.created_at)}>
        <Button variant="ghost" size="sm" icon={Copy} aria-label={s.module.copyCode} onClick={() => void copy(text()).then(() => haptic("success"))} />
        <Button variant="ghost" size="sm" icon={Download} aria-label={s.module.download} onClick={download} />
      </Meta>
      <Table lines={source.data.numbered} columns={1} />
    </>
  );
}

export function Changes({ id, revision }: { id: string; revision?: string }) {
  const { s } = useI18n();
  const diff = useQuery({
    queryKey: ["diff", id, revision ?? null],
    queryFn: async () => {
      const found = await api.diff(id, revision ? { to_revision: revision } : {});
      return { ...found, lines: found.hunks.flatMap((hunk): Line[] => [{ kind: "hunk", html: hunk.header }, ...hunk.lines]) };
    },
    staleTime: 10 * 60_000,
    retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status < 500),
  });
  if (diff.isPending) return <Pending />;
  if (diff.isError) {
    if (diff.error instanceof ApiError && diff.error.status === 404) return <EmptyState icon={FileCode} title={s.module.firstVersion} className="min-h-48" />;
    return <Failure error={diff.error} onRetry={() => diff.refetch()} />;
  }
  const lines = diff.data.lines;
  return (
    <>
      {revision && (
        <div className="mb-3">
          <InstallButton target={{ module_id: id, revision }} modules={[id]} label={s.module.pick} done={s.module.picked} />
        </div>
      )}
      <Meta left={`${short(diff.data.from_revision)} → ${short(diff.data.to_revision)}`} />
      {lines.length ? <Table lines={lines} columns={2} /> : <EmptyState icon={GitCompare} title={s.module.same} className="min-h-48" />}
    </>
  );
}

export function History({ id, onPick }: { id: string; onPick: (revision: string) => void }) {
  const { s, ago } = useI18n();
  const revisions = useQuery({ queryKey: ["revisions", id], queryFn: () => api.revisions(id) });
  const mine = useMe().data?.revisions[id];
  if (revisions.isPending) return <Pending />;
  if (revisions.isError) return <Failure error={revisions.error} onRetry={() => revisions.refetch()} />;
  return (
    <div className="grid grid-cols-1 gap-2">
      {revisions.data.map((item, index) => (
        <Pressable
          key={item.revision}
          onClick={() => onPick(item.revision)}
          className="flex min-h-12 w-full items-center gap-3 rounded-md bg-surface px-3 text-left surface-ring"
        >
          <span className="min-w-0 flex-1 truncate font-mono text-meta tabular-nums">{short(item.revision)}</span>
          {item.revision === mine && <Badge>{s.module.yours}</Badge>}
          {index === 0 && <Badge>{s.module.current}</Badge>}
          <span className="shrink-0 text-meta text-fg-3 tabular-nums">{ago(item.created_at)}</span>
          <ChevronRight size={16} strokeWidth={2} aria-hidden className="-mr-1 shrink-0 text-fg-3" />
        </Pressable>
      ))}
    </div>
  );
}
