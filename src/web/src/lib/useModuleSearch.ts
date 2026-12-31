import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const empty = { query: "", preview: false };

export function useModuleSearch(platforms: string | null, active = true) {
  const client = useQueryClient();
  const [input, setInput] = useState("");
  const text = input.trim().replace(/\s+/g, " ");
  const [{ query, preview }, setRequest] = useState(empty);

  useEffect(() => {
    if (!active || !text || !platforms || (text === query && !preview)) return;
    const timer = window.setTimeout(() => {
      const cached = client.getQueryState(["search", text, platforms, false]);
      const fresh = cached?.status === "success" && !cached.isInvalidated && Date.now() - cached.dataUpdatedAt < 5 * 60_000;
      setRequest({ query: text, preview: text !== query && !fresh });
    }, text === query ? 720 : 380);
    return () => window.clearTimeout(timer);
  }, [text, query, preview, active, platforms, client]);

  const search = useQuery({
    queryKey: ["search", query, platforms, preview],
    queryFn: () => api.search({ query, platforms: platforms ?? "heroku", preview }),
    enabled: active && Boolean(query) && platforms !== null,
    placeholderData: keepPreviousData,
    gcTime: preview ? 30_000 : 5 * 60_000,
    retry: false,
  });

  const field = {
    value: input,
    onChange(value: string) {
      setInput(value);
      if (!value.trim()) setRequest(empty);
    },
    onSubmit() {
      if (text) setRequest({ query: text, preview: false });
    },
  };
  const data = search.data;
  const emptyPreview = (preview || search.isPlaceholderData) && !data?.results.length && !data?.collections.length;
  const found = query && !emptyPreview ? data : undefined;
  const failed = !preview && search.isError;
  const busy = !failed && Boolean(query) && (!found || (search.isPlaceholderData && found.query !== query));
  return { field, found, busy, failed, search };
}
