import { useQueryClient } from "@tanstack/react-query";
import { Check, CircleAlert, Download, LoaderCircle, type LucideIcon, RefreshCw, Trash2 } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { ConnectSheet } from "@/blocks/ConnectSheet";
import { i18n, useI18n } from "@/i18n";
import { ApiError, api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import { exclusive, platformNames } from "@/lib/platforms";
import { useMe } from "@/lib/queries";
import { haptic } from "@/lib/telegram";
import type { InstallStatus, Me, Platform } from "@/lib/types";
import { Button } from "@/ui/Button";

type Target = { module_id: string; revision?: string } | { collection_id: string };

type Phase = "idle" | "update" | "installing" | "installed" | "failed" | "remove" | "removing" | "removed" | "blocked";

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function watch(id: number, alive: () => boolean, first: boolean, attempts: number): Promise<Pick<InstallStatus, "status" | "detail"> | null> {
  for (let attempt = 0; attempt < attempts && alive(); attempt += 1) {
    if (attempt || first) await pause(attempt < 10 ? 700 : 1500);
    try {
      const row = await api.installStatus(id);
      if (row.status === "installed" || row.status === "removed" || row.status === "failed") return row;
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) return null;
    }
  }
  return { status: "failed", detail: "timeout" };
}

function reason(detail: string | null | undefined, removing = false) {
  const { s } = i18n();
  if (detail === "timeout") return s.module.timeout;
  if (detail === "unsigned") return s.module.unsigned;
  if (removing) return s.module.uninstallFailed;
  if (detail?.startsWith("requirements")) return s.module.needs(detail.split(":")[1]?.trim() ?? "");
  return s.module.failed;
}

const icons: Record<Phase, LucideIcon> = {
  idle: Download,
  update: RefreshCw,
  installing: LoaderCircle,
  installed: Check,
  failed: CircleAlert,
  remove: Trash2,
  removing: LoaderCircle,
  removed: Check,
  blocked: CircleAlert,
};

export function InstallButton({ target, modules, label, done }: { target: Target; modules: string[]; label: string; done: string }) {
  const { s, list } = useI18n();
  const me = useMe();
  const client = useQueryClient();
  const [state, setPhase] = useState<Phase>("idle");
  const removable = "module_id" in target ? target.module_id : null;
  const pinned = "module_id" in target ? target.revision : undefined;
  const synced = modules.length > 0 && modules.every((id) => me.data?.installed.includes(id));
  const outdated = modules.some((id) => me.data?.outdated.includes(id));
  const resting = pinned ? (removable && me.data?.revisions[removable] === pinned ? "remove" : "idle") : outdated ? "update" : removable ? "remove" : "installed";
  const phase = state === "idle" && me.data?.installs === false ? "blocked" : state === "idle" && (synced || pinned) ? resting : state;
  const [problem, setProblem] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [legacy, setLegacy] = useState(false);
  const connect = (old: boolean) => {
    setLegacy(old);
    setConnecting(true);
  };
  const mounted = useRef(true);
  const running = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const alive = () => mounted.current;

  const patience = me.data?.platforms.includes("hotaru") ? 170 : 40;

  const settle = () => setTimeout(() => alive() && setPhase("idle"), 3000);

  const run = async (work: () => Promise<void>) => {
    if (running.current) return;
    running.current = true;
    try {
      await work();
    } finally {
      running.current = false;
    }
  };

  const start = () => {
    if (phase === "idle" || phase === "update") return run(install);
    if (phase === "remove" && removable) return run(() => uninstall(removable));
  };

  const connected = async () => {
    const current = me.data ?? (await me.refetch()).data;
    if (!current) haptic("error");
    else if (!current.connected) connect(false);
    else return true;
    return false;
  };

  const refuse = (error: unknown) => {
    if (!alive()) return;
    setPhase("idle");
    if (error instanceof ApiError && error.status === 409 && error.detail === "fheta module is not connected") {
      client.setQueryData<Me>(["me"], (value) => value && { ...value, connected: false });
      connect(false);
    } else if (error instanceof ApiError && error.status === 409 && error.detail === "fheta is outdated") {
      haptic("warning");
      connect(true);
    } else if (error instanceof ApiError && error.status === 409 && error.detail === "module is not installed") {
      client.setQueryData<Me>(["me"], (value) => value && { ...value, installed: value.installed.filter((id) => !modules.includes(id)) });
    } else if (error instanceof ApiError && error.status === 409 && error.detail === "installs are disabled") {
      haptic("error");
      setPhase("blocked");
      void client.invalidateQueries({ queryKey: ["me"] });
    } else if (error instanceof ApiError && error.status === 409) {
      haptic("error");
      const needed = error.detail?.replace("module needs ", "") as Platform;
      setProblem(
        error.detail === "unsigned"
          ? s.module.unsigned
          : exclusive(needed)
            ? s.module.platformOnly(platformNames[needed])
            : s.module.platformUnfit(list((me.data?.platforms ?? []).map((item) => platformNames[item]))),
      );
      setPhase("failed");
      settle();
    } else haptic("error");
  };

  const install = async () => {
    haptic("light");
    if (!(await connected())) return;
    setPhase("installing");
    try {
      const { ids } = await api.install(target);
      const results = [];
      for (const [index, id] of ids.entries()) results.push(await watch(id, alive, index === 0, patience));
      if (!alive()) return;
      const bad = results.find((row) => !row || row.status === "failed");
      if (bad !== undefined || !ids.length) {
        haptic("error");
        setProblem(reason(bad?.detail));
        setPhase("failed");
        settle();
      } else {
        haptic("success");
        setPhase("installed");
        client.setQueryData<Me>(
          ["me"],
          (value) =>
            value && {
              ...value,
              installed: [...new Set([...value.installed, ...modules])],
              outdated: value.outdated.filter((id) => !modules.includes(id)),
              revisions: removable && pinned ? { ...value.revisions, [removable]: pinned } : value.revisions,
            },
        );
        void client.invalidateQueries({ queryKey: ["me"] });
        if (removable) settle();
      }
    } catch (error) {
      refuse(error);
    }
  };

  const uninstall = async (id: string) => {
    if (!(await connected())) return;
    setPhase("removing");
    try {
      const rows = await Promise.all((await api.uninstall(id)).ids.map((item) => watch(item, alive, true, patience)));
      if (!alive()) return;
      const row = rows.find((item) => item?.status !== "removed");
      if (rows.length && !row) {
        haptic("success");
        setPhase("removed");
        client.setQueryData<Me>(
          ["me"],
          (value) =>
            value && {
              ...value,
              installed: value.installed.filter((item) => item !== id),
              outdated: value.outdated.filter((item) => item !== id),
              revisions: Object.fromEntries(Object.entries(value.revisions).filter(([key]) => key !== id)),
            },
        );
      } else {
        haptic("error");
        setProblem(reason(row?.detail, true));
        setPhase("failed");
      }
      settle();
    } catch (error) {
      refuse(error);
    }
  };

  const text = {
    idle: label,
    update: s.module.update,
    installing: s.module.installing,
    installed: done,
    failed: problem,
    remove: s.module.uninstall,
    removing: s.module.uninstalling,
    removed: s.module.uninstalled,
    blocked: s.module.installsOff,
  }[phase];
  const Icon = icons[phase];
  const busy = phase === "installing" || phase === "removing";

  return (
    <>
      <Button
        variant={
          phase === "installed" || phase === "removed"
            ? "secondary"
            : phase === "remove" || phase === "removing" || (phase === "failed" && synced && !outdated && !pinned)
              ? "danger"
              : "primary"
        }
        block
        aria-busy={busy}
        aria-live="polite"
        onClick={start}
        className={cn("transition-colors duration-200", (phase === "blocked" || phase === "failed") && "h-auto min-h-11 whitespace-normal py-2.5")}
      >
        <span className="grid overflow-hidden">
          <AnimatePresence initial={false}>
            <motion.span
              key={phase}
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.96 }}
              transition={tween(duration.base)}
              className="flex min-w-0 items-center justify-center gap-2 [grid-area:1/1]"
            >
              <Icon size={20} strokeWidth={1.75} aria-hidden className={cn("shrink-0", busy && "animate-spin")} />
              <span className={phase === "blocked" || phase === "failed" ? "whitespace-normal text-left text-subhead leading-snug" : "truncate"}>{text}</span>
            </motion.span>
          </AnimatePresence>
        </span>
      </Button>
      <ConnectSheet open={connecting} legacy={legacy} onClose={() => setConnecting(false)} />
    </>
  );
}
