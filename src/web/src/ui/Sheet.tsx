import { AnimatePresence, motion, type PanInfo, useDragControls, useMotionValue } from "motion/react";
import { type ReactNode, useState } from "react";
import { createPortal } from "react-dom";
import { cn } from "@/lib/cn";
import { duration, tween, useSlide } from "@/lib/motion";
import { useOverlay } from "@/nav/back";
import { Glass } from "@/ui/Glass";

type Props = {
  open: boolean;
  onClose: () => void;
  title?: string;
  head?: ReactNode;
  footer?: ReactNode;
  tall?: boolean;
  children: ReactNode;
};

type PanelProps = Omit<Props, "open">;

function Panel({ onClose, title, head, footer, tall, children }: PanelProps) {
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
          style={{ y }}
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
            {children}
          </div>
          {footer && <div className="relative shrink-0 border-t border-hair px-4 pt-3 pb-[calc(var(--safe-bottom)+16px)]">{footer}</div>}
        </Glass>
      </div>
    </div>
  );
}

export function Sheet({ open, onClose, ...props }: Props) {
  useOverlay(open, onClose);
  return createPortal(<AnimatePresence>{open && <Panel onClose={onClose} {...props} />}</AnimatePresence>, document.body);
}
