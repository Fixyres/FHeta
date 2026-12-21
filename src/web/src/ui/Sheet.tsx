import { motion, type PanInfo, PresenceContext, useDragControls, useMotionValue } from "motion/react";
import { Activity, type ReactNode, startTransition, useCallback, useDeferredValue, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/cn";
import { idle, useSettled } from "@/lib/idle";
import { duration, tween, useSlide } from "@/lib/motion";
import { useOverlay } from "@/nav/back";
import { usePanelHeight } from "@/ui/usePanelHeight";
import { Glass } from "@/ui/Glass";

type Props = {
  open: boolean;
  onClose: () => void;
  title?: string;
  head?: ReactNode;
  footer?: ReactNode;
  tall?: boolean;
  heavy?: boolean;
  children: ReactNode;
};

type PanelProps = Omit<Props, "open" | "heavy"> & { shown: boolean };

function Panel({ shown, onClose, title, head, footer, tall, children }: PanelProps) {
  const content = useRef<HTMLDivElement>(null);
  const box = usePanelHeight(content, tall);
  const drag = useDragControls();
  const y = useMotionValue(0);
  const [dragged, setDragged] = useState(0);
  const slide = useSlide<HTMLDivElement>("none", { from: `translateY(calc(100% - ${dragged}px))`, leave: duration.base });

  const release = (_: PointerEvent, info: PanInfo) => {
    if (info.offset.y <= 96 && info.velocity.y <= 640) return;
    y.stop();
    setDragged(y.get());
    onClose();
  };

  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center">
      <motion.div
        className="absolute inset-0 bg-scrim"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={tween(duration.slow)}
        onClick={onClose}
      />
      <div ref={slide} className={cn("flex max-h-[calc(100%-var(--safe-top)-48px)] w-full max-w-180 flex-col", tall && "h-full")}>
        <Glass
          strong
          role="dialog"
          aria-modal="true"
          aria-label={title}
          style={{ y, willChange: shown ? "transform" : "auto" }}
          drag="y"
          dragControls={drag}
          dragListener={false}
          dragConstraints={{ top: 0, bottom: 0 }}
          dragElastic={{ top: 0, bottom: 1 }}
          dragSnapToOrigin
          onDragEnd={release}
          className="flex min-h-0 flex-auto flex-col rounded-t-2xl"
        >
          <div className="shrink-0 touch-none px-4 pt-2 pb-3" onPointerDown={(event) => drag.start(event)}>
            <div className="mx-auto h-1 w-9 rounded-full bg-hair-2" />
            {title && <h2 className="mt-3 truncate px-10 text-center text-headline leading-8 font-semibold">{title}</h2>}
            {head && <div className="mt-3">{head}</div>}
          </div>
          <div
            className={cn(
              "min-h-0",
              tall ? "relative flex flex-1 flex-col overflow-hidden" : "no-scrollbar overflow-y-auto overscroll-contain px-4",
              !tall && (footer ? "pb-4" : "pb-[calc(var(--safe-bottom)+16px)]"),
            )}
          >
            {tall ? children : (
              <div ref={box} className="overflow-clip [overflow-anchor:none]">
                <div ref={content} className="flow-root">{children}</div>
              </div>
            )}
          </div>
          {footer && <div className="relative shrink-0 border-t border-hair px-4 pt-3 pb-[calc(var(--safe-bottom)+16px)]">{footer}</div>}
        </Glass>
      </div>
    </div>
  );
}

function Presence({ present, onDone, children }: { present: boolean; onDone: () => void; children: ReactNode }) {
  const id = useId();
  const [members] = useState(() => new Map<string | number, boolean>());
  const live = useRef(present);
  const done = useRef(onDone);
  useLayoutEffect(() => {
    live.current = present;
    done.current = onDone;
  });
  const context = useMemo(
    () => ({
      id,
      isPresent: present,
      onExitComplete: (member: string | number) => {
        members.set(member, true);
        for (const complete of members.values()) if (!complete) return;
        done.current();
      },
      register: (member: string | number) => {
        members.set(member, false);
        return () => {
          members.delete(member);
          if (!live.current && !members.size) done.current();
        };
      },
    }),
    [id, present, members],
  );
  useMemo(() => {
    for (const member of members.keys()) members.set(member, false);
  }, [present, members]);
  useEffect(() => {
    if (!present && !members.size) done.current();
  }, [present, members]);
  return <PresenceContext value={context}>{children}</PresenceContext>;
}

export function Sheet({ open: wanted, onClose, heavy, ...props }: Props) {
  useOverlay(wanted, onClose);
  const open = useDeferredValue(wanted);
  const settled = useSettled(1500, true);
  const [shown, setShown] = useState(open);
  const [round, setRound] = useState(0);
  if (open && !shown) setShown(true);
  const closing = useRef(false);
  closing.current = shown && !open;
  const later = useRef(() => {});
  useEffect(() => () => later.current(), []);
  useEffect(() => {
    if (open) later.current();
  }, [open]);
  const finish = useCallback(() => {
    if (!closing.current) return;
    closing.current = false;
    setShown(false);
    if (heavy) {
      setRound((value) => value + 1);
      return;
    }
    later.current();
    later.current = idle(() => startTransition(() => setRound((value) => value + 1)), 1000);
  }, [heavy]);
  if (!shown && !settled) return null;
  const panel = (
    <Presence key={round} present={open} onDone={finish}>
      <Panel shown={shown} onClose={onClose} {...props} />
    </Presence>
  );
  return createPortal(
    heavy ? (
      <Activity mode={shown ? "visible" : "hidden"}>{panel}</Activity>
    ) : (
      <div aria-hidden={!shown || undefined} data-veil style={shown ? undefined : { clipPath: "inset(50%)" }}>
        {panel}
      </div>
    ),
    document.body,
  );
}
