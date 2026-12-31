import { queryOptions, useQuery, useQueryClient } from "@tanstack/react-query";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ChevronRight, Copy, Download, FileCode, GitCompare, LoaderCircle } from "lucide-react";
import { memo, type ReactNode, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Failure } from "@/blocks/Failure";
import { InstallButton } from "@/blocks/InstallButton";
import { useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { copy } from "@/lib/clipboard";
import { cn } from "@/lib/cn";
import { idle, useSettled } from "@/lib/idle";
import { intent } from "@/lib/intent";
import { duration, easing } from "@/lib/motion";
import { useMe } from "@/lib/queries";
import { haptic, tg } from "@/lib/telegram";
import type { ModuleCard, ModuleDetail } from "@/lib/types";
import type { ModuleTab } from "@/nav/routes";
import { Badge } from "@/ui/Badge";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { Segmented } from "@/ui/Segmented";
import { Sheet } from "@/ui/Sheet";

export const short = (revision: string) => revision.slice(0, 10);

export function plain(html: string) {
  const template = document.createElement("template");
  template.innerHTML = html;
  return template.content.textContent ?? "";
}

export function save(name: string, url: URL) {
  haptic("light");
  url.searchParams.set("download", "true");
  if (url.protocol === "https:" && tg.downloadFile && tg.isVersionAtLeast("8.0")) {
    tg.downloadFile({ url: url.href, file_name: name }, (accepted) => accepted && haptic("success"));
    return;
  }
  if (url.protocol === "https:") {
    tg.openLink(url.href);
    return;
  }
  const link = document.createElement("a");
  link.href = url.href;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
}

export type Line = { kind: "context" | "added" | "removed" | "hunk"; old?: number | null; new?: number | null; html: string };

const tints = {
  context: "",
  added: "[--tint:color-mix(in_srgb,var(--good)_14%,transparent)]",
  removed: "[--tint:color-mix(in_srgb,var(--bad)_14%,transparent)]",
};

const marks = { context: "", added: "+", removed: "-" };

type TableData = { columns: 1; lines: string[] } | { columns: 2; lines: Line[] };
const chunk = 48;
const gutter = "shrink-0 text-right text-fg-3 tabular-nums select-none";

const Rows = memo(function Rows({ lines, columns, width, offset }: TableData & { width: string; offset: number }) {
  if (columns === 1) {
    const part = lines.slice(offset, offset + chunk);
    return (
      <div className="flex font-mono text-footnote leading-5 whitespace-pre">
        <div style={{ width }} className={cn(gutter, "px-3")}>
          {part.map((_, index) => offset + index + 1).join("\n")}
        </div>
        <div className="flex-1 pr-4 text-fg" dangerouslySetInnerHTML={{ __html: part.map((html) => html || " ").join("\n") }} />
      </div>
    );
  }

  const part = lines.slice(offset, offset + chunk);
  return (
    <div className="flex font-mono text-footnote leading-5">
      <div style={{ width }} className={cn(gutter, "whitespace-nowrap")}>
        {part.map((line, index) =>
          line.kind === "hunk" ? (
            <div key={index} className="h-7 bg-surface-2 px-3 py-1 text-left whitespace-pre">
              {line.html}
            </div>
          ) : (
            <div key={index} className={cn(tints[line.kind], "h-5 bg-(--tint) px-3")}>
              {[line.old, line.new].map((number, column) => (
                <span key={column} className={cn("inline-block min-w-[3ch]", column > 0 && "ml-2")}>
                  {number ?? ""}
                </span>
              ))}
            </div>
          ),
        )}
      </div>
      <div className="flex-1 text-fg">
        {part.map((line, index) =>
          line.kind === "hunk" ? (
            <div key={index} aria-hidden className="h-7 bg-surface-2 py-1 pr-3 whitespace-pre text-transparent select-none">
              {line.html}
            </div>
          ) : (
            <div key={index} className={cn(tints[line.kind], "h-5 bg-(--tint) pr-4 whitespace-pre")}>
              <span className={cn("inline-block w-4 select-none", line.kind === "added" ? "text-good" : "text-bad")}>{marks[line.kind]}</span>
              <span dangerouslySetInnerHTML={{ __html: line.html || " " }} />
            </div>
          ),
        )}
      </div>
    </div>
  );
});

export function Table(data: TableData) {
  const { lines, columns } = data;
  const table = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const [scrollMargin, setScrollMargin] = useState(0);
  const settled = useSettled(800, true);
  const width = useMemo(() => {
    const digits = String(columns === 1 ? lines.length : lines.reduce((top, line) => Math.max(top, line.old ?? 0, line.new ?? 0), 0)).length;
    return `calc(${Math.max(digits, 3) * columns}ch + ${columns === 2 ? "0.5rem + " : ""}1.5rem)`;
  }, [lines, columns]);

  const rows = useVirtualizer({
    count: Math.ceil(lines.length / chunk),
    getScrollElement: () => table.current?.parentElement ?? null,
    initialRect: { width: window.innerWidth, height: window.innerHeight },
    scrollMargin,
    overscan: settled ? 1 : 0,
    estimateSize: (index) => {
      const start = index * chunk;
      const end = Math.min(start + chunk, lines.length);
      let height = (end - start) * 20;
      if (columns === 2) {
        for (let i = start; i < end; i++) if (lines[i]!.kind === "hunk") height += 8;
      }
      return height;
    },
  });
  const visible = rows.getVirtualItems();

  useLayoutEffect(() => {
    const frame = table.current;
    const body = content.current;
    if (!frame || !body) return;
    setScrollMargin(frame.offsetTop);
    const observer = new ResizeObserver(([entry]) => {
      if (!entry) return;
      const width = entry.contentRect.width;
      if (width > frame.clientWidth) body.style.minWidth = `max(100%, ${width}px)`;
    });
    observer.observe(body);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={table} className="relative rounded-lg [overflow-anchor:none] after:pointer-events-none after:absolute after:inset-0 after:z-20 after:rounded-[inherit] after:shadow-[inset_0_1px_0_var(--shine),inset_0_0_0_1px_var(--hair)] after:content-['']">
      <div className="code selectable no-scrollbar overflow-x-auto overscroll-x-contain rounded-lg bg-surface [font-feature-settings:normal] [text-rendering:optimizeSpeed]">
        <div ref={content} className="w-max min-w-full" style={{ height: rows.getTotalSize(), paddingTop: (visible[0]?.start ?? scrollMargin) - scrollMargin }}>
          {visible.map(({ index }) => (
            <Rows key={index} {...data} offset={index * chunk} width={width} />
          ))}
        </div>
      </div>
    </div>
  );
}

export function Meta({ left, right, children }: { left: string; right?: string; children?: ReactNode }) {
  return (
    <div className="mb-2 flex items-center gap-3 text-meta text-fg-3">
      <span className="min-w-0 flex-1 truncate font-mono tabular-nums">{left}</span>
      {right && <span className="shrink-0 tabular-nums">{right}</span>}
      {children && <div className="-my-1.5 -mr-2 flex shrink-0">{children}</div>}
    </div>
  );
}

const revisionsOptions = (id: string) => queryOptions({ queryKey: ["revisions", id], queryFn: () => api.revisions(id) });

const sourceOptions = (id: string, revision?: string) =>
  queryOptions({
    queryKey: ["source", id, revision ?? null],
    queryFn: () => api.source(id, revision),
    staleTime: revision ? 10 * 60_000 : 0,
  });

type File = Pick<ModuleCard, "id" | "name" | "platform" | "install_url"> & Partial<Pick<ModuleDetail, "path">>;

const Source = memo(function Source({ module, revision: wanted }: { module: File; revision?: string }) {
  const { s, ago } = useI18n();
  const source = useQuery(sourceOptions(module.id, wanted));
  if (source.isPending) return <Pending />;
  if (source.isError) return <Failure error={source.error} onRetry={() => source.refetch()} />;
  const { revision, lines } = source.data;
  const name = module.path?.split("/").pop() || `${module.name}.${module.platform === "hotaru" ? "hmod" : module.platform === "ethene" ? "atx" : "py"}`;
  const text = () => `${plain(lines.join("\n"))}\n`;
  const download = () => {
    const url = new URL(module.install_url, location.href);
    url.searchParams.set("revision", revision);
    save(name, url);
  };
  return (
    <>
      <Meta left={short(revision)} right={ago(source.data.created_at)}>
        <Button variant="ghost" size="sm" icon={Copy} aria-label={s.module.copyCode} onClick={() => void copy(text()).then(() => haptic("success"))} />
        <Button variant="ghost" size="sm" icon={Download} aria-label={s.module.download} onClick={download} />
      </Meta>
      <Table key={revision} lines={lines} columns={1} />
    </>
  );
});

const diffOptions = (id: string, revision?: string) =>
  queryOptions({
    queryKey: ["diff", id, revision ?? null],
    queryFn: async () => {
      const found = await api.diff(id, revision ? { to_revision: revision } : {});
      return { ...found, lines: found.hunks.flatMap((hunk): Line[] => [{ kind: "hunk", html: hunk.header }, ...hunk.lines]) };
    },
    staleTime: 0,
    retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status < 500),
  });

const Changes = memo(function Changes({ id, revision }: { id: string; revision?: string }) {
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
    save(`${short(from)}-${short(to)}.diff`, url);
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
      {lines.length ? <Table key={`${from}:${to}`} lines={lines} columns={2} /> : <EmptyState icon={GitCompare} title={s.module.same} className="min-h-48" />}
    </>
  );
});

type Picked = { revision: string; lone: boolean };

type View = "diff" | "code";

function createPane(initial: View) {
  let value = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    set: (next: View) => {
      if (next === value) return;
      value = next;
      for (const listener of listeners) listener();
    },
    subscribe: (listener: () => void) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}

type PaneStore = ReturnType<typeof createPane>;

const usePane = (store: PaneStore) => useSyncExternalStore(store.subscribe, store.get);

function PaneTabs({ store }: { store: PaneStore }) {
  const { s } = useI18n();
  const pane = usePane(store);
  const options = useMemo(
    () => [
      { value: "diff" as const, label: s.module.diff },
      { value: "code" as const, label: s.module.code },
    ],
    [s],
  );
  return <Segmented block value={pane} options={options} onChange={store.set} />;
}

function RevisionPane({ store, view, always, offset, children }: { store: PaneStore; view: View; always?: boolean; offset: number; children: ReactNode }) {
  const active = usePane(store) === view || Boolean(always);
  return (
    <div
      aria-hidden={!active}
      data-veil
      style={{
        transform: active ? "translate3d(0, 0, 0)" : `translate3d(${offset}px, 0, 0)`,
        opacity: active ? 1 : 0,
        clipPath: active ? "inset(0 0 0 0)" : "inset(0 0 100% 0)",
        transitionProperty: "opacity, transform, clip-path",
        transitionDuration: `${duration.slow}s, ${duration.slow}s, 0s`,
        transitionDelay: active ? "0s" : `0s, 0s, ${duration.slow}s`,
        transitionTimingFunction: easing,
      }}
      className="absolute inset-0 will-change-[transform,opacity]"
    >
      <div className="no-scrollbar h-full overflow-y-auto overscroll-contain px-4 pb-4">{children}</div>
    </div>
  );
}

export const History = memo(function History({ module, active, visible, deep }: { module: ModuleCard; active: boolean; visible: boolean; deep?: ModuleTab }) {
  const { s, ago } = useI18n();
  const id = module.id;
  const client = useQueryClient();
  const settled = useSettled(800, true);
  const revisions = useQuery({ ...revisionsOptions(id), subscribed: active || visible || settled });
  const mine = useMe((me) => me.revisions[id]).data;
  const [picked, setPicked] = useState<Picked | null>(deep === "diff" || deep === "code" ? { revision: "", lone: false } : null);
  const [shown, setShown] = useState<Picked>(picked ?? { revision: "", lone: false });
  const [pane] = useState(() => createPane(deep === "code" ? "code" : "diff"));
  const [loading, setLoading] = useState<string | null>(null);
  const opening = useRef(0);
  const list = revisions.data;

  const warm = useCallback(
    (revision: string, lone: boolean) =>
      Promise.all([client.ensureQueryData(sourceOptions(id, revision || undefined)), lone ? null : client.ensureQueryData(diffOptions(id, revision || undefined))]).catch(
        () => null,
      ),
    [client, id],
  );

  useEffect(() => {
    if (!list?.length || !visible) return;
    const skip = deep === "diff" || deep === "code" ? 1 : 0;
    return idle(() => list.slice(skip, 2).forEach((item) => void warm(item.revision, !item.has_diff)), 600);
  }, [list, visible, warm, deep]);

  const show = (next: Picked) => {
    setShown(next);
    pane.set(next.lone ? "code" : "diff");
    setPicked(next);
  };

  const choose = async (revision: string, lone: boolean) => {
    const ticket = ++opening.current;
    const ready = client.getQueryState(sourceOptions(id, revision).queryKey)?.status === "success" && (lone || client.getQueryState(diffOptions(id, revision).queryKey)?.status === "success");
    if (!ready) {
      setLoading(revision);
      await Promise.race([warm(revision, lone), new Promise((resolve) => setTimeout(resolve, 1500))]);
      if (ticket !== opening.current) return;
      setLoading(null);
    }
    show({ revision, lone });
  };

  const latest = "revision" in module ? (module as ModuleDetail).revision : undefined;
  const install = shown.revision || latest;

  return (
    <>
      {revisions.isPending ? (
        <Pending />
      ) : revisions.isError ? (
        <Failure error={revisions.error} onRetry={() => revisions.refetch()} />
      ) : (
        <div className="grid grid-cols-1 gap-2">
          {revisions.data.map((item, index) => {
            const lone = !item.has_diff;
            return (
              <Pressable
                key={item.revision}
                {...intent(() => void warm(item.revision, lone), 60)}
                onClick={() => void choose(item.revision, lone)}
                className="flex min-h-12 w-full items-center gap-3 rounded-md bg-surface px-3 text-left surface-ring"
              >
                <span className="min-w-0 flex-1 truncate font-mono text-meta tabular-nums">{short(item.revision)}</span>
                {item.revision === mine && <Badge>{s.module.yours}</Badge>}
                {index === 0 && <Badge>{s.module.current}</Badge>}
                <span className="shrink-0 text-meta text-fg-3 tabular-nums">{ago(item.created_at)}</span>
                {loading === item.revision ? (
                  <LoaderCircle size={16} strokeWidth={2} aria-hidden className="-mr-1 shrink-0 animate-spin text-fg-3" />
                ) : (
                  <ChevronRight size={16} strokeWidth={1.75} aria-hidden className="-mr-1 shrink-0 text-fg-3" />
                )}
              </Pressable>
            );
          })}
        </div>
      )}
      <Sheet
        tall
        heavy
        open={picked !== null}
        onClose={() => setPicked(null)}
        head={!shown.lone && <PaneTabs store={pane} />}
        footer={install && <InstallButton target={{ module_id: id, revision: install }} modules={[id]} label={s.module.pick} done={s.module.picked} />}
      >
        <div key={`${shown.revision}:${shown.lone}`} className="relative min-h-0 flex-1 overflow-clip">
          {!shown.lone && (
            <RevisionPane store={pane} view="diff" offset={-24}>
              <Changes id={id} revision={shown.revision || undefined} />
            </RevisionPane>
          )}
          <RevisionPane store={pane} view="code" always={shown.lone} offset={24}>
            <Source module={module} revision={shown.revision || undefined} />
          </RevisionPane>
        </div>
      </Sheet>
    </>
  );
});
