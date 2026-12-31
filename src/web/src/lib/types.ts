import type { Lang } from "@/i18n/define";

export type Platform = "heroku" | "ataraxia" | "ethene" | "hikka" | "mcub" | "hotaru";
export type Vote = "like" | "dislike";
export type Sort = "popular" | "new" | "updated";

export type Kind = "modules" | "all" | "collections";
export type Localized = Record<string, string>;

type Person = { name: string | null; username: string | null; photo: string | null; banned: boolean; admin?: boolean; key?: string | null };

export type Me = {
  name: string;
  username: string | null;
  photo: string | null;
  lang: "ua" | "ru" | "en" | "de" | "fr" | "jp" | "uz" | "kz" | null;
  platforms: Platform[];
  connected: boolean;
  legacy?: boolean;
  installs: boolean;
  admin: boolean;
  bot: string;
  repo: string | null;
  userbot: { prefix: string; bot: string | null } | null;
  installed: string[];
  outdated: string[];
  revisions: Record<string, string>;
};

type Command = { name: string; inline: boolean; kind?: "guest" | "bot" | null; description: Localized };

type Coauthor = { username: string; kind: "user" | "channel"; name: string | null; photo: string | null; repo: string | null };

export type ModuleCard = {
  id: string;
  name: string;
  author: string | null;
  owner: (Person & { repo: string }) | null;
  coauthors: Coauthor[];
  version: string | null;
  description: Localized;
  commands: Command[];
  placeholders: { name: string; description: string | null }[];
  icon: string | null;
  banner: string | null;
  banner_size: [number, number] | null;
  platform: Platform;
  official: boolean;
  likes: number;
  dislikes: number;
  install_url: string;
};

export type ModuleDetail = ModuleCard & { repo: string; path: string; revision: string; updated_at: string };

export type Rating = { likes: number; dislikes: number; my_vote: Vote | null };

export type Revision = { revision: string; created_at: string; has_diff: boolean };

export type HighlightedSource = Omit<Revision, "has_diff"> & { lines: string[] };

type DiffLine = { kind: "context" | "added" | "removed"; old: number | null; new: number | null; html: string };

export type Diff = { from_revision: string; to_revision: string; hunks: { header: string; lines: DiffLine[] }[] };

export type Comment = {
  id: number;
  parent_id: number | null;
  root_id: number | null;
  body: string;
  deleted: boolean;
  likes: number;
  dislikes: number;
  my_vote: Vote | null;
  mine: boolean;
  author: (Person & { repo: string | null }) | null;
  created_at: string;
  edited_at: string | null;
};

export type Thread = Comment & { replies: Comment[] };

export type CommentPage = { total: number; more: boolean; items: Thread[] };

export type CommentTarget = { kind: "module" | "collection"; id: string };

export type Descriptions = Partial<Record<Lang, string>>;

export type Collection = {
  id: string;
  name: string;
  description: string;
  descriptions: Descriptions;
  public: boolean;
  likes: number;
  dislikes: number;
  my_vote: Vote | null;
  has: boolean;
  mine: boolean;
  size: number;
  avatar: string | null;
  owner: Person & { repo: string | null };
  updated_at: string;
  installs?: number;
};

export type CollectionDetail = Collection & { modules: ModuleCard[] };

export type CollectionEvent = {
  id: number;
  kind: "created" | "renamed" | "described" | "avatar_set" | "avatar_removed" | "public" | "private" | "module_added" | "module_removed";
  module_id: string | null;
  detail: string | null;
  at: string;
};

export type DeveloperProfile = Person & { key: string; admin: boolean; repo: string | null; modules: ModuleCard[]; collections: Collection[] };

type FoundCollection = Collection & { modules: { id: string; name: string; author: string | null }[] };

export type SearchResult = {
  query: string;
  mode: "author" | "semantic" | "text";
  collections: FoundCollection[];
  results: ModuleCard[];
};

export type InstallStatus = { id: number; module_id: string; action: "install" | "uninstall"; status: "queued" | "sent" | "installed" | "removed" | "failed"; detail: string | null };

export type Voter = { name: string | null; username: string | null; photo: string | null; key: string; repo: string | null };

type Review = {
  id: number;
  path: string;
  name: string | null;
  author: string | null;
  kind: "new" | "update" | "remove";
  status: "pending" | "deciding" | "accepted" | "rejected";
  reason: string | null;
  created_at: string;
  decided_at: string | null;
  signed: boolean;
  needed: number;
  blocking: number;
  accepts: number;
  rejects: number;
  decided_by: Voter | null;
  votes: { admin: Voter; verdict: "accept" | "reject"; reason: string | null; at: string }[];
};

export type Developer = {
  repo: string | null;
  modules: (ModuleCard & { installs: number })[];
  reviews: Review[];
};

export type Metric = "installs" | "views" | "likes" | "dislikes" | "comments";

export type Period = "7" | "30" | "90" | "365";

type Bucket = Record<Metric, number> & { day: string };

export type Stats = { unit: "day" | "week" | "month"; current: Bucket[] };

type BindStatus = "shared" | "unlinked" | "pending" | "approved" | "rejected" | "cancelled" | "replaced" | "revoked";

export type BindRequest = {
  id: number;
  repo: string;
  url: string;
  status: BindStatus;
  created_at: string;
  decided_at: string | null;
  ended_at: string | null;
  reason?: string | null;
  judge?: Voter | null;
};

export type RepoMember = { id: number; repo: string; owned: boolean; uid: string; name: string | null; username: string | null; photo: string | null };

export type MyBind = { team?: RepoMember[]; binding: BindRequest | null; pending: BindRequest | null; latest: BindRequest | null };

export type Who = { id: number; name: string | null; username: string | null; photo: string | null };

type Member = Who & { key: string | null; fingerprint: string | null; key_at: string | null };

export type Summary = {
  modules: number;
  banned: number;
  repos: number;
  votes: number;
  comments: number;
  collections: number;
  team: Member[];
};

type LogAction =
  | "review_new"
  | "remove_new"
  | "review_signed"
  | "review_voted_reject"
  | "review_accepted"
  | "review_rejected"
  | "remove_accepted"
  | "remove_rejected"
  | "review_dropped"
  | "module_queued"
  | "module_deleted"
  | "own_module_deleted"
  | "own_repo_unlinked"
  | "collection_deleted"
  | "comment_deleted"
  | "user_banned"
  | "user_unbanned"
  | "repo_added"
  | "repo_disabled"
  | "repo_unlinked"
  | "bind_new"
  | "bind_approved"
  | "bind_rejected"
  | "key_registered"
  | "key_revoked"
  | "revisions_signed";

type Brief = Who;

export type LogEntry = {
  id: number;
  at: string;
  action: LogAction;
  target: string | null;
  details: {
    coauthor?: boolean;
    bind?: number;
    review?: number;
    module?: string | null;
    collection?: string | null;
    repo?: string;
    reason?: string | null;
    user?: Brief | null;
    owner?: Brief | null;
    purge?: boolean;
    fingerprint?: string;
    body?: string;
  };
  actor: Who | null;
};

type Verdict = "accept" | "reject";

export type AdminReview = Pick<ModuleCard, "owner" | "coauthors"> & {
  id: number;
  kind: "new" | "update" | "remove";
  status: Review["status"];
  module_id: string;
  repo: string;
  path: string;
  name: string | null;
  author: string | null;
  sha256: string;
  url: string;
  official: boolean;
  reason: string | null;
  current: string | null;
  created_at: string;
  decided_at: string | null;
  decided_by: Who | null;
  signed: boolean;
  needed: number;
  blocking: number;
  accepts: number;
  rejects: number;
  votes: { admin: Who; verdict: Verdict; reason: string | null; at: string }[];
  mine: Verdict | null;
  own: boolean;
};

export type ReviewDiff =
  | { available: false; name: string }
  | ({ available: true; name: string } & ({ from_revision: string; to_revision: string; hunks: Diff["hunks"] } | { revision: string; lines: string[] }));

export type Account = Who & { banned: boolean; banned_at: string | null; ban_reason: string | null; banned_by?: Who | null };

export type AdminBind = BindRequest & {
  reason: string | null;
  own: boolean;
  decided_by: { id: number; name: string | null; username: string | null; photo: string | null } | null;
  user: Account;
  binding: BindRequest | null;
  target: { repo: string; url: string; owner: (Account & { bind_id: number; since: string | null }) | null; rivals: { id: number; repo: string; status: BindStatus; created_at: string; user: Account }[] };
};

export type UserInfo = (Account & { known: true; key: string; comments: number; collections: number; votes: number; repo: string | null; admin: boolean }) | { id: number; known: false; banned: false };

export type AdminRepo = { name: string; enabled: boolean; official: boolean; branch: string | null; files: number | null; crawled_at: string | null; modules: number; bound: boolean };

