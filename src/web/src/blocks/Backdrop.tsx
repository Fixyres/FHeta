import { cn } from "@/lib/cn";
import { imageState } from "@/lib/images";
import { Img } from "@/ui/Img";

type Props = { src: string | null | undefined; at?: { x: string; y: string } };

export function Backdrop({ src, at }: Props) {
  if (imageState(src) === "broken") return null;
  return (
    <div
      aria-hidden
      style={at && { left: `calc(-1 * (${at.x} + 16px + max(0px, 50vw - 360px)))`, top: `calc(-1 * (${at.y}))` }}
      className={cn(
        "pointer-events-none absolute h-80 overflow-hidden opacity-60 [mask-image:linear-gradient(to_bottom,#000_24%,transparent)] light:opacity-40",
        at ? "w-screen" : "inset-x-0 top-0",
      )}
    >
      <div className="absolute -inset-16 blur-3xl saturate-150">
        <Img src={src} />
      </div>
    </div>
  );
}
