import "@fontsource-variable/inter/opsz.css";
import "@/app.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "@/App";
import { keepGlass } from "@/lib/glass";
import "@/lib/keyboard";
import { boot, inTelegram } from "@/lib/telegram";

const root = document.getElementById("root");

if (inTelegram && root) {
  boot();
  keepGlass();
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
