import { idle } from "@/lib/idle";

const ready = new Set<string>();
const known = new Set<string>(JSON.parse(localStorage.getItem("fheta.images") ?? "[]") as string[]);
let saving = 0;

function remember(src: string) {
  ready.add(src);
  if (known.has(src) || src.startsWith("data:")) return;
  known.add(src);
  clearTimeout(saving);
  saving = window.setTimeout(() => idle(() => localStorage.setItem("fheta.images", JSON.stringify([...known].slice(-600))), 2000), 2000);
}

idle(() => {
  for (const src of [...known].slice(-160)) {
    const image = new Image();
    image.fetchPriority = "low";
    image.src = src;
  }
}, 1500);
const broken = new Set<string>();
const pending = new Map<string, Promise<void>>();

export function forget(src: string) {
  known.delete(src);
  ready.delete(src);
  broken.add(src);
}

export type ImageState = "ready" | "broken" | "loading";

export function imageState(src: string | null | undefined): ImageState {
  if (!src || broken.has(src)) return "broken";
  return ready.has(src) || known.has(src) ? "ready" : "loading";
}

export function loadImage(src: string): Promise<void> {
  if (ready.has(src)) return Promise.resolve();
  if (broken.has(src)) return Promise.reject(new Error(src));
  const running = pending.get(src);
  if (running) return running;
  const image = new Image();
  image.decoding = "async";
  image.src = src;
  const task = image
    .decode()
    .then(
      () => remember(src),
      (error: unknown) => {
        if (image.complete && image.naturalWidth) remember(src);
        else {
          broken.add(src);
          throw error;
        }
      },
    )
    .finally(() => pending.delete(src));
  pending.set(src, task);
  return task;
}

export function preload(sources: (string | null | undefined)[], cap = 400): Promise<void> {
  const tasks = [...new Set(sources)].filter((src): src is string => imageState(src) === "loading").map((src) => loadImage(src).catch(() => undefined));
  if (!tasks.length) return Promise.resolve();
  return Promise.race([Promise.all(tasks).then(() => undefined), new Promise<void>((resolve) => setTimeout(resolve, cap))]);
}
