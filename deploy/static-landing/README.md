# Static landing page — deploy steps

This folder (`deploy/static-landing/`) is a plain, self-contained static
site: one `index.html` plus local images/PDFs under `assets/`. No
backend, no build step, no external resources (fonts/scripts/trackers) —
it works exactly as-is, offline, from any static host.

## Option A — Netlify Drop (no account required)

1. Open https://app.netlify.com/drop in a browser.
2. Drag the **`static-landing` folder itself** (not its contents one by
   one) onto the page.
3. Netlify uploads it and gives you a live URL immediately
   (`https://<random-name>.netlify.app`). Keep that tab open or create a
   free Netlify account afterward if you want the URL to persist/be
   renameable — a drop made while signed out can expire.

## Option B — GitHub Pages

1. Create a new GitHub repository (or use an existing one), e.g.
   `tibyan-landing`.
2. Copy everything inside `deploy/static-landing/` (the `index.html` and
   the `assets/` folder) into the repository's root — not the
   `deploy/static-landing/` wrapper folder itself.
3. Commit and push to the `main` branch.
4. In the repository's **Settings → Pages**, set **Source** to
   "Deploy from a branch", branch `main`, folder `/ (root)`, then save.
5. GitHub publishes it at `https://<your-username>.github.io/<repo-name>/`
   within a minute or two.

## Updating later

Re-running either option (drag the folder again, or push a new commit)
replaces the previous version. There is no server-side state to migrate.
