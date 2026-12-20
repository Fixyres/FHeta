import type { ComponentProps } from "react";
import { cn } from "@/lib/cn";
import { Pressable } from "@/ui/Pressable";

export function Group({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      className={cn(
        "relative isolate divide-y divide-hair overflow-hidden rounded-2xl bg-surface after:pointer-events-none after:absolute after:inset-0 after:z-10 after:rounded-[inherit] after:shadow-[inset_0_1px_0_var(--shine),inset_0_0_0_1px_var(--hair)] after:content-['']",
        className,
      )}
      {...props}
    />
  );
}

export function GroupRow({ className, ...props }: ComponentProps<typeof Pressable>) {
  return <Pressable flat className={cn("flex w-full items-center gap-3 text-left transition-colors duration-150 active:bg-surface-2 disabled:opacity-100", className)} {...props} />;
}
