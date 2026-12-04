-- 0008_public_api.sql — B9 support tables, additive only (no change to any
-- B1-B8 table). Two small tables this phase's real REST surface needs that
-- no earlier Analysis/Detailed Analysis *.txt draft specifies a schema for:
--
--   * ops.idempotency_keys: `POST /api/v1/audits` requires an
--     `Idempotency-Key` header (Analysis 3 §4.7.2's own literal request
--     shape), but no earlier migration gave that key anywhere to live. A
--     second request with the same key must return the SAME audit, not a
--     duplicate — this table is that ledger (doc/DECISIONS.md#D-ENG-B9-1).
--
--   * ops.api_tokens: Analysis 3 §4.7.2 states plainly that R1 itself is
--     anonymous ("مجهول مع حدود معدّل وإقرار التفويض... معرّفات المراجعة
--     UUID عشوائية") and that real auth (sessions for R3, API keys for R4)
--     is future work. This session's task explicitly asks for "list audits
--     scoped to the authenticated user", which has no R1 equivalent in the
--     literal spec. Rather than inventing a session/JWT scheme the analysis
--     never describes, this is the smallest possible placeholder: a bearer
--     token whose SHA-256 fingerprint (never the raw token, matching I7's
--     spirit even though this is ops/not evid) maps to `core.users.user_id`.
--     Flagged explicitly pending owner review in doc/ASSUMPTIONS.md — it
--     does not change R1's own anonymous default: a request with no
--     Authorization header still works exactly as §4.7.2 describes.

CREATE TABLE ops.idempotency_keys (
  key text PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits,
  created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE ops.api_tokens (
  token_fingerprint bytea PRIMARY KEY CHECK (octet_length(token_fingerprint) = 32),
  user_id uuid NOT NULL REFERENCES core.users,
  created_at timestamptz NOT NULL DEFAULT now());

-- Append-only, same anti-tamper trigger as every other ops/evid ledger-like
-- table (0004_functions_triggers.sql's ops.forbid_mutation, reused verbatim
-- — no UPDATE/DELETE path is ever legitimate for an idempotency ledger).
CREATE TRIGGER trg_no_mut_idem BEFORE UPDATE OR DELETE ON ops.idempotency_keys
  FOR EACH ROW EXECUTE FUNCTION ops.forbid_mutation();
CREATE TRIGGER trg_no_trunc_idem BEFORE TRUNCATE ON ops.idempotency_keys
  FOR EACH STATEMENT EXECUTE FUNCTION ops.forbid_mutation();

-- ===== tibyan_api grants this phase's real routes need (additive to 0006) =====
-- POST /audits: Idempotency-Key ledger read/write.
GRANT SELECT, INSERT ON ops.idempotency_keys TO tibyan_api;
-- Bearer-token placeholder lookup ("list my audits") — read-only; issuance
-- is a test/owner-only helper (tibyan.public_api.auth.issue_api_token),
-- never exposed over HTTP in this phase (doc/ASSUMPTIONS.md).
GRANT SELECT ON ops.api_tokens TO tibyan_api;
-- Rate limiting (§4.7.2 "حد المعدّل بتجميع ops.rate_events"): public_api
-- itself writes/counts this table directly, no worker involvement.
GRANT SELECT, INSERT ON ops.rate_events TO tibyan_api;
-- SSE (§4.7.4): catch-up read of the archive table the worker already
-- writes to and NOTIFYs from.
GRANT SELECT ON ops.audit_progress TO tibyan_api;
-- POST /audits/{id}/cancel: the only core.audits mutation public_api itself
-- performs (worker's own UPDATE grant, above, is unaffected/unchanged).
GRANT UPDATE (status, finished_at) ON core.audits TO tibyan_api;
