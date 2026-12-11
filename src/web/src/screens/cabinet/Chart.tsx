import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download, Eye, MessageCircle, ThumbsDown, ThumbsUp } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { type PointerEvent, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { duration, spring, tween } from "@/lib/motion";
import { haptic } from "@/lib/telegram";
import type { Metric, Period, Stats } from "@/lib/types";
import { useReveal } from "@/ui/Reveal";
import { Segmented } from "@/ui/Segmented";

type Row = Stats["current"][number];

export function Chart({ repo }: { repo: string }) {
  const { s, num, lang } = useI18n();
  const first = useReveal("cabinet-chart");
  const knob = useId();
  const [days, setDays] = useState<Period>("30");
  const [metric, setMetric] = useState<Metric>("installs");
  const [active, setActive] = useState<number | null>(null);
  const [size, setSize] = useState({ width: 1, height: 1 });
  const area = useRef<HTMLDivElement>(null);
  const timer = useRef(0);
  const stats = useQuery({ queryKey: ["stats", repo, days], queryFn: () => api.stats(days), placeholderData: keepPreviousData });
  const failed = !stats.data && stats.isError;

  useEffect(() => () => window.clearTimeout(timer.current), []);
  useLayoutEffect(() => {
    const node = area.current;
    if (!node) return;
    const measure = () => setSize({ width: Math.max(1, node.clientWidth), height: Math.max(1, node.clientHeight) });
    const observer = new ResizeObserver(measure);
    observer.observe(node);
    measure();
    return () => observer.disconnect();
  }, [failed]);

  if (failed) return <Failure error={stats.error} onRetry={() => stats.refetch()} />;

  const metrics = [
    { key: "installs", label: s.cabinet.installs, icon: Download },
    { key: "views", label: s.cabinet.views, icon: Eye },
    { key: "likes", label: s.cabinet.likes, icon: ThumbsUp },
    { key: "dislikes", label: s.cabinet.dislikes, icon: ThumbsDown },
    { key: "comments", label: s.cabinet.comments, icon: MessageCircle },
  ] as const;
  const data = stats.data;
  const unit = data?.unit ?? "day";
  const current = data?.current ?? [];
  const previous = data?.previous ?? [];
  const count = current.length;
  const sum = (rows: Row[], key: Metric) => rows.reduce((total, row) => total + row[key], 0);
  const half = Math.max(1, ...current.map((row) => row[metric]), ...previous.map((row) => row[metric])) / 2;
  const magnitude = 10 ** Math.floor(Math.log10(half));
  const nice = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].map((factor) => factor * magnitude).find((value) => value >= half && Number.isInteger(value));
  const top = 2 * (nice ?? Math.ceil(half));
  const compact = new Intl.NumberFormat(lang, { notation: "compact" });
  const percent = new Intl.NumberFormat(lang, { style: "percent", maximumFractionDigits: 0, signDisplay: "exceptZero" });
  const parse = (day: string) => new Date(`${day}T00:00:00`);
  const label = (day: string, short?: boolean) => {
    const start = parse(day);
    if (unit === "month") return start.toLocaleDateString(lang, { month: short ? "short" : "long", year: "numeric" });
    if (unit === "day" || short) return start.toLocaleDateString(lang, { day: "numeric", month: "short" });
    const end = new Date(start);
    end.setDate(end.getDate() + 6);
    return new Intl.DateTimeFormat(lang, { day: "numeric", month: "short" }).formatRange(start, Math.min(end.getTime(), Date.now()));
  };

  const shown = active === null ? null : current[active];
  const before = active === null ? null : previous[active];
  const value = shown ? shown[metric] : sum(current, metric);
  const past = before ? before[metric] : sum(previous, metric);
  const change = past ? (value - past) / past : null;
  const name = metrics.find((item) => item.key === metric)?.label;
  const y = (amount: number) => size.height - (amount / top) * size.height;
  const line = previous.map((row, index) => `${index ? "L" : "M"}${((index + 0.5) / count) * size.width},${y(row[metric])}`).join("");

  const pick = (event: PointerEvent<HTMLDivElement>) => {
    const box = area.current?.getBoundingClientRect();
    if (!box || !count) return;
    window.clearTimeout(timer.current);
    setActive(Math.min(count - 1, Math.max(0, Math.floor(((event.clientX - box.left) / box.width) * count))));
  };
  const release = () => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setActive(null), 1600);
  };

  return (
    <div className="rounded-2xl bg-surface p-4 surface-ring">
      <Segmented
        block
        value={days}
        onChange={(next) => {
          setActive(null);
          setDays(next);
        }}
        options={[
          { value: "7", label: s.cabinet.week },
          { value: "30", label: s.cabinet.month },
          { value: "90", label: s.cabinet.quarter },
          { value: "365", label: s.cabinet.year },
        ]}
      />
      <div aria-live="polite" className={cn("mt-4 mb-4 min-w-0", !data && "invisible")}>
        <p className="truncate text-meta text-fg-2 tabular-nums">{shown ? label(shown.day) : name}</p>
        <div className="flex min-w-0 items-center gap-2">
          <p className="truncate text-large font-semibold tracking-tight tabular-nums">{num(value)}</p>
          {change !== null && (
            <span
              className={cn(
                "shrink-0 rounded-full bg-surface-2 px-2 text-footnote leading-5 font-medium tabular-nums",
                change > 0 ? "text-good" : change < 0 ? "text-bad" : "text-fg-2",
              )}
            >
              {percent.format(change)}
            </span>
          )}
        </div>
        <p className="truncate text-footnote text-fg-3 tabular-nums">{before ? `${num(past)} · ${label(before.day)}` : s.cabinet[`was${days}` as const](num(past))}</p>
      </div>
      <div
        onPointerDown={pick}
        onPointerMove={(event) => (event.pointerType === "mouse" || event.buttons) && pick(event)}
        onPointerUp={release}
        onPointerCancel={release}
        onPointerLeave={release}
        className="relative h-40 touch-pan-y select-none"
      >
        {[0, 0.5].map((level) => (
          <div key={level} aria-hidden style={{ top: `${level * 100}%` }} className="absolute inset-x-0 flex h-0 items-center gap-2">
            <i className="h-px flex-1 bg-hair" />
            <span className={cn("w-8 text-caption text-fg-3 tabular-nums", !data && "invisible")}>{compact.format(top * (1 - level))}</span>
          </div>
        ))}
        <div ref={area} className="absolute inset-y-0 right-10 left-0">
          <AnimatePresence initial={first}>
            {current.map((row, index) => {
              const place = { x: `${((index + 0.15) / count) * 100}%`, scaleX: 0.7 / count };
              return (
                <motion.div
                  key={count - 1 - index}
                  initial={{ ...place, scaleY: 0 }}
                  animate={{
                    ...place,
                    scaleY: Math.max(row[metric] / top, 2 / size.height),
                    opacity: active === null || active === index ? 1 : 0.32,
                  }}
                  exit={{ scaleY: 0, opacity: 0 }}
                  transition={{ ...tween(duration.slow), delay: first ? index * 0.012 : 0, opacity: tween(duration.fast) }}
                  className={cn("absolute inset-0 origin-bottom-left", row[metric] ? "bg-accent" : "bg-surface-3")}
                />
              );
            })}
          </AnimatePresence>
          <svg aria-hidden viewBox={`0 0 ${size.width} ${size.height}`} className="pointer-events-none absolute inset-0 size-full overflow-visible">
            <AnimatePresence initial={first}>
              {previous.some((row) => row[metric]) && (
                <motion.g
                  key={`${unit}:${count}:${metric}`}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ ...tween(duration.slow), delay: first ? 0.24 : 0 }}
                >
                  <path d={line} fill="none" strokeWidth={4} strokeLinejoin="round" strokeLinecap="round" className="stroke-bg" />
                  <path d={line} fill="none" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" className="stroke-fg-2" />
                </motion.g>
              )}
            </AnimatePresence>
            {before && active !== null && (
              <circle cx={((active + 0.5) / count) * size.width} cy={y(before[metric])} r={3.5} strokeWidth={2} className="fill-fg-2 stroke-bg" />
            )}
          </svg>
        </div>
      </div>
      <div className={cn("mt-2 mr-10 flex justify-between text-caption text-fg-3 tabular-nums", !data && "invisible")}>
        <span>{current[0] && label(current[0].day, true)}</span>
        <span>{current.at(-1) && label(current.at(-1)!.day, true)}</span>
      </div>
      <div className={cn("mt-4 grid grid-cols-5 gap-1", !data && "invisible")}>
        {metrics.map((item) => {
          const selected = item.key === metric;
          const Icon = item.icon;
          return (
            <button
              key={item.key}
              type="button"
              aria-pressed={selected}
              aria-label={item.label}
              onClick={() => {
                if (selected) return;
                haptic("select");
                setMetric(item.key);
              }}
              className={cn(
                "relative flex h-14 min-w-0 touch-manipulation flex-col items-center justify-center gap-1 rounded-md transition-colors duration-200",
                selected ? "text-fg" : "text-fg-3",
              )}
            >
              {selected && (
                <motion.span layoutId={knob} transition={spring} className="absolute inset-0 rounded-md bg-surface-3 shadow-[inset_0_1px_0_var(--shine)]" />
              )}
              <Icon size={16} strokeWidth={1.75} aria-hidden className="relative" />
              <span className={cn("relative max-w-full truncate px-1 text-footnote font-medium tabular-nums", !selected && "text-fg-2")}>
                {num(shown ? shown[item.key] : sum(current, item.key))}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
