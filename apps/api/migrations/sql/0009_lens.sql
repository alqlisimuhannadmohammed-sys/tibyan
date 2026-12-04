-- 0009_lens.sql — B11 (عدسة تبيان / Tibyan Lens): the ONE evid.* table this
-- phase builds, `evid.lens_submissions`, for Analysis/Detailed Analysis
-- 6.txt §8.6.2's `POST /api/v1/lens/submissions`. Additive only (no change
-- to any B1-B10 table).
--
-- I11 is enforced structurally here, not by convention:
--   1. `evid.lens_submissions` has NO foreign key FROM `core.verdicts`,
--      `core.verdict_evidence`, `core.claims`, or `core.audit_entities` —
--      nothing in the judgment/evidence-coverage path can JOIN this table
--      even by accident, because there is no column anywhere pointing at it
--      the way `core.verdict_evidence.event_id` points at `evid.events`.
--   2. `tibyan.domain.*` (the pure gate/predicate layer) does not import
--      psycopg/SQL at all (`.importlinter`'s `domain-is-pure` contract) —
--      it has no way to read this table even if a future author wanted to.
--   3. `tibyan_api` gets INSERT+SELECT directly (below) — this is the only
--      evid.* table the public API writes to directly; every other evid.*
--      write still goes exclusively through the worker's ingest service
--      (0006_roles_and_grants.sql's own comment: "INSERT evid.* (ingest)").
--      That asymmetry is itself a visible marker that this table is not
--      part of the sealed-evidence/ledger pipeline (I9) B3 built — it is
--      deliberately NOT chained into `evid.ledger`/`evid.chain_heads`,
--      and deliberately NOT subject to `evid.seal_evidence()`.
--   4. Still append-only (same `ops.forbid_mutation` trigger every other
--      evid.*/ops.* ledger-like table uses) — "دليل مستخدم" is still real,
--      recorded evidence, just structurally outside the judgment path.
--
-- `audit_id` is nullable and OPTIONAL (Analysis 6.txt §8.6.1's own
-- `lens_submission_id` is a request-time *hint* the extension may pass when
-- starting a full audit — linking happens by the caller citing this row's
-- id back when creating the audit, never the reverse; `core.audits` gains
-- no new column in this migration, so there is no path from a verdict back
-- to this table at all, which is the structural isolation Analysis 3 §4.5.4
-- names: "قرينة لا تقرأ منها عند حساب الحقائق للبوابة، وتُعرض بجانب الحكم
-- فقط").

CREATE TABLE evid.lens_submissions (
  submission_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  -- Set only if/when the extension later starts a full audit citing this
  -- submission; NEVER consumed by any gate/evidence-coverage query. No FK
  -- constraint to core.audits on purpose: a dangling/absent link is exactly
  -- as valid as a present one (this row is evidence about the browser, not
  -- about any specific audit).
  audit_id uuid,
  origin text NOT NULL,                                -- scheme + host + optional port, no path (§8.6.2)
  policy_url text,                                      -- no query string / fragment (stripped by the API)
  observed_domains text[] NOT NULL DEFAULT '{}',        -- eTLD+1 list, THIS PAGE ONLY — never browsing history
  client_version text NOT NULL,
  client_flags jsonb NOT NULL DEFAULT '{}',              -- {incognito, blockers_detected, truncated}
  consent_ack_version text NOT NULL,
  install_token_fp bytea NOT NULL CHECK (octet_length(install_token_fp) = 32),  -- SHA-256 of X-Install-Token, never the raw token (I7's spirit)
  received_at timestamptz NOT NULL DEFAULT now(),
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32));

CREATE INDEX ON evid.lens_submissions (install_token_fp, received_at);

-- Append-only — same double defense (trigger + REVOKE) as every other
-- evid.*/ops.* ledger-like table, but note this one is NOT in the
-- FOREACH list in 0006_roles_and_grants.sql (that list predates B11); the
-- REVOKE below is this migration's own responsibility.
CREATE TRIGGER trg_no_mut_lens BEFORE UPDATE OR DELETE ON evid.lens_submissions
  FOR EACH ROW EXECUTE FUNCTION ops.forbid_mutation();
CREATE TRIGGER trg_no_trunc_lens BEFORE TRUNCATE ON evid.lens_submissions
  FOR EACH STATEMENT EXECUTE FUNCTION ops.forbid_mutation();

-- ===== Grants =====
-- The one evid.* table tibyan_api may INSERT into directly (see note 3
-- above) — still no UPDATE/DELETE/TRUNCATE for anyone (belt-and-braces,
-- matching 0006's own pattern for every other evid.* table).
GRANT SELECT, INSERT ON evid.lens_submissions TO tibyan_api;
REVOKE UPDATE, DELETE, TRUNCATE ON evid.lens_submissions FROM tibyan_api, tibyan_worker, tibyan_readonly, PUBLIC;
-- tibyan_worker/readonly get read access too (future R3 "من جلسة واحدة"
-- display work, Analysis 6.txt §8.10) but never write access.
GRANT SELECT ON evid.lens_submissions TO tibyan_worker, tibyan_readonly;
