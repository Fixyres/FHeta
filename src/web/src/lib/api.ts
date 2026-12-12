import { type Ban, setBan } from "@/lib/banned";
import { exchange, type Reply } from "@/lib/exchange";
import { tg } from "@/lib/telegram";
import type {
  BindRequest,
  Collection,
  CollectionDetail,
  CollectionEvent,
  CommentPage,
  CommentTarget,
  Comment,
  Descriptions,
  Developer,
  DeveloperProfile,
  Diff,
  HighlightedSource,
  InstallStatus,
  Me,
  MyBind,
  ModuleCard,
  ModuleDetail,
  Period,
  Platform,
  Rating,
  Revision,
  SearchResult,
  Sort,
  Stats,
  Thread,
  Vote,
} from "@/lib/types";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string | null;

  constructor(status: number, detail: string | null) {
    super(`${status} ${detail ?? ""}`.trim());
    this.status = status;
    this.detail = detail;
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;
type Options = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; query?: Query };

const calls = new Map<number, (reply: Reply | null) => void>();
let sequence = 0;
let worker = spawn();

function spawn() {
  try {
    const created = new Worker(new URL("./fetch.worker.ts", import.meta.url), { type: "module" });
    created.onmessage = ({ data }: MessageEvent<Reply & { id: number }>) => {
      calls.get(data.id)?.(data);
      calls.delete(data.id);
    };
    created.onerror = () => {
      worker = null;
      for (const call of calls.values()) call(null);
      calls.clear();
    };
    return created;
  } catch {
    return null;
  }
}

function offload(url: string, headers: Record<string, string>): Promise<Reply | null> {
  const current = worker;
  if (!current) return Promise.resolve(null);
  const id = ++sequence;
  return new Promise((resolve) => {
    calls.set(id, resolve);
    current.postMessage({ id, url, headers });
  });
}

async function request<T>(path: string, { method = "GET", body, query }: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json", Authorization: `tma ${tg.initData}` };
  const init: RequestInit = { method, headers };
  if (body instanceof Blob) {
    headers["Content-Type"] = body.type || "application/octet-stream";
    init.body = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) if (value !== null && value !== undefined) params.set(key, String(value));
  const url = `${import.meta.env.VITE_API_BASE}${path}${params.size ? `?${params}` : ""}`;
  const reply = (method === "GET" && (await offload(url, headers))) || (await exchange(url, init, Number(method === "GET" ? import.meta.env.VITE_READ_TIMEOUT : import.meta.env.VITE_WRITE_TIMEOUT)));
  if (!reply.status) throw new Error("network");
  if (reply.status >= 400) {
    const detail = (reply.body as { detail?: unknown } | null)?.detail;
    if (reply.status === 403 && (detail as { code?: string } | null)?.code === "banned") {
      const { reason, at } = detail as Ban;
      setBan({ reason, at });
      throw new ApiError(reply.status, "banned");
    }
    throw new ApiError(reply.status, typeof detail === "string" ? detail : null);
  }
  return reply.body as T;
}

const vote = (path: string, value: Vote | null) =>
  request<Rating>(path, value ? { method: "PUT", body: { vote: value } } : { method: "DELETE" });

export const api = {
  me: () => request<Me>("/me"),
  feed: (query: { sort: Sort; userbot: Platform; limit: number; offset: number }) => request<ModuleCard[]>("/modules", { query }),
  search: (query: { query: string; userbot: Platform; preview: boolean }) => request<SearchResult>("/search", { query }),
  module: (id: string) => request<ModuleDetail>(`/modules/${id}`),
  view: (id: string) => request<null>(`/modules/${id}/views`, { method: "POST" }),
  rating: (id: string) => request<Rating>(`/modules/${id}/rating`),
  rate: (id: string, value: Vote | null) => vote(`/modules/${id}/rating`, value),
  revisions: (id: string) => request<Revision[]>(`/modules/${id}/revisions`),
  source: (id: string, revision?: string) => request<HighlightedSource>(`/modules/${id}/source/highlighted`, { query: { revision } }),
  diff: (id: string, query: { to_revision?: string }) => request<Diff>(`/modules/${id}/diff`, { query }),
  comments: (target: CommentTarget, query: { limit: number; offset: number }) =>
    request<CommentPage>(`/${target.kind}s/${target.id}/comments`, { query }),
  comment: (target: CommentTarget, body: { body: string; parent_id: number | null }) =>
    request<Thread>(`/${target.kind}s/${target.id}/comments`, { method: "POST", body }),
  editComment: (id: number, body: string) => request<Comment>(`/comments/${id}`, { method: "PATCH", body: { body } }),
  deleteComment: (id: number) => request<null>(`/comments/${id}`, { method: "DELETE" }),
  rateComment: (id: number, value: Vote | null) => vote(`/comments/${id}/rating`, value),
  install: (body: { module_id: string; revision?: string } | { collection_id: string }) =>
    request<{ ids: number[] }>("/me/installs", { method: "POST", body }),
  uninstall: (module_id: string) =>
    request<{ ids: number[] }>("/me/installs", { method: "POST", body: { module_id, action: "uninstall" } }),
  installStatus: (id: number) => request<InstallStatus>(`/me/installs/${id}`),
  developer: () => request<Developer>("/me/developer"),
  stats: (days: Period) => request<Stats>(`/me/developer/stats?days=${days}`),
  profile: (repo: string) => request<DeveloperProfile>(`/developers/${repo.split("/").map(encodeURIComponent).join("/")}`),
  share: (body: { kind: "module" | "collection"; id: string; lang: string }) => request<{ id: string }>("/share", { method: "POST", body }),
  myBind: () => request<MyBind>("/me/bind"),
  bind: (repo: string) => request<BindRequest>("/me/bind", { method: "POST", body: { repo } }),
  unbind: () => request<null>("/me/bind", { method: "DELETE" }),
  collections: () => request<Collection[]>("/collections"),
  myCollections: (module?: string) => request<Collection[]>("/me/collections", { query: { module } }),
  collection: (id: string) => request<CollectionDetail>(`/collections/${id}`),
  collectionHistory: (id: string) => request<CollectionEvent[]>(`/collections/${id}/history`),
  createCollection: (body: { name: string; description: string; descriptions: Descriptions; public: boolean; modules: string[]; avatar: string | null }) =>
    request<CollectionDetail>("/collections", { method: "POST", body }),
  editCollection: (id: string, body: Partial<{ name: string; description: string; descriptions: Descriptions; public: boolean }>) =>
    request<CollectionDetail>(`/collections/${id}`, { method: "PATCH", body }),
  deleteCollection: (id: string) => request<null>(`/collections/${id}`, { method: "DELETE" }),
  collect: (id: string, module: string, add: boolean) =>
    request<null>(`/collections/${id}/modules/${module}`, { method: add ? "PUT" : "DELETE" }),
  rateCollection: (id: string, value: Vote | null) => vote(`/collections/${id}/rating`, value),
  setAvatar: (id: string, file: Blob) => request<CollectionDetail>(`/collections/${id}/avatar`, { method: "PUT", body: file }),
  removeAvatar: (id: string) => request<CollectionDetail>(`/collections/${id}/avatar`, { method: "DELETE" }),
};
