import { type Ban, setBan } from "@/lib/banned";
import { exchange, type Reply } from "@/lib/exchange";
import { tg } from "@/lib/telegram";
import type {
  Account,
  AdminBind,
  AdminRepo,
  AdminReview,
  BindRequest,
  Collection,
  CollectionDetail,
  CollectionEvent,
  CommentPage,
  CommentTarget,
  Comment,
  Developer,
  DeveloperProfile,
  Diff,
  HighlightedSource,
  InstallStatus,
  LogEntry,
  Me,
  MyBind,
  ModuleCard,
  ModuleDetail,
  Period,
  Rating,
  ReviewDiff,
  Revision,
  SearchResult,
  Sort,
  Stats,
  Summary,
  Thread,
  UserInfo,
  Vote,
} from "@/lib/types";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string | null;
  readonly retryAt: number | null;

  constructor(status: number, detail: string | null, retryAfter?: number) {
    super(`${status} ${detail ?? ""}`.trim());
    this.status = status;
    this.detail = detail;
    this.retryAt = retryAfter ? Date.now() + retryAfter * 1000 : null;
  }
}

type Query = Record<string, string | number | boolean | string[] | null | undefined>;
type Options = { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; query?: Query };
type CollectionBody = Pick<Collection, "name" | "description" | "descriptions" | "public" | "avatar"> & { modules: string[] };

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

function takeEarly(url: string): Promise<Reply | null> | null {
  const early = window.__early;
  const reply = early?.[url];
  if (!reply) return null;
  delete early[url];
  return reply;
}

async function request<T>(path: string, { method = "GET", body, query }: Options = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json", Authorization: `tma ${tg.initData}` };
  const init: RequestInit = { method, headers };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) for (const item of [value ?? []].flat()) params.append(key, String(item));
  const url = `${import.meta.env.VITE_API_BASE}${path}${params.size ? `?${params}` : ""}`;
  const reply = (method === "GET" && ((await takeEarly(url)) || (await offload(url, headers)))) || (await exchange(url, init, Number(method === "GET" ? import.meta.env.VITE_READ_TIMEOUT : import.meta.env.VITE_WRITE_TIMEOUT)));
  if (!reply.status) throw new Error("network");
  if (reply.status >= 400) {
    const detail = (reply.body as { detail?: unknown } | null)?.detail;
    if (reply.status === 403 && (detail as { code?: string } | null)?.code === "banned") {
      const { reason, at } = detail as Ban;
      setBan({ reason, at });
      throw new ApiError(reply.status, "banned");
    }
    throw new ApiError(reply.status, typeof detail === "string" ? detail : null, reply.retryAfter);
  }
  return reply.body as T;
}

const repoPath = (repo: string) => repo.split("/").map(encodeURIComponent).join("/");

const vote = (path: string, value: Vote | null) =>
  request<Rating>(path, value ? { method: "PUT", body: { vote: value } } : { method: "DELETE" });

export const api = {
  me: () => request<Me>("/me"),
  feed: ({ platforms, ...query }: { sort: Sort; platforms: string; limit: number; offset: number }) =>
    request<ModuleCard[]>("/modules", { query: { ...query, userbot: platforms.split(",") } }),
  search: ({ platforms, ...query }: { query: string; platforms: string; preview: boolean }) =>
    request<SearchResult>("/search", { query: { ...query, userbot: platforms.split(",") } }),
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
  developer: (repo: string) => request<Developer>("/me/developer", { query: { repo } }),
  stats: (repo: string, days: Period) => request<Stats>("/me/developer/stats", { query: { repo, days } }),
  profile: (repo: string) => request<DeveloperProfile>(`/developers/${repoPath(repo)}`),
  person: (key: string) => request<DeveloperProfile>(`/people/${key}`),
  share: (body: { kind: "module" | "collection"; id: string; lang: string }) => request<{ id: string }>("/share", { method: "POST", body }),
  removeMember: (id: number) => request<null>(`/me/bind/team/${id}`, { method: "DELETE" }),
  myBind: () => request<MyBind>("/me/bind"),
  bind: (repo: string) => request<BindRequest>("/me/bind", { method: "POST", body: { repo } }),
  unbind: () => request<null>("/me/bind", { method: "DELETE" }),
  collections: () => request<Collection[]>("/collections"),
  myCollections: (module?: string) => request<Collection[]>("/me/collections", { query: { module } }),
  collection: (id: string) => request<CollectionDetail>(`/collections/${id}`),
  collectionHistory: (id: string) => request<CollectionEvent[]>(`/collections/${id}/history`),
  createCollection: (body: CollectionBody) =>
    request<CollectionDetail>("/collections", { method: "POST", body }),
  editCollection: (id: string, body: Partial<CollectionBody>) =>
    request<CollectionDetail>(`/collections/${id}`, { method: "PATCH", body }),
  deleteCollection: (id: string) => request<null>(`/collections/${id}`, { method: "DELETE" }),
  collect: (id: string, module: string, add: boolean) =>
    request<null>(`/collections/${id}/modules/${module}`, { method: add ? "PUT" : "DELETE" }),
  rateCollection: (id: string, value: Vote | null) => vote(`/collections/${id}/rating`, value),
  dropModule: (id: string) => request<null>(`/me/developer/modules/${id}`, { method: "DELETE" }),
  dropRepo: () => request<null>("/me/developer/repo", { method: "DELETE" }),
};

export const admin = {
  summary: () => request<Summary>("/admin/summary"),
  log: (query: { before?: number; actor?: number; limit: number }) => request<LogEntry[]>("/admin/log", { query }),
  reviews: (state: "pending" | "decided") => request<AdminReview[]>("/admin/reviews", { query: { state, limit: 50 } }),
  review: (id: number) => request<AdminReview>(`/admin/reviews/${id}`),
  diff: (id: number) => request<ReviewDiff>(`/admin/reviews/${id}/diff`),
  download: (id: number) => request<{ ticket: string }>(`/admin/reviews/${id}/download`, { method: "POST" }),
  signRequest: (id: number) => request<null>(`/admin/reviews/${id}/sign-request`, { method: "POST" }),
  decide: (id: number, body: { accept: boolean; reason?: string }) => request<AdminReview>(`/admin/reviews/${id}/decision`, { method: "POST", body }),
  revokeKey: () => request<null>("/admin/key", { method: "DELETE" }),
  binds: (state: "pending" | "decided") => request<AdminBind[]>("/admin/binds", { query: { state } }),
  decideBind: (id: number, body: { approve: boolean | "coauthor"; owner_id?: number; reason?: string }) => request<AdminBind>(`/admin/binds/${id}`, { method: "POST", body }),
  user: (query: string) => request<UserInfo>("/admin/users", { query: { query } }),
  bans: () => request<Account[]>("/admin/bans", { query: { limit: 100 } }),
  ban: (id: number, body: { reason?: string; purge: boolean }) => request<UserInfo>(`/admin/users/${id}/ban`, { method: "PUT", body }),
  unban: (id: number) => request<UserInfo>(`/admin/users/${id}/ban`, { method: "DELETE" }),
  repos: () => request<AdminRepo[]>("/admin/repos"),
  addRepo: (repo: string) => request<null>("/admin/repos", { method: "POST", body: { repo } }),
  disableRepo: (repo: string) => request<null>(`/admin/repos/${repoPath(repo)}`, { method: "DELETE" }),
  unlinkRepo: (repo: string) => request<null>(`/admin/repos/${repoPath(repo)}/binding`, { method: "DELETE" }),
  deleteModule: (id: string) => request<null>(`/admin/modules/${id}`, { method: "DELETE" }),
  deleteCollection: (id: string) => request<null>(`/admin/collections/${id}`, { method: "DELETE" }),
};
