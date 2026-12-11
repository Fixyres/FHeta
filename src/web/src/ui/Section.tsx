import type { ReactNode } from "react";

type Props = { title: string; aside?: ReactNode; className?: string; children: ReactNode };

export function Section({ title, aside, className, children }: Props) {
  return (
    <section className={className}>
      <div className="mb-2 flex h-6 items-center gap-3 px-3">
        <h2 className="min-w-0 flex-1 truncate text-subhead font-medium text-fg-2">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}
