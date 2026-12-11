import { type InputHTMLAttributes, type ReactNode, type TextareaHTMLAttributes, useId } from "react";
import { cn } from "@/lib/cn";

function Ring({ invalid }: { invalid?: boolean }) {
  return (
    <span
      aria-hidden
      className={cn(
        "pointer-events-none absolute inset-0 rounded-[inherit] ring-1 ring-inset transition-opacity duration-200",
        invalid ? "opacity-100 ring-bad" : "opacity-0 ring-fg-3 peer-focus:opacity-100",
      )}
    />
  );
}

function Label({ id, label, length, max }: { id: string; label?: string; length: number; max?: number }) {
  if (!label) return null;
  return (
    <div className="mb-2 flex items-baseline justify-between gap-3 px-1">
      <label htmlFor={id} className="min-w-0 truncate text-meta font-medium text-fg-2">
        {label}
      </label>
      {max !== undefined && <span className="shrink-0 text-footnote text-fg-3 tabular-nums">{max - length}</span>}
    </div>
  );
}

type Base = { label?: string; value: string; onChange: (value: string) => void; invalid?: boolean; className?: string };

type FieldProps = Base & Omit<InputHTMLAttributes<HTMLInputElement>, keyof Base | "id"> & { leading?: ReactNode; trailing?: ReactNode };

export function TextField({ label, value, onChange, invalid, leading, trailing, maxLength, className, ...props }: FieldProps) {
  const id = useId();
  return (
    <div className={className}>
      <Label id={id} label={label} length={value.length} max={maxLength} />
      <div className="relative flex h-11 items-center gap-3 rounded-md bg-surface px-4 text-fg-3 surface-ring">
        {leading}
        <input
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          maxLength={maxLength}
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          aria-invalid={invalid || undefined}
          className="peer h-full min-w-0 flex-1 bg-transparent text-input text-fg outline-none placeholder:text-fg-3"
          {...props}
        />
        <Ring invalid={invalid} />
        {trailing}
      </div>
    </div>
  );
}

type AreaProps = Base & Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, keyof Base | "id">;

export function TextArea({ label, value, onChange, invalid, maxLength, rows = 3, className, ...props }: AreaProps) {
  const id = useId();
  return (
    <div className={className}>
      <Label id={id} label={label} length={value.length} max={maxLength} />
      <div className="relative flex rounded-md bg-surface surface-ring">
        <textarea
          id={id}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          maxLength={maxLength}
          rows={rows}
          aria-invalid={invalid || undefined}
          className="peer no-scrollbar w-full resize-none bg-transparent px-4 py-3 text-input text-fg outline-none placeholder:text-fg-3"
          {...props}
        />
        <Ring invalid={invalid} />
      </div>
    </div>
  );
}
