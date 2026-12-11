import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

const merge = extendTailwindMerge({
  extend: {
    theme: {
      text: ["caption", "footnote", "meta", "subhead", "body", "input", "headline", "title", "large"],
      radius: ["xs", "sm", "md", "lg", "xl", "2xl", "3xl", "full"],
    },
  },
});

export const cn = (...values: ClassValue[]) => merge(clsx(values));
