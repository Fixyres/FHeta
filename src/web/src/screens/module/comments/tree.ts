import type { Comment, Thread } from "@/lib/types";

export type Node = { comment: Comment; children: Node[]; live: number };

export function build(thread: Thread): Node {
  const nodes = new Map<number, Node>([[thread.id, { comment: thread, children: [], live: 0 }]]);
  for (const reply of thread.replies) nodes.set(reply.id, { comment: reply, children: [], live: 0 });
  const root = nodes.get(thread.id) as Node;
  for (const reply of thread.replies) {
    const node = nodes.get(reply.id) as Node;
    const parent = (reply.parent_id !== null && nodes.get(reply.parent_id)) || root;
    parent.children.push(node);
  }
  const count = (node: Node): number => {
    node.live = node.children.reduce((sum, child) => sum + count(child) + (child.comment.deleted ? 0 : 1), 0);
    return node.live;
  };
  count(root);
  return root;
}

export function prune(thread: Thread): Thread | null {
  const kept = new Set<number>();
  for (const reply of [...thread.replies].reverse()) {
    if (!reply.deleted || kept.has(reply.id)) {
      kept.add(reply.id);
      if (reply.parent_id !== null) kept.add(reply.parent_id);
    }
  }
  const replies = thread.replies.filter((reply) => kept.has(reply.id));
  if (thread.deleted && !replies.length) return null;
  return { ...thread, replies };
}

export function ancestors(thread: Thread, id: number): number[] {
  const parents = new Map(thread.replies.map((reply) => [reply.id, reply.parent_id]));
  const chain: number[] = [];
  let current = parents.get(id) ?? null;
  while (current !== null && current !== undefined) {
    chain.push(current);
    current = parents.get(current) ?? null;
  }
  return chain;
}
