#!/usr/bin/env node
// تبيان — DEPLOY-2 Step 2: a tiny same-origin reverse proxy (pure Node core
// modules, no new dependency to install under a 20-minute timebox).
//
// Single public origin: "/"  -> apps/web/dist (the real `vite build` output,
//                                 NOT the dev server)
//                       "/api", "/healthz", "/readyz" -> http://127.0.0.1:8000
//                                 (the real FastAPI, started by
//                                 scripts/start-local.sh)
// Nothing else is exposed here: agent_api (8100) and Postgres (5433) are
// never reachable through this proxy, only through this machine's own
// loopback — the cloudflared tunnel below only ever points at THIS port.
//
// Why this instead of Caddy: Caddy is not installed on this box and no
// package manager (choco/scoop) was invoked to install one under the
// timebox; Node + npm are already present and this needs zero npm installs.

import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.resolve(__dirname, "..", "apps", "web", "dist");
const API_TARGET = { host: "127.0.0.1", port: 8000 };
const LISTEN_PORT = Number(process.env.TUNNEL_PROXY_PORT || 8787);

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".json": "application/json; charset=utf-8",
  ".ico": "image/x-icon",
  ".png": "image/png",
  ".woff2": "font/woff2",
};

function serveStatic(req, res) {
  let urlPath = decodeURIComponent(req.url.split("?")[0]);
  if (urlPath === "/") urlPath = "/index.html";
  let filePath = path.join(DIST_DIR, urlPath);
  // SPA fallback: never serve outside dist, and unknown paths -> index.html
  if (!filePath.startsWith(DIST_DIR)) {
    filePath = path.join(DIST_DIR, "index.html");
  }
  fs.readFile(filePath, (err, data) => {
    if (err) {
      // client-side router paths (e.g. /audits/123) -> index.html
      fs.readFile(path.join(DIST_DIR, "index.html"), (err2, data2) => {
        if (err2) {
          res.writeHead(404);
          res.end("not found");
          return;
        }
        res.writeHead(200, { "Content-Type": MIME[".html"] });
        res.end(data2);
      });
      return;
    }
    const ext = path.extname(filePath);
    res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
    res.end(data);
  });
}

function proxyApi(req, res) {
  const upstreamPath = req.url; // keep "/api/..." as-is; API mounts at /api
  const proxyReq = http.request(
    {
      host: API_TARGET.host,
      port: API_TARGET.port,
      path: upstreamPath,
      method: req.method,
      headers: { ...req.headers, host: `${API_TARGET.host}:${API_TARGET.port}` },
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res, { end: true });
    },
  );
  proxyReq.on("error", (e) => {
    res.writeHead(502, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ error: "upstream_unreachable", detail: String(e.message || e) }));
  });
  req.pipe(proxyReq, { end: true });
}

const server = http.createServer((req, res) => {
  const p = req.url.split("?")[0];
  if (p.startsWith("/api") || p === "/healthz" || p === "/readyz") {
    proxyApi(req, res);
  } else {
    serveStatic(req, res);
  }
});

server.listen(LISTEN_PORT, "127.0.0.1", () => {
  console.log(`tunnel-proxy: listening on http://127.0.0.1:${LISTEN_PORT} (/ -> dist, /api -> :8000)`);
});
