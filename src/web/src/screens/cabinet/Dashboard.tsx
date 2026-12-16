import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { Failure } from "@/blocks/Failure";
import { CollectionCard } from "@/blocks/CollectionCard";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { api } from "@/lib/api";
import { preload } from "@/lib/images";
import { Chart } from "@/screens/cabinet/Chart";
import { ReviewCard } from "@/screens/cabinet/Reviews";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { RevealItem, useReveal } from "@/ui/Reveal";
import { Section } from "@/ui/Section";

export function Dashboard({ repo }: { repo: string }) {
  const { s, num } = useI18n();
  const reveal = useReveal("cabinet-modules");
  const developer = useQuery({
    queryKey: ["developer", repo],
    queryFn: async () => {
      const data = await api.developer();
      await preload(data.modules.slice(0, 8).map((module) => module.icon));
      return data;
    },
  });
  const data = developer.data;
  const shelf = useReveal("cabinet-collections");
  const collections = useQuery({
    queryKey: ["collections", "mine"],
    queryFn: async () => {
      const found = await api.myCollections();
      await preload(found.slice(0, 6).map((item) => item.avatar));
      return found;
    },
  });
  return (
    <div className="mt-6 flex flex-col gap-6">
      <Chart repo={repo} />
      {!data && developer.isError && <Failure error={developer.error} onRetry={() => developer.refetch()} />}
      {!data && !developer.isError && <Pending />}
      {data && (
        <>
          <Section title={s.cabinet.yourModules}>
            {data.modules.length ? (
              <div className="grid grid-cols-1 gap-2">
                {data.modules.map((module, index) => (
                  <RevealItem key={module.id} active={reveal} index={index}>
                    <ModuleCard
                      module={module}
                      extra={
                        <span className="inline-flex items-center gap-1">
                          <Download size={14} strokeWidth={1.75} aria-hidden />
                          {num(module.installs)}
                        </span>
                      }
                    />
                  </RevealItem>
                ))}
              </div>
            ) : (
              <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" title={s.cabinet.noModules} />
            )}
          </Section>
          <Section title={s.cabinet.yourCollections}>
            {collections.data?.length ? (
              <div className="grid grid-cols-1 gap-2">
                {collections.data.map((collection, index) => (
                  <RevealItem key={collection.id} active={shelf} index={index}>
                    <CollectionCard collection={collection} owner={false} />
                  </RevealItem>
                ))}
              </div>
            ) : collections.isError ? (
              <Failure error={collections.error} onRetry={() => collections.refetch()} />
            ) : collections.isPending ? (
              <Pending />
            ) : (
              <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" title={s.collections.noMine} />
            )}
          </Section>
          <Section title={s.cabinet.reviews}>
            {data.reviews.length ? (
              <div className="grid grid-cols-1 gap-2">
                {data.reviews.map((review) => (
                  <ReviewCard key={review.id} review={review} />
                ))}
              </div>
            ) : (
              <EmptyState className="min-h-40 rounded-xl bg-surface surface-ring" title={s.cabinet.noReviews} />
            )}
          </Section>
        </>
      )}
    </div>
  );
}
