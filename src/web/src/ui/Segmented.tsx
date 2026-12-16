import type { LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import { startTransition, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { cn } from "@/lib/cn";
import { haptic } from "@/lib/telegram";
import { duration, tween } from "@/lib/motion";
import { Knob } from "@/ui/Knob";

type Props<T extends string> = {
  value: T;
  options: { value: T; label: string; icon?: LucideIcon }[];
  onChange: (value: T) => void;
  block?: boolean;
  className?: string;
};

export function Segmented<T extends string>({ value, options, onChange, block, className }: Props<T>) {
  const strip = useRef<HTMLDivElement>(null);
  const ruler = useRef<HTMLDivElement>(null);
  const adaptive = options.some((option) => option.icon);
  const [compact, setCompact] = useState(false);
  const [uneven, setUneven] = useState(false);
  const [picked, setPicked] = useState(value);
  const [given, setGiven] = useState(value);
  if (value !== given) {
    setGiven(value);
    setPicked(value);
  }

  useLayoutEffect(() => {
    const node = strip.current;
    const measure = ruler.current;
    if (!node || !measure) return;
    const check = () => {
      const room = node.clientWidth - 8;
      const widest = Math.max(...Array.from(measure.children, (child) => (child as HTMLElement).offsetWidth));
      setCompact(adaptive && measure.offsetWidth > room);
      setUneven(widest * measure.children.length > room);
    };
    const observer = new ResizeObserver(() => flushSync(check));
    observer.observe(node);
    observer.observe(measure);
    return () => observer.disconnect();
  }, [adaptive]);

  const index = options.findIndex((option) => option.value === picked);

  return (
    <div ref={strip} role="tablist" className={cn("relative inline-flex max-w-full rounded-md bg-surface p-1 surface-ring", block && "flex w-full", className)}>
      <Knob index={index} selector=":scope > [role=tab]" deps={[compact, uneven, options.length]} className="rounded-sm bg-surface-3 shadow-[inset_0_1px_0_var(--shine)]" />
      <div ref={ruler} aria-hidden className="invisible absolute top-0 left-0 flex h-0 w-max overflow-hidden">
        {options.map((option) => (
          <span key={option.value} className="px-3 text-meta font-medium whitespace-nowrap">
            {option.label}
          </span>
        ))}
      </div>
      {options.map((option) => {
        const active = option.value === picked;
        const Icon = option.icon;
        const iconic = compact && !active && Icon;
        return (
          <button
            key={option.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => {
              if (active) return;
              haptic("select");
              setPicked(option.value);
              startTransition(() => onChange(option.value));
            }}
            aria-label={iconic ? option.label : undefined}
            className={cn(
              "relative h-8 min-w-0 flex-1 touch-manipulation rounded-sm px-3 text-meta font-medium transition-colors duration-200",
              (adaptive || uneven) && "flex-auto",
              uneven && !adaptive && "px-2",
              iconic && "w-10 flex-none px-0",
              active ? "text-fg" : "text-fg-2",
            )}
          >
            {iconic ? (
              <Icon size={18} strokeWidth={1.75} aria-hidden className="relative mx-auto" />
            ) : (
              <motion.span
                key={compact ? "short" : "full"}
                initial={compact ? { opacity: 0 } : false}
                animate={{ opacity: 1 }}
                transition={tween(duration.base)}
                className="relative block truncate leading-8"
              >
                {option.label}
              </motion.span>
            )}
          </button>
        );
      })}
    </div>
  );
}
