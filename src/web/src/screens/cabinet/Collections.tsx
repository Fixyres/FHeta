import { useQuery } from "@tanstack/react-query";
import { FolderPlus, Plus } from "lucide-react";
import { useState } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { CollectionSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { preload } from "@/lib/images";
import { nav } from "@/nav/store";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";
import { Section } from "@/ui/Section";

export function MyCollections() {
  const { s } = useI18n();
  const [creating, setCreating] = useState(false);
  const reveal = useReveal("cabinet-collections");
  const list = useQuery({
    queryKey: ["collections", "mine"],
    queryFn: async () => {
      const found = await api.myCollections();
      await preload(found.slice(0, 6).map((item) => item.avatar));
      return found;
    },
  });
  const create = () => setCreating(true);
  return (
    <Section title={s.cabinet.yourCollections}>
      {list.isPending && <Pending />}
      {list.isError && <Failure error={list.error} onRetry={() => list.refetch()} />}
      {list.data && !list.data.length && (
        <EmptyState
          className="min-h-40 rounded-xl bg-surface surface-ring"
          icon={FolderPlus}
          title={s.collections.noMine}
          hint={s.collections.noMineHint}
          action={
            <Button variant="primary" icon={Plus} onClick={create}>
              {s.collections.newCollection}
            </Button>
          }
        />
      )}
      {list.data && list.data.length > 0 && (
        <div className="grid grid-cols-1 gap-2">
          {list.data.map((collection, index) => (
            <RevealItem key={collection.id} active={reveal} index={index}>
              <CollectionCard collection={collection} owner={false} />
            </RevealItem>
          ))}
          <Button block icon={Plus} onClick={create} className="mt-2">
            {s.collections.newCollection}
          </Button>
        </div>
      )}
      <CollectionSheet open={creating} onClose={() => setCreating(false)} onSaved={(saved) => nav.push({ name: "collection", id: saved.id })} />
    </Section>
  );
}
