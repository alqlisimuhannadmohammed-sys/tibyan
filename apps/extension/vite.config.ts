import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// B11: real MV3 multi-entry build (service worker + read-only content
// script + the React side panel) — replaces B1's single-entry stub.
// `content/detect.ts` is injected via `chrome.scripting.executeScript`
// (EXT-01), never declared as a persistent `content_scripts` entry in
// `manifest.json` (X7 "قراءة فقط... عند نقر المستخدم").
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      input: {
        background: "src/background.ts",
        detect: "src/content/detect.ts",
        sidepanel: "sidepanel.html",
      },
      output: {
        // `background.js`/`detect.js` are referenced by FIXED name from
        // `manifest.json` (`background.service_worker`) and
        // `adapters/chromeTabs.ts` (`files: ["detect.js"]`) — a hashed
        // filename would silently break "Load Unpacked" (AC-8.1), so every
        // entry/chunk gets a stable, predictable name instead.
        entryFileNames: "[name].js",
        chunkFileNames: "chunks/[name].js",
        assetFileNames: "assets/[name][extname]",
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    css: false,
    globals: true,
  },
});
