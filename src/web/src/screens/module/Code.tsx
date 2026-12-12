import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Copy, Download, FileCode, GitCompare, LoaderCircle } from "lucide-react";
import { memo, type ReactNode, startTransition, useEffect, useMemo, useState } from "react";
import { Failure } from "@/blocks/Failure";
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

function plain(html: string) {
  const template = document.createElement("template");
  template.innerHTML = html;
  return template.content.textContent ?? "";
}

function save(url: URL, name: string, text: () => string, type: string) {
  haptic("light");
  url.searchParams.set("download", "true");
  if (url.protocol === "https:" && tg.downloadFile && tg.isVersionAtLeast("8.0")) {
    tg.downloadFile({ url: url.href, file_name: name }, (accepted) => accepted && haptic("success"));
    return;
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text()], { type }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

type Line = { kind: "context" | "added" | "removed" | "hunk"; old?: number | null; new?: number | null; html: string };

const tints = {
  context: "",
  added: "[--tint:color-mix(in_srgb,var(--good)_14%,transparent)]",
  removed: "[--tint:color-mix(in_srgb,var(--bad)_14%,transparent)]",
};

const marks = { context: "", added: "+", removed: "-" };

const Rows = memo(function Rows({ lines, columns, width }: { lines: Line[]; columns: 1 | 2; width: string }) {
  return (
    <div className="flex font-mono text-footnote leading-5">
      <div
        style={{ width }}
        className="sticky left-0 z-10 shrink-0 text-right whitespace-nowrap text-fg-3 tabular-nums select-none [background:linear-gradient(var(--surface),var(--surface)),var(--bg)]"
      >
        {lines.map((line, index) =>
          line.kind === "hunk" ? (
            <div key={index} className="h-7 bg-surface-2 px-3 py-1 text-left whitespace-pre">
              {line.html}
            </div>
          ) : (
            <div key={index} className={cn(tints[line.kind], "h-5 bg-(--tint) px-3")}>
              {(columns === 1 ? [line.new] : [line.old, line.new]).map((number, column) => (
                <span key={column} className={cn("inline-block min-w-[3ch]", column > 0 && "ml-2")}>
                  {number ?? ""}
                </span>
              ))}
            </div>
          ),
        )}
      </div>
      <div className="flex-1 text-fg">
        {lines.map((line, index) =>
          line.kind === "hunk" ? (
            <div key={index} aria-hidden className="h-7 bg-surface-2 py-1 pr-3 whitespace-pre text-transparent select-none">
              {line.html}
            </div>
          ) : (
            <div key={index} className={cn(tints[line.kind], "h-5 bg-(--tint) pr-4 whitespace-pre")}>
              {columns === 2 && <span className={cn("inline-block w-4 select-none", line.kind === "added" ? "text-good" : "text-bad")}>{marks[line.kind]}</span>}
              <span dangerouslySetInnerHTML={{ __html: line.html || " " }} />
            </div>
          ),
        )}
      </div>
    </div>
  );
});

function Table({ lines, columns }: { lines: Line[]; columns: 1 | 2 }) {
  const [shown, setShown] = useState(2);
  const parts = useMemo(() => Array.from({ length: Math.ceil(lines.length / 120) }, (_, index) => lines.slice(index * 120, (index + 1) * 120)), [lines]);
  const width = useMemo(() => {
    const digits = String(lines.reduce((top, line) => Math.max(top, line.old ?? 0, line.new ?? 0), 0)).length;
    return `calc(${Math.max(digits, 3) * columns}ch + ${columns === 2 ? "0.5rem + " : ""}1.5rem)`;
  }, [lines, columns]);

  useEffect(() => (shown < parts.length ? idle(() => startTransition(() => setShown((value) => value + 1)), 120) : undefined), [shown, parts.length]);

  return (
    <div className="relative rounded-lg after:pointer-events-none after:absolute after:inset-0 after:rounded-[inherit] after:shadow-[inset_0_1px_0_var(--shine),inset_0_0_0_1px_var(--hair)] after:content-['']">
      <div className="code selectable no-scrollbar overflow-x-auto overscroll-x-contain rounded-lg bg-surface [font-feature-settings:normal] [text-rendering:optimizeSpeed]">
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

export const sourceOptions = (id: string, revision?: string) =>
  queryOptions({
    queryKey: ["source", id, revision ?? null],
    queryFn: async () => {
      const found = await api.source(id, revision);
      return { ...found, numbered: found.lines.map((html, index): Line => ({ kind: "context", new: index + 1, html })) };
    },
    staleTime: 10 * 60_000,
  });

type File = Pick<ModuleDetail, "id" | "name" | "install_url"> & Partial<Pick<ModuleDetail, "path">>;

export function Source({ module, revision: wanted }: { module: File; revision?: string }) {
  const { s, ago } = useI18n();
  const source = useQuery(sourceOptions(module.id, wanted));
  if (source.isPending) return <Pending />;
  if (source.isError) return <Failure error={source.error} onRetry={() => source.refetch()} />;
  const { revision, lines } = source.data;
  const name = module.path?.split("/").pop() || `${module.name}.py`;
  const text = () => `${plain(lines.join("\n"))}\n`;
  const download = () => {
    const url = new URL(module.install_url, location.href);
    url.searchParams.set("revision", revision);
    save(url, name, text, "text/x-python");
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

const diffOptions = (id: string, revision?: string) =>
  queryOptions({
    queryKey: ["diff", id, revision ?? null],
    queryFn: async () => {
      const found = await api.diff(id, revision ? { to_revision: revision } : {});
      return { ...found, lines: found.hunks.flatMap((hunk): Line[] => [{ kind: "hunk", html: hunk.header }, ...hunk.lines]) };
    },
    staleTime: 10 * 60_000,
    retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status < 500),
  });

export function Changes({ id, revision }: { id: string; revision?: string }) {
  const { s } = useI18n();
  const diff = useQuery(diffOptions(id, revision));
  if (diff.isPending) return <Pending />;
  if (diff.isError) {
    if (diff.error instanceof ApiError && diff.error.status === 404) return <EmptyState icon={FileCode} title={s.module.firstVersion} className="min-h-48" />;
    return <Failure error={diff.error} onRetry={() => diff.refetch()} />;
  }
  const { lines, from_revision: from, to_revision: to } = diff.data;
  const text = () =>
    `${lines.map((line) => (line.kind === "hunk" ? line.html : `${{ context: " ", added: "+", removed: "-" }[line.kind]}${plain(line.html)}`)).join("\n")}\n`;
  const download = () => {
    const url = new URL(`${import.meta.env.VITE_API_BASE}/modules/${id}/diff/raw`, location.href);
    url.searchParams.set("from_revision", from);
    url.searchParams.set("to_revision", to);
    save(url, `${short(from)}-${short(to)}.diff`, text, "text/x-diff");
  };
  return (
    <>
      <Meta left={`${short(from)} → ${short(to)}`}>
        {lines.length > 0 && (
          <>
            <Button variant="ghost" size="sm" icon={Copy} aria-label={s.module.copyDiff} onClick={() => void copy(text()).then(() => haptic("success"))} />
            <Button variant="ghost" size="sm" icon={Download} aria-label={s.module.download} onClick={download} />
          </>
        )}
      </Meta>
      {lines.length ? <Table lines={lines} columns={2} /> : <EmptyState icon={GitCompare} title={s.module.same} className="min-h-48" />}
    </>
  );
}

export function History({ id, onPick }: { id: string; onPick: (revision: string, first: boolean) => void }) {
  const { s, ago } = useI18n();
  const revisions = useQuery({ queryKey: ["revisions", id], queryFn: () => api.revisions(id) });
  const mine = useMe((me) => me.revisions[id]).data;
  const client = useQueryClient();
  const [loading, setLoading] = useState<string | null>(null);
  const warm = (revision: string, first: boolean) =>
    Promise.all([client.ensureQueryData(sourceOptions(id, revision)), first ? null : client.ensureQueryData(diffOptions(id, revision))]).catch(() => null);
  const top = revisions.data;

  useEffect(() => {
    if (!top) return;
    return idle(() => top.slice(0, 2).forEach((item, index) => void warm(item.revision, index === top.length - 1 && top.length < 50)), 1500);
  }, [top]);

  if (revisions.isPending) return <Pending />;
  if (revisions.isError) return <Failure error={revisions.error} onRetry={() => revisions.refetch()} />;
  return (
    <div className="grid grid-cols-1 gap-2">
      {revisions.data.map((item, index) => (
        <Pressable
          key={item.revision}
          onPointerDown={() => void warm(item.revision, index === revisions.data.length - 1 && revisions.data.length < 50)}
          onClick={async () => {
            if (loading) return;
            const first = index === revisions.data.length - 1 && revisions.data.length < 50;
            setLoading(item.revision);
            await warm(item.revision, first);
            await new Promise((resolve) => requestAnimationFrame(resolve));
            setLoading(null);
            onPick(item.revision, first);
          }}
          className="flex min-h-12 w-full items-center gap-3 rounded-md bg-surface px-3 text-left surface-ring"
        >
          <span className="min-w-0 flex-1 truncate font-mono text-meta tabular-nums">{short(item.revision)}</span>
          {item.revision === mine && <Badge>{s.module.yours}</Badge>}
          {index === 0 && <Badge>{s.module.current}</Badge>}
          <span className="shrink-0 text-meta text-fg-3 tabular-nums">{ago(item.created_at)}</span>
          {loading === item.revision ? (
            <LoaderCircle size={16} strokeWidth={2} aria-hidden className="-mr-1 shrink-0 animate-spin text-fg-3" />
          ) : (
            <ChevronRight size={16} strokeWidth={2} aria-hidden className="-mr-1 shrink-0 text-fg-3" />
          )}
        </Pressable>
      ))}
    </div>
  );
}
