import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";
import { forget, imageState, loadImage } from "@/lib/images";
import { tween } from "@/lib/motion";

type Source = string | null | undefined;

function useImage(src: Source) {
  const [entry, setEntry] = useState(() => ({ src, state: imageState(src), instant: imageState(src) === "ready" }));

  let current = entry;
  if (entry.src !== src) {
    const state = imageState(src);
    current = { src, state, instant: state === "ready" };
    setEntry(current);
  }

  useEffect(() => {
    if (!src || entry.state !== "loading") return;
    let alive = true;
    const settle = (state: "ready" | "broken") => alive && setEntry((value) => (value.src === src ? { ...value, state } : value));
    loadImage(src).then(
      () => settle("ready"),
      () => settle("broken"),
    );
    return () => {
      alive = false;
    };
  }, [src, entry.state]);

  const fail = () => {
    if (src) forget(src);
    setEntry((value) => (value.src === src ? { ...value, state: "broken" } : value));
  };
  return { ...current, fail };
}

function Picture({ image, alt = "", className }: { image: ReturnType<typeof useImage>; alt?: string; className?: string }) {
  if (image.state !== "ready" || !image.src) return null;
  if (image.instant)
    return <img key={image.src} src={image.src} alt={alt} draggable={false} decoding="async" onError={image.fail} className={cn("absolute inset-0 size-full object-cover", className)} />;
  return (
    <motion.img
      key={image.src}
      src={image.src}
      alt={alt}
      draggable={false}
      decoding="async"
      onError={image.fail}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={tween()}
      className={cn("absolute inset-0 size-full object-cover", className)}
    />
  );
}

export function Img({ src, alt, className }: { src: Source; alt?: string; className?: string }) {
  return <Picture image={useImage(src)} alt={alt} className={className} />;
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
  24: "size-6 text-caption",
  32: "size-8 text-meta",
  40: "size-10 text-headline",
  48: "size-12 text-title",
  56: "size-14 text-title",
  72: "size-18 text-large",
};

type IconProps = { module: { icon: Source }; size: keyof typeof iconSizes; className?: string };

export function ModuleIcon({ module, size, className }: IconProps) {
  const image = useImage(module.icon);
  if (image.state === "broken") return null;
  return (
    <span aria-hidden className={cn("frame relative shrink-0 overflow-hidden bg-surface-2", iconSizes[size], className)}>
      <Picture image={image} />
    </span>
  );
}

type AvatarProps = { src: Source; name: string | null | undefined; size: keyof typeof avatarSizes; className?: string };

export const Avatar = ({ src, name, size, className }: AvatarProps) => (
  <span aria-hidden className={cn("frame relative grid shrink-0 place-items-center overflow-hidden rounded-full bg-surface-2 font-semibold text-fg-2 select-none", avatarSizes[size], className)}>
    {letter(name)}
    <Img src={src} />
  </span>
);

export function Cover({ src, size, className }: { src: Source; size: keyof typeof avatarSizes; className?: string }) {
  const image = useImage(src);
  if (image.state === "broken") return null;
  return (
    <span aria-hidden className={cn("frame relative shrink-0 overflow-hidden rounded-full bg-surface-2", avatarSizes[size], className)}>
      <Picture image={image} />
    </span>
  );
}
