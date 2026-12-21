import { type QueryClient, useQuery, useQueryClient } from "@tanstack/react-query";
import { Package, SearchX } from "lucide-react";
import { useEffect, useState } from "react";
import { CollectionCard } from "@/blocks/CollectionCard";
import { Failure } from "@/blocks/Failure";
import { ModuleCard } from "@/blocks/ModuleCard";
import { useI18n } from "@/i18n";
import { ApiError } from "@/lib/api";
import { crawlModules, personOptions, profileOptions, useMe } from "@/lib/queries";
import type { CollectionDetail, DeveloperProfile, ModuleCard as Module } from "@/lib/types";
import { Screen } from "@/nav/Screen";
import { bindsOptions } from "@/screens/admin/queries";
import { ProfileBan } from "@/screens/admin/Ban";
import { type Author, Hero } from "@/screens/developer/Hero";
import { EmptyState } from "@/ui/EmptyState";
import { Pending } from "@/ui/Pending";
import { Section } from "@/ui/Section";

function cached(client: QueryClient, repo: string): Author | undefined {
  for (const [, found] of client.getQueriesData<Module>({ queryKey: ["module"] })) {
    if (found?.owner?.repo.toLowerCase() === repo.toLowerCase()) return found.owner;
  }
  for (const [, found] of client.getQueriesData<CollectionDetail>({ queryKey: ["collection"] })) {
    const owner = found?.owner;
    if (owner?.repo?.toLowerCase() === repo.toLowerCase()) return { ...owner, repo: owner.repo };
  }
  return undefined;
}

function Ban({ author }: { author: Author }) {
  const allowed = useMe((me) => me.admin).data;
  const repo = author.repo?.toLowerCase();
  const bound = useQuery({
    ...bindsOptions("decided"),
    enabled: Boolean(allowed && repo && !author.key),
    select: (list) => list.find((bind) => bind.status === "approved" && bind.repo.toLowerCase() === repo)?.user.id,
  }).data;
  const query = author.key || (bound ? String(bound) : author.username);
  return allowed && query ? <ProfileBan query={query} /> : null;
}

export function Works({ data }: { data: DeveloperProfile }) {
  const { s } = useI18n();
  return (
    <>
      {data.repo && (
        <Section title={s.common.modules} className="mt-6">
          {data.modules.length ? (
            <div className="grid grid-cols-1 gap-2">
              {data.modules.map((module) => (
                <ModuleCard key={module.id} module={module} />
              ))}
            </div>
          ) : (
            <EmptyState icon={Package} title={s.profile.empty} />
          )}
        </Section>
      )}
      {data.collections.length > 0 && (
        <Section title={s.common.collections} className="mt-6">
          <div className="grid grid-cols-1 gap-2">
            {data.collections.map((collection) => (
              <CollectionCard key={collection.id} collection={collection} owner={false} />
            ))}
          </div>
        </Section>
      )}
    </>
  );
}

export function DeveloperScreen({ repo, person }: { repo?: string; person?: string }) {
  const { s } = useI18n();
  const client = useQueryClient();
  const [early] = useState(() => (repo ? cached(client, repo) : undefined));
  const byRepo = useQuery({ ...profileOptions(repo ?? ""), enabled: Boolean(repo) });
  const byKey = useQuery({ ...personOptions(person ?? ""), enabled: Boolean(person) });
  const query = repo ? byRepo : byKey;
  const data = query.data;
  const head = data ?? early;
  useEffect(() => {
    if (data) crawlModules(client, data.modules);
  }, [client, data]);

  if (!head) {
    if (!query.isError) return <Screen />;
    const gone = query.error instanceof ApiError && query.error.status === 404;
    return <Screen>{gone ? <EmptyState fill icon={SearchX} title={s.common.nothing} /> : <Failure fill error={query.error} onRetry={() => query.refetch()} />}</Screen>;
  }

  return (
    <Screen>
      <Hero author={head} />
      <Ban author={head} />
      {query.isPending && <Pending className="mt-6" />}
      {query.isError && <Failure error={query.error} onRetry={() => query.refetch()} />}
      {data && <Works data={data} />}
    </Screen>
  );
}
