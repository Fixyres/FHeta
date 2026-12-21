import { ImageOff } from "lucide-react";
import { motion } from "motion/react";
import { type ReactNode, useLayoutEffect, useState } from "react";
import { cn } from "@/lib/cn";
import { forget, imageState, type ImageState, loadImage } from "@/lib/images";
import { tween } from "@/lib/motion";

type Source = string | null | undefined;

function Picture({ src, alt = "", className, fallback }: { src: string; alt?: string; className?: string; fallback?: ReactNode }) {
  const [state, setState] = useState<ImageState | "fade">(() => imageState(src));

  useLayoutEffect(() => {
    if (state !== "loading") return;
    const current = imageState(src);
    if (current !== "loading") {
      setState(current);
      return;
    }
    let alive = true;
    loadImage(src).then(
      () => alive && setState("fade"),
      () => alive && setState("broken"),
    );
    return () => {
      alive = false;
    };
  }, [src, state]);

  if (state === "loading" || state === "broken") return fallback ?? null;
  const props = {
    src,
    alt,
    draggable: false,
    className: cn("absolute inset-0 size-full object-cover", className),
    onError: () => {
      forget(src);
      setState("broken");
    },
  };
  if (state === "ready") return <img {...props} decoding="sync" />;
  return (
    <>
      {fallback && (
        <motion.span aria-hidden className="absolute inset-0 grid place-items-center" initial={{ opacity: 1 }} animate={{ opacity: 0 }} transition={tween()}>
          {fallback}
        </motion.span>
      )}
      <motion.img {...props} decoding="async" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={tween()} />
    </>
  );
}

export function Img({ src, alt, className, fallback }: { src: Source; alt?: string; className?: string; fallback?: ReactNode }) {
  return src ? <Picture key={src} src={src} alt={alt} className={className} fallback={fallback} /> : (fallback ?? null);
}

const letter = (name: string | null | undefined) => Array.from((name ?? "").trim())[0]?.toUpperCase() ?? "?";

const iconSizes = {
  24: "size-6 rounded-xs",
  32: "size-8 rounded-sm",
  40: "size-10 rounded-sm",
  48: "size-12 rounded-sm",
  56: "size-14 rounded-md",
  72: "size-18 rounded-md",
};

const avatarSizes = {
  16: "size-4 text-[0.5rem]",
  24: "size-6 text-caption",
  32: "size-8 text-meta",
  40: "size-10 text-headline",
  48: "size-12 text-title",
  56: "size-14 text-title",
  72: "size-18 text-large",
};

export const ModuleIcon = ({ module, size, className }: { module: { icon: Source }; size: keyof typeof iconSizes; className?: string }) => (
  <Cover src={module.icon} size={size} className={className} />
);

type AvatarProps = { src: Source; name: string | null | undefined; size: keyof typeof avatarSizes; className?: string };

export const Avatar = ({ src, name, size, className }: AvatarProps) => (
  <span aria-hidden className={cn("frame relative grid shrink-0 place-items-center overflow-hidden rounded-full bg-avatar font-semibold text-fg-2 select-none", avatarSizes[size], "leading-none", className)}>
    {src ? <Picture key={src} src={src} fallback={letter(name)} /> : letter(name)}
  </span>
);

export function Cover({ src, size, className }: { src: Source; size: keyof typeof iconSizes; className?: string }) {
  return (
    <span aria-hidden className={cn("frame relative grid shrink-0 place-items-center overflow-hidden bg-surface-2 text-fg-3", iconSizes[size], className)}>
      {src ? <Picture key={src} src={src} className="bg-surface-2" fallback={<ImageOff strokeWidth={1.5} className="size-1/2" />} /> : <ImageOff strokeWidth={1.5} className="size-1/2" />}
    </span>
  );
}
