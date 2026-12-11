import type { Rating, Vote } from "@/lib/types";

export function cast(rating: Rating, vote: Vote): Rating {
  const next = { ...rating, my_vote: rating.my_vote === vote ? null : vote };
  if (rating.my_vote === "like") next.likes -= 1;
  if (rating.my_vote === "dislike") next.dislikes -= 1;
  if (next.my_vote === "like") next.likes += 1;
  if (next.my_vote === "dislike") next.dislikes += 1;
  return next;
}
