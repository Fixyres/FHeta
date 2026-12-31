import type { Platform } from "@/lib/types";

export const platformNames: Record<Platform, string> = {
  heroku: "Heroku",
  hikka: "Hikka",
  ataraxia: "Ataraxia Rise",
  ethene: "Ataraxia Ethene",
  mcub: "MCUB",
  hotaru: "Hotaru",
};

export const exclusive = (platform: Platform) => platform !== "heroku" && platform !== "hikka";
