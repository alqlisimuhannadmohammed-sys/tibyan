#!/usr/bin/env node
/**
 * Vite has no built-in "copy this one file into dist/" step without an
 * extra plugin dependency, and the project's own icon-less, single-file
 * manifest does not warrant adding one. `npm run build` (vite build + this
 * script) leaves `dist/` as a directory "Load Unpacked" (AC-8.1) can point
 * at directly: `manifest.json` alongside the real built `background.js`/
 * `detect.js`/`sidepanel.html`/`sidepanel.js`.
 */
import { copyFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(__dirname, "..");

copyFileSync(resolve(ROOT, "manifest.json"), resolve(ROOT, "dist", "manifest.json"));
