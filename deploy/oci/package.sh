#!/usr/bin/env bash
# DEPLOY-OCI-2 — produce a reproducible deployment tarball from TRACKED
# files only (git archive — never the working tree, so an accidental
# untracked/gitignored file, e.g. a stray .env or tools.txt.txt with a real
# key in it, can never leak in even if it sits right next to these files on
# disk). Two commits running back-to-back against the same git ref produce
# byte-identical output (git archive is deterministic for a given tree +
# gzip -n drops the mtime/filename gzip header fields that would otherwise
# make two gzip runs differ).
#
# Usage: ./deploy/oci/package.sh   (run from the repo root OR from here —
# it cd's to the repo root itself, same pattern as the other deploy/oci
# scripts using $BASH_SOURCE).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$REPO_ROOT"

OUT_NAME="tibyan-oci.tar.gz"
OUT="$REPO_ROOT/$OUT_NAME"
SHA_OUT="$OUT.sha256"

if ! command -v git >/dev/null 2>&1; then
  echo "package.sh: git not found." >&2
  exit 1
fi

if [ -n "$(git status --porcelain -- deploy apps packages lab tools pyproject.toml uv.lock package.json package-lock.json tsconfig.base.json 2>/dev/null)" ]; then
  echo "package.sh: WARNING: there are uncommitted changes under the packaged paths." >&2
  echo "package.sh: the tarball is built from HEAD (git archive), so uncommitted" >&2
  echo "package.sh: changes will NOT be included. Commit first if they should be." >&2
fi

echo "package.sh: building $OUT_NAME from 'git archive HEAD' (tracked files only) ..."
# apps/*/tests excluded: dev-only (never needed to build/run the images —
# every Dockerfile COPYs specific runtime subpaths, not a test suite), and
# at least one, apps/api/tests/test_adapters_llm_redaction.py, deliberately
# contains fake-but-key-shaped fixture strings (gsk_.../xai-... literals,
# by design, to test the redaction logic itself) that would otherwise trip
# the secret scan below as a false positive. Smaller tarball either way.
git archive --format=tar HEAD -- \
  deploy apps packages lab tools pyproject.toml uv.lock package.json \
  package-lock.json tsconfig.base.json \
  ':(exclude)apps/*/tests' ':(exclude)apps/*/tests/**' \
  | gzip -n -9 > "$OUT.partial"

# ---------------------------------------------------------------------
# Secret scan the TARBALL CONTENTS themselves (not just the source tree —
# this is the actual artifact that will be scp'd to the VM). Aborts and
# deletes the partial tarball on any hit. Patterns per task spec: gsk_
# (Groq), xai- (xAI/Grok), AIza (Google/Gemini), and PEM private key
# headers. A literal variable NAME (e.g. "XAI_API_KEY=") is fine — these
# patterns only match actual key-shaped values.
# ---------------------------------------------------------------------
echo "package.sh: scanning tarball contents for secret-shaped values ..."
SCAN_DIR="$(mktemp -d)"
trap 'rm -rf "$SCAN_DIR"' EXIT
tar -xzf "$OUT.partial" -C "$SCAN_DIR"

# B32 Part 0: a secret-NAMED file (e.g. the repo's own tools.txt.txt, which
# held real plaintext API keys before they moved to .env.local) must never
# ship even if something upstream of this script ever tracked it by
# mistake -- checked by filename here as defense-in-depth, independent of
# the key-SHAPE scan below.
SECRET_FILENAME_HITS="$(find "$SCAN_DIR" -type f \( -iname "tools.txt.txt" -o -iname "*.env" -o -iname "*.env.local" -o -iname "*credentials*" -o -iname "*secrets*" \) 2>/dev/null || true)"
if [ -n "$SECRET_FILENAME_HITS" ]; then
  echo "package.sh: ABORT — secret-named file(s) found in tracked tarball contents:" >&2
  echo "$SECRET_FILENAME_HITS" >&2
  rm -f "$OUT.partial"
  exit 1
fi

if grep -rnE "gsk_[A-Za-z0-9]{10,}|xai-[A-Za-z0-9]{10,}|AIza[0-9A-Za-z_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----" "$SCAN_DIR" 2>/dev/null; then
  echo "package.sh: ABORT — secret-shaped value found in tracked files above. Not writing $OUT_NAME." >&2
  rm -f "$OUT.partial"
  exit 1
fi
echo "package.sh: secret scan clean (0 findings)."

mv "$OUT.partial" "$OUT"
( cd "$REPO_ROOT" && sha256sum "$OUT_NAME" > "$SHA_OUT" )

echo "package.sh: wrote $OUT ($(du -h "$OUT" | cut -f1))"
echo "package.sh: checksum:"
cat "$SHA_OUT"
