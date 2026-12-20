import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Layers, Loader2, Plus, Trash2, X } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { memo, type ReactNode, useCallback, useMemo, useRef, useState } from "react";
import { ModulePicker } from "@/blocks/ModulePicker";
import { useI18n } from "@/i18n";
import { type Lang, langs } from "@/i18n/define";
import { ApiError, api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { useSettled } from "@/lib/idle";
import { preload } from "@/lib/images";
import { duration, easing, spring, tween } from "@/lib/motion";
import { useRateLimit } from "@/lib/rateLimit";
import { haptic } from "@/lib/telegram";
import type { Collection, CollectionDetail, Descriptions, ModuleCard } from "@/lib/types";
import { useForeground } from "@/nav/layer";
import { Button } from "@/ui/Button";
import { TextArea, TextField } from "@/ui/Field";
import { Avatar, Cover } from "@/ui/Img";
import { ListRow } from "@/ui/ListRow";
import { Pending } from "@/ui/Pending";
import { Pressable } from "@/ui/Pressable";
import { Knob } from "@/ui/Knob";
import { Sheet } from "@/ui/Sheet";
import { Switch } from "@/ui/Switch";
import { Tick } from "@/ui/Tick";
import { WaitNotice } from "@/ui/WaitNotice";

type Stage = "details" | "modules";

type Draft = {
  name: string;
  description: string;
  descriptions: Descriptions;
  public: boolean;
  modules: ModuleCard[];
  avatar: string | null;
  file: File | null;
};

type Props = {
  open: boolean;
  onClose: () => void;
  collection?: CollectionDetail;
  modules?: ModuleCard[];
  start?: Stage;
  onSaved?: (saved: CollectionDetail) => void;
  onDeleted?: () => void;
};

function EditorPane({ active, away, fade, instant, children }: { active: boolean; away: string; fade?: boolean; instant: boolean; children: ReactNode }) {
  return (
    <div
      inert={!active}
      style={{
        transform: active ? "translate3d(0, 0, 0)" : `translate3d(${away}, 0, 0)`,
        opacity: active || !fade ? 1 : 0,
        transitionProperty: "transform, opacity",
        transitionDuration: instant ? "0s" : `${duration.slow}s`,
        transitionTimingFunction: easing,
      }}
      className="absolute inset-0 flex flex-col"
    >
      {children}
    </div>
  );
}

function Head({ title, onBack }: { title: string; onBack?: () => void }) {
  const { s } = useI18n();
  return (
    <div className="relative flex h-8 items-center justify-center px-10">
      <AnimatePresence initial={false}>
        {onBack && (
          <motion.button
            type="button"
            aria-label={s.collections.back}
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.8 }}
            transition={tween(duration.base)}
            onClick={onBack}
            className="absolute left-0 grid size-8 touch-manipulation place-items-center rounded-full bg-surface-2 text-fg-2"
          >
            <ChevronLeft size={18} strokeWidth={2.25} aria-hidden />
          </motion.button>
        )}
      </AnimatePresence>
      <AnimatePresence initial={false}>
        <motion.h2
          key={title}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={tween(duration.base)}
          className="absolute inset-x-10 truncate text-center text-headline font-semibold"
        >
          {title}
        </motion.h2>
      </AnimatePresence>
    </div>
  );
}

function AvatarPicker({ draft, onChange }: { draft: Draft; onChange: (patch: Partial<Draft>) => void }) {
  const { s } = useI18n();
  const input = useRef<HTMLInputElement>(null);
  const pick = (file: File | undefined) => {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      haptic("error");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => onChange({ avatar: String(reader.result), file });
    reader.readAsDataURL(file);
  };
  return (
    <div className="flex items-center gap-3 rounded-md bg-surface p-3 surface-ring">
      <Pressable onClick={() => input.current?.click()} className="flex min-w-0 flex-1 items-center gap-3 text-left">
        <Avatar src={draft.avatar} name={draft.name} size={56} className="rounded-md" />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-body font-medium">{s.collections.avatar}</span>
          <span className="block truncate text-meta text-fg-3">{s.collections.avatarHint}</span>
        </span>
      </Pressable>
      {draft.avatar && <Button variant="ghost" size="sm" icon={X} aria-label={s.collections.removeAvatar} onClick={() => onChange({ avatar: null, file: null })} />}
      <input
        ref={input}
        type="file"
        accept="image/jpeg,image/png,image/webp,image/gif"
        hidden
        onChange={(event) => {
          pick(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
    </div>
  );
}

const clean = (value: Descriptions): Descriptions =>
  Object.fromEntries(langs.flatMap((code) => (value[code]?.trim() ? [[code, value[code].trim()]] : [])));

function Description({ draft, onChange }: { draft: Draft; onChange: (patch: Partial<Draft>) => void }) {
  const { s, lang } = useI18n();
  const [active, setActive] = useState<Lang | null>(null);
  const names = useMemo(() => new Intl.DisplayNames([lang], { type: "language" }), [lang]);
  const value = active ? (draft.descriptions[active] ?? "") : draft.description;
  const write = (text: string) => onChange(active ? { descriptions: { ...draft.descriptions, [active]: text } } : { description: text });
  const placeholder = active ? s.collections.translationPlaceholder(names.of(active) ?? active) : s.collections.descriptionPlaceholder;
  const removable = Boolean(active && value.trim());
  return (
    <div>
      <TextArea
        label={s.collections.description}
        value={value}
        onChange={write}
        placeholder={placeholder.charAt(0).toLocaleUpperCase(lang) + placeholder.slice(1)}
        maxLength={500}
      />
      <div className="mt-2 flex items-center gap-2">
        <div role="tablist" className="no-scrollbar relative flex min-w-0 flex-1 gap-1 overflow-x-auto">
          <Knob index={[null, ...langs].indexOf(active)} selector=":scope > [role=tab]" className="rounded-full bg-surface-3 shadow-[inset_0_1px_0_var(--shine)]" />
          {[null, ...langs].map((code) => {
            const on = code === active;
            const filled = Boolean((code ? draft.descriptions[code] : draft.description)?.trim());
            return (
              <button
                key={code ?? "main"}
                type="button"
                role="tab"
                aria-selected={on}
                aria-label={code ? names.of(code) : undefined}
                onClick={() => {
                  if (on) return;
                  haptic("select");
                  setActive(code);
                }}
                className={cn(
                  "relative h-8 shrink-0 touch-manipulation rounded-full px-3 text-meta font-medium transition-colors duration-200",
                  on ? "text-fg" : filled ? "text-fg-2" : "text-fg-3",
                )}
              >
                <span className="relative">{code ? code.toUpperCase() : s.collections.descriptionMain}</span>
                <motion.span aria-hidden initial={false} animate={{ scale: filled ? 1 : 0 }} transition={spring} className="absolute top-1.5 right-1.5 size-1.5 rounded-full bg-accent" />
              </button>
            );
          })}
        </div>
        <AnimatePresence initial={false}>
          {removable && (
            <motion.button
              type="button"
              aria-label={s.collections.removeTranslation}
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.8 }}
              transition={tween(duration.fast)}
              onClick={() => {
                haptic("light");
                if (active) onChange({ descriptions: { ...draft.descriptions, [active]: "" } });
                setActive(null);
              }}
              className="grid size-8 shrink-0 touch-manipulation place-items-center rounded-full bg-surface-2 text-fg-2"
            >
              <X size={14} strokeWidth={2.5} aria-hidden />
            </motion.button>
          )}
        </AnimatePresence>
      </div>
      <p className="mt-1 px-1 text-footnote text-fg-3">{s.collections.translationsHint}</p>
    </div>
  );
}

const Details = memo(function Details({
  draft,
  edit,
  onChange,
  onPick,
  onDelete,
}: {
  draft: Draft;
  edit: boolean;
  onChange: (patch: Partial<Draft>) => void;
  onPick: () => void;
  onDelete: () => void;
}) {
  const { s } = useI18n();
  const count = draft.modules.length;
  return (
    <div className="no-scrollbar flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto overscroll-contain px-4 pb-4">
      <AvatarPicker draft={draft} onChange={onChange} />
      <TextField label={s.collections.name} value={draft.name} onChange={(name) => onChange({ name })} placeholder={s.collections.namePlaceholder} maxLength={64} />
      <Description draft={draft} onChange={onChange} />
      <div className="flex items-center gap-3 rounded-md bg-surface p-3 surface-ring">
        <div className="min-w-0 flex-1">
          <p className="text-body font-medium">{s.collections.public}</p>
          <p className="text-meta text-fg-3">{draft.public ? s.collections.publicHint : s.collections.privateHint}</p>
        </div>
        <Switch checked={draft.public} onChange={(value) => onChange({ public: value })} label={s.collections.public} />
      </div>
      <Pressable onClick={onPick} className="flex w-full items-center gap-3 rounded-md bg-surface p-3 text-left surface-ring">
        <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg-3">
          <Layers size={18} strokeWidth={1.75} aria-hidden />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-body font-medium">{s.common.modules}</span>
          <span className={cn("block truncate text-meta", count ? "text-fg-3 tabular-nums" : "text-fg-2")}>{count ? s.common.moduleCount(count) : s.collections.pickHint}</span>
        </span>
        <ChevronRight size={20} strokeWidth={1.75} aria-hidden className="shrink-0 text-fg-3" />
      </Pressable>
      {edit && (
        <Button variant="danger" icon={Trash2} block onClick={onDelete} className="mt-4">
          {s.collections.delete}
        </Button>
      )}
    </div>
  );
});

const sameIds = (a: ModuleCard[], b: ModuleCard[]) => a.length === b.length && a.every((module, index) => module.id === b[index]?.id);

export function CollectionSheet({ open, onClose, collection, modules, start = "details", onSaved, onDeleted }: Props) {
  const { s } = useI18n();
  const client = useQueryClient();
  const initial = (): Draft => ({
    name: collection?.name ?? "",
    description: collection?.description ?? "",
    descriptions: collection?.descriptions ?? {},
    public: collection?.public ?? true,
    modules: collection?.modules ?? modules ?? [],
    avatar: collection?.avatar ?? null,
    file: null,
  });
  const [draft, setDraft] = useState(initial);
  const [stage, setStage] = useState<Stage>(start);
  const [instant, setInstant] = useState(true);
  const prepared = useSettled();
  const [shown, setShown] = useState(open);
  if (open !== shown) {
    setShown(open);
    if (open) {
      setDraft(initial());
      setStage(start);
      setInstant(true);
    }
  }
  const pick = useCallback(() => {
    setInstant(false);
    setStage("modules");
  }, []);
  const update = useCallback((patch: Partial<Draft>) => setDraft((value) => ({ ...value, ...patch })), []);

  const refresh = (saved: CollectionDetail) => {
    client.setQueryData(["collection", saved.id], saved);
    client.invalidateQueries({ queryKey: ["collection", saved.id, "history"] });
    client.invalidateQueries({ queryKey: ["collections"] });
    client.invalidateQueries({ queryKey: ["search"] });
  };

  const save = useMutation({
    mutationFn: (value: Draft) => {
      const body = {
        name: value.name.trim(),
        description: value.description.trim(),
        public: value.public,
      };
      const descriptions = clean(value.descriptions);
      const modules = value.modules.map((module) => module.id);
      const avatar = value.file && value.avatar ? value.avatar.slice(value.avatar.indexOf(",") + 1) : null;
      if (!collection) return api.createCollection({ ...body, descriptions, modules, avatar });
      const patch: Parameters<typeof api.editCollection>[1] = Object.fromEntries(Object.entries(body).filter(([key, next]) => collection[key as keyof typeof body] !== next));
      if (JSON.stringify(descriptions) !== JSON.stringify(clean(collection.descriptions))) patch.descriptions = descriptions;
      if (!sameIds(value.modules, collection.modules)) patch.modules = modules;
      if (value.file || (!value.avatar && collection.avatar)) patch.avatar = avatar;
      return api.editCollection(collection.id, patch);
    },
    onSuccess: (saved) => {
      haptic("success");
      refresh(saved);
      onClose();
      onSaved?.(saved);
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 429) return;
      if (collection) client.invalidateQueries({ queryKey: ["collection", collection.id] });
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteCollection(id),
    onSuccess: (_, id) => {
      haptic("success");
      client.removeQueries({ queryKey: ["collection", id] });
      client.setQueriesData<Collection[]>({ queryKey: ["collections"] }, (list) => list?.filter((item) => item.id !== id));
      client.invalidateQueries({ queryKey: ["collections"] });
      client.invalidateQueries({ queryKey: ["search"] });
      onClose();
      onDeleted?.();
    },
  });

  const name = draft.name.trim();
  const ready = Boolean(name) && draft.modules.length > 0;
  const unchanged =
    collection &&
    name === collection.name &&
    draft.description.trim() === collection.description &&
    JSON.stringify(clean(draft.descriptions)) === JSON.stringify(clean(collection.descriptions)) &&
    draft.public === collection.public &&
    draft.avatar === collection.avatar &&
    sameIds(draft.modules, collection.modules);
  const limit = useRateLimit(open ? save.error : null);
  const busy = save.isPending || remove.isPending || limit.blocked;

  const toggle = useCallback((module: ModuleCard) => {
    setDraft((value) => ({
      ...value,
      modules: value.modules.some((item) => item.id === module.id) ? value.modules.filter((item) => item.id !== module.id) : [...value.modules, module],
    }));
  }, []);

  const { mutate: deleteById } = remove;
  const deleteCollection = useCallback(() => collection && deleteById(collection.id), [collection, deleteById]);

  const title = stage === "modules" ? s.collections.pick : collection ? s.collections.editCollection : s.collections.newCollection;

  return (
    <Sheet
      open={open}
      onClose={onClose}
      tall
      head={<Head title={title} onBack={stage === "modules" && start === "details" ? () => setStage("details") : undefined} />}
      footer={
        <div className="relative">
          <Button variant="primary" block disabled={!ready || busy || unchanged} onClick={() => save.mutate(draft)}>
            <span className={cn("block transition-opacity duration-150", limit.visible && "opacity-0")}>
              {save.isPending ? <Loader2 size={20} strokeWidth={2} aria-label={s.common.save} className="animate-spin" /> : collection ? s.common.save : s.common.create}
            </span>
          </Button>
          <WaitNotice limit={limit} className="inset-y-0" />
        </div>
      }
    >
      <EditorPane active={stage === "details"} away="-24%" fade instant={instant}>
        <Details draft={draft} edit={Boolean(collection)} onChange={update} onPick={pick} onDelete={deleteCollection} />
      </EditorPane>
      <EditorPane active={stage === "modules"} away="100%" instant={instant}>
        {(prepared || !instant || stage === "modules") && <ModulePicker selected={draft.modules} onToggle={toggle} />}
      </EditorPane>
    </Sheet>
  );
}

type CollectProps = { module: ModuleCard; open: boolean; onClose: () => void };

export function CollectSheet({ module, open, onClose }: CollectProps) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [creating, setCreating] = useState(false);
  const foreground = useForeground();
  const settled = useSettled(1000, true);
  const key = ["collections", "mine", module.id];
  const mine = useQuery({
    queryKey: key,
    queryFn: async () => {
      const found = await api.myCollections(module.id);
      await preload(found.map((item) => item.avatar));
      return found;
    },
    enabled: open || settled,
  });
  const collect = useMutation({
    mutationFn: ({ item, add }: { item: Collection; add: boolean }) => api.collect(item.id, module.id, add),
    onMutate: ({ item, add }) => {
      haptic("light");
      void client.cancelQueries({ queryKey: key });
      client.setQueryData<Collection[]>(key, (list) => list?.map((entry) => (entry.id === item.id ? { ...entry, has: add, size: entry.size + (add ? 1 : -1) } : entry)));
    },
    onSuccess: (_, { item }) => {
      client.invalidateQueries({ queryKey: ["collection", item.id] });
      client.invalidateQueries({
        queryKey: ["collections"],
        predicate: (query) => query.queryKey[2] !== module.id,
      });
    },
    onError: (_, { item, add }) =>
      client.setQueryData<Collection[]>(key, (list) => list?.map((entry) => (entry.id === item.id ? { ...entry, has: !add, size: entry.size + (add ? -1 : 1) } : entry))),
  });
  const limit = useRateLimit(open && !creating ? collect.error : null);

  return (
    <>
      <Sheet
        open={open && !creating}
        onClose={onClose}
        head={
          <div className="relative">
            <h2 className={cn("truncate px-10 text-center text-headline leading-8 font-semibold transition-opacity duration-150", limit.visible && "opacity-0")}>
              {s.module.toCollection}
            </h2>
            <WaitNotice limit={limit} className="inset-y-0" />
          </div>
        }
      >
        <div className="grid grid-cols-1 gap-1">
          <ListRow
            disabled={limit.blocked}
            onClick={() => setCreating(true)}
            leading={
              <span className="grid size-10 shrink-0 place-items-center rounded-sm bg-surface-2 text-fg surface-ring">
                <Plus size={20} strokeWidth={2} aria-hidden />
              </span>
            }
            className="px-2"
          >
            <span className="font-medium">{s.collections.newCollection}</span>
          </ListRow>
          {mine.isPending && <Pending className="min-h-28" />}
          {mine.data?.map((item) => (
            <ListRow
              key={item.id}
              role="checkbox"
              aria-checked={item.has}
              disabled={collect.isPending || limit.blocked}
              onClick={() => collect.mutate({ item, add: !item.has })}
              leading={<Cover src={item.avatar} size={40} />}
              trailing={<Tick on={item.has} />}
              className="min-h-14 px-2 disabled:opacity-100"
            >
              <span className="block truncate font-medium">{item.name}</span>
              <span className="block truncate text-meta text-fg-3 tabular-nums">
                {s.common.moduleCount(item.size)}
                {!item.public && ` · ${s.collections.private}`}
              </span>
            </ListRow>
          ))}
        </div>
      </Sheet>
      {foreground && (
        <CollectionSheet
          open={open && creating}
          onClose={() => {
            setCreating(false);
            onClose();
          }}
          modules={[module]}
          onSaved={() => client.invalidateQueries({ queryKey: key })}
        />
      )}
    </>
  );
}
