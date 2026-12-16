import { idle } from "@/lib/idle";

const seen = new Set<string>();
const queue: (() => Promise<unknown>)[] = [];
const limit = 2;
let running = 0;
let busy = 0;
let waiting = false;

const saving = () => (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData === true;

export const calmIn = () => Math.max(0, busy - performance.now());

const touch = () => {
  busy = performance.now() + 700;
};

for (const event of ["pointerdown", "touchmove", "wheel", "keydown", "scroll"]) addEventListener(event, touch, { passive: true, capture: true });

function pump() {
  if (waiting || running >= limit || !queue.length) return;
  const rest = busy - performance.now();
  waiting = true;
  const go = () =>
    idle(() => {
      waiting = false;
      if (performance.now() < busy) return pump();
      const task = queue.shift();
      if (!task) return;
      running++;
      task()
        .catch(() => undefined)
        .finally(() => {
          running--;
          pump();
        });
      pump();
    }, 2000);
  if (rest > 0) setTimeout(go, rest + 50);
  else go();
}

export function crawl(key: string, task: () => Promise<unknown>) {
  if (saving() || seen.has(key)) return;
  seen.add(key);
  queue.push(task);
  pump();
}
