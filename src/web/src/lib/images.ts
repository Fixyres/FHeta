const ready = new Map<string, HTMLImageElement>();
const cacheSize = 48;
const broken = new Set<string>();
const pending = new Map<string, Promise<void>>();

export function forget(src: string) {
  ready.delete(src);
  broken.add(src);
}

export type ImageState = "ready" | "broken" | "loading";

export function imageState(src: string | null | undefined): ImageState {
  if (!src || broken.has(src)) return "broken";
  return ready.has(src) ? "ready" : "loading";
}

async function decode(src: string) {
  const image = new Image();
  image.decoding = "async";
  if (typeof image.decode === "function") {
    image.src = src;
    try {
      await image.decode();
    } catch (error) {
      if (!image.complete || !image.naturalWidth) throw error;
    }
  } else {
    await new Promise<void>((resolve, reject) => {
      image.onload = () => resolve();
      image.onerror = () => reject(new Error(src));
      image.src = src;
    });
  }
  if (broken.has(src)) throw new Error(src);
  ready.set(src, image);
  if (ready.size > cacheSize) ready.delete(ready.keys().next().value!);
}

export function loadImage(src: string): Promise<void> {
  const cached = ready.get(src);
  if (cached) {
    ready.delete(src);
    ready.set(src, cached);
    return Promise.resolve();
  }
  if (!src || broken.has(src)) return Promise.reject(new Error(src));
  const running = pending.get(src);
  if (running) return running;
  const task = decode(src)
    .catch((error: unknown) => {
      forget(src);
      throw error;
    })
    .finally(() => pending.delete(src));
  pending.set(src, task);
  return task;
}

export async function preload(sources: (string | null | undefined)[], cap = 400): Promise<void> {
  const tasks = [];
  for (const src of new Set(sources)) {
    if (src && !broken.has(src)) tasks.push(loadImage(src));
  }
  if (!tasks.length) return;
  let timer: ReturnType<typeof setTimeout>;
  const timeout = new Promise<void>((resolve) => {
    timer = setTimeout(resolve, cap);
  });
  await Promise.race([Promise.allSettled(tasks), timeout]);
  clearTimeout(timer!);
}
