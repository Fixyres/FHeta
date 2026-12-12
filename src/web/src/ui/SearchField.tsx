import { Search, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useRef } from "react";
import { cn } from "@/lib/cn";
import { duration, tween } from "@/lib/motion";
import { Glass } from "@/ui/Glass";

type Props = { value: string; onChange: (value: string) => void; onSubmit: () => void; placeholder: string; clearLabel: string; className?: string };

export function SearchField({ value, onChange, onSubmit, placeholder, clearLabel, className }: Props) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <Glass className={cn("flex h-11 items-center rounded-full pr-2 pl-3 text-fg-3", className)}>
      <Search size={18} strokeWidth={2} aria-hidden className="shrink-0" />
      <input
        ref={input}
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
          onSubmit();
          input.current?.blur();
        }}
        placeholder={placeholder}
        enterKeyHint="search"
        maxLength={168}
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        className="h-full min-w-0 flex-1 bg-transparent pl-2 text-input text-ellipsis text-fg outline-none placeholder:text-fg-3"
      />
      <AnimatePresence initial={false}>
        {value && (
          <motion.button
            type="button"
            aria-label={clearLabel}
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.8 }}
            transition={tween(duration.fast)}
            onClick={() => {
              onChange("");
              input.current?.focus();
            }}
            className="grid size-7 shrink-0 touch-manipulation place-items-center rounded-full bg-surface-2 text-fg-2"
          >
            <X size={14} strokeWidth={2.5} aria-hidden />
          </motion.button>
        )}
      </AnimatePresence>
    </Glass>
  );
}
