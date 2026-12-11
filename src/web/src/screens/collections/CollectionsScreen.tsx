import { useQuery } from "@tanstack/react-query";
import { FolderPlus, Plus } from "lucide-react";
import { useState } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { CollectionSheet } from "@/blocks/CollectionSheet";
import { Failure } from "@/blocks/Failure";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { preload } from "@/lib/images";
import { Screen } from "@/nav/Screen";
import { nav } from "@/nav/store";
import { Button } from "@/ui/Button";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";

function List({ onCreate }: { onCreate: () => void }) {
  const { s } = useI18n();
  const list = useQuery({
    queryKey: ["collections", "mine"],
    queryFn: async () => {
      const found = await api.myCollections();
      await preload(found.slice(0, 6).map((item) => item.avatar));
      return found;
    },
  });
  const reveal = useReveal("collections-mine");

  if (list.isPending) return <Pending />;
  if (list.isError) return <Failure fill error={list.error} onRetry={() => list.refetch()} />;
  if (!list.data.length)
    return (
      <EmptyState
        fill
        icon={FolderPlus}
        title={s.collections.noMine}
        hint={s.collections.noMineHint}
        action={
          <Button variant="primary" icon={Plus} onClick={onCreate}>
            {s.collections.newCollection}
          </Button>
        }
      />
    );
  return (
    <div className="grid grid-cols-1 gap-2">
      {list.data.map((collection, index) => (
        <RevealItem key={collection.id} active={reveal} index={index}>
          <CollectionCard collection={collection} owner={false} />
        </RevealItem>
      ))}
      <Button block icon={Plus} onClick={onCreate} className="mt-2">
        {s.collections.newCollection}
      </Button>
    </div>
  );
}

export function CollectionsScreen() {
  const [creating, setCreating] = useState(false);
  return (
    <Screen>
      <List onCreate={() => setCreating(true)} />
      <CollectionSheet open={creating} onClose={() => setCreating(false)} onSaved={(saved) => nav.push({ name: "collection", id: saved.id })} />
    </Screen>
  );
}
