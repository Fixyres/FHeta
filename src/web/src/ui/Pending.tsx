import { cn } from "@/lib/cn";

export function Pending({ className }: { className?: string }) {
  return <div aria-busy className={cn("min-h-60", className)} />;
}
