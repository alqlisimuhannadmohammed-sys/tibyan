import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// B10: real jsdom test environment + a setup file that polyfills
// `EventSource` for jsdom (which has no native SSE client — Node/browsers
// do; the production bundle never uses this polyfill, only `vitest run`).
export default defineConfig({
  plugins: [react()],
  // Local-run prototype (hackathon, 100% local — LOCAL_RUN.md): the real API
  // runs separately on :8000 (`python -m tibyan`, dev mode, no docker). The
  // app itself never reads a base-URL env var (`src/App.tsx`'s `apiBaseUrl`
  // defaults to "" — same-origin relative requests, the production shape),
  // so this proxy is what makes "" resolve to the real local API in dev.
  server: {
    port: 3000,
    // Fail loudly instead of silently moving to another port when 3000 is
    // taken (e.g. a stale dev server from a previous run) — a silent port
    // fallback would make scripts/verify-local.sh's "GET localhost:3000"
    // checks pass against the WRONG process, same "no silent fallback"
    // principle CLAUDE.md applies elsewhere. scripts/start-local.sh frees
    // the port first (kills its own tracked previous PID) before this runs.
    strictPort: true,
    host: true,
    // STABILIZE: a real bug found live this session — this dev server's
    // own file watcher (chokidar) was found holding real Windows file
    // handles open inside `dist-build-tmp`/`dist-old-build` the moment
    // deploy/stable/start.ps1's production build created them, which is
    // exactly what made its own `Rename-Item` swap fail with "Access
    // denied" and `dist/` disappear entirely. This dev server has no
    // business watching either directory in the first place (they are
    // THIS project's own throwaway build-swap scratch space, never
    // source files) — excluded here so this can never recur even if a
    // dev server is ever run alongside a production build on this box.
    watch: {
      ignored: ["**/dist-build-tmp/**", "**/dist-old-build/**", "**/dist/**"],
    },
    proxy: {
      "/api": {
        // B32a Part C: overridable so a standalone Playwright proof run
        // (its own ephemeral process stack, a different port each run —
        // this machine may already have another real dev stack using
        // :8000) can point this same dev server at its own real API
        // instead. Unset, this is unchanged: :8000, the documented
        // LOCAL_RUN.md target.
        target: process.env["TIBYAN_API_PROXY_TARGET"] ?? "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
  // DEPLOY-STABLE: `vite preview` serves the real production build
  // (`npm run build`'s `dist/`) instead of the dev server — the same
  // `/api` proxy as `server` above (SSE included: vite's proxy streams,
  // it does not buffer the whole response first), on its own port so it
  // never collides with a `server`/dev-mode instance running at the same
  // time on this machine.
  preview: {
    port: 8080,
    strictPort: true,
    host: true,
    proxy: {
      "/api": {
        target: process.env["TIBYAN_API_PROXY_TARGET"] ?? "http://localhost:8000",
        changeOrigin: true,
      },
      "/healthz": {
        target: process.env["TIBYAN_API_PROXY_TARGET"] ?? "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    css: false,
    // Required for @testing-library/react's automatic `afterEach(cleanup)`
    // registration — without it, the DOM from one test in a file leaks
    // into the next (duplicate elements, false-positive `getByLabelText`
    // "multiple matches" failures observed without this).
    globals: true,
  },
});
