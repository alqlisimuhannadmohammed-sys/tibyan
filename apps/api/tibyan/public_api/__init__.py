"""`public_api` — REST + SSE under `/api/v1` (FastAPI), B9's full surface
(Analysis 3 §4.7). Replaces B8's two-route `http.server` skeleton.

`tibyan.public_api` never imports `tibyan.ingest` (enforced by
import-linter's `public-api-no-ingest` contract) — every write here goes
through `tibyan.worker.{orchestrator,pipeline}`'s existing real entry
points, never through the evidence-ingest path directly.
"""
