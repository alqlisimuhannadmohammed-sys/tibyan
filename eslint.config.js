// Flat ESLint config shared across apps/web, apps/extension, packages/schemas.
// @ts-check
import js from "@eslint/js";
import tseslint from "typescript-eslint";
import globals from "globals";

export default tseslint.config(
  {
    ignores: [
      "**/dist/**",
      "**/build/**",
      "**/node_modules/**",
      "**/.venv/**",
      "**/__pycache__/**",
      "packages/schemas/src/generated/**",
      "references/**",
      // Visual design reference only (doc/phases/WEB-UI-REDESIGN-PLAN.md) —
      // a verbatim external mockup kept at the repo root for the web
      // redesign to compare against, never imported/built/shipped by any
      // workspace. Not real source, so it is exempt from lint/format
      // discipline the same way references/** already is.
      "tibyan.tsx",
      ".claude/**",
      // Session-local scratch (`.local-run/`, never committed/shipped) and
      // the project-local Playwright browser cache (`D-ENG-B37-2`,
      // bundled third-party Chromium assets, also never committed) — real
      // source never lives in either, so lint has no business walking them.
      ".local-run/**",
      ".playwright-browsers/**",
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    rules: {
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
  {
    // Plain-JS Node CLI scripts (build helpers, manual verification scripts
    // run with `node foo.mjs`, never bundled/shipped) — unlike `.ts` source,
    // these are not type-checked, so ESLint's own `no-undef` is the only
    // thing that catches a typo'd global; it needs the real Node (+
    // `chrome`, for scripts that drive the extension via CDP) globals to do
    // that instead of flagging every one of them as undefined.
    files: ["**/scripts/**/*.mjs"],
    languageOptions: {
      globals: { ...globals.node, chrome: "readonly" },
    },
  },
);
