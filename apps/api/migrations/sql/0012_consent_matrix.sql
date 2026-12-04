-- 0012_consent_matrix.sql — CON-04/CON-06 (B22): the two `core.*` tables
-- `tibyan.worker.stages._compute_and_insert_consent_matrix` (called from
-- `run_build_graph`, same placement as EVD-07 coverage/REG-01..03
-- regulatory relevance) writes real rows into, from
-- `tibyan.domain.consent_matrix.build_consent_matrix`/
-- `check_reject_persistence` (pure functions, no I/O).
--
-- Both tables are derived facts (like `core.coverage`/`core.event_analysis`
-- /`core.identifier_findings`) — NOT append-only evidence (no row_hash,
-- not chained into `evid.ledger`), freely upsertable by a re-run of
-- `build_graph` via their own UNIQUE constraint, matching `core.coverage`'s
-- own `ON CONFLICT ... DO NOTHING` pattern.

CREATE TABLE core.consent_matrix_cells (       -- CON-06
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits,
  claim_id uuid NOT NULL REFERENCES core.claims,
  row_key text NOT NULL,                       -- target_etld1:event_type:sorted(identifier_classes)
  consent_state ref.consent_state NOT NULL,
  cell_state text NOT NULL CHECK (cell_state IN (
      'observed', 'not_observed', 'not_tested', 'invalid_session', 'out_of_claim_scope')),
  observed_sessions int NOT NULL DEFAULT 0,
  valid_sessions int NOT NULL DEFAULT 0,
  invalid_reasons text[] NOT NULL DEFAULT '{}' CHECK (invalid_reasons <@
      ARRAY['bot_wall', 'decision_unconfirmed']::text[]),
  detail jsonb NOT NULL DEFAULT '{}',
  ruleset_version text NOT NULL,
  CONSTRAINT consent_matrix_counts CHECK ((observed_sessions >= 0 AND valid_sessions >= 0
      AND observed_sessions <= valid_sessions) IS TRUE),
  UNIQUE (audit_id, claim_id, row_key, consent_state));
CREATE INDEX ON core.consent_matrix_cells (audit_id, claim_id);

CREATE TABLE core.consent_persistence_checks ( -- CON-04
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits,
  claim_id uuid NOT NULL REFERENCES core.claims,
  row_key text NOT NULL,
  outcome text NOT NULL CHECK (outcome IN ('honored', 'recurred', 'cannot_determine')),
  reason text NOT NULL,
  ruleset_version text NOT NULL,
  UNIQUE (audit_id, claim_id, row_key));
CREATE INDEX ON core.consent_persistence_checks (audit_id, claim_id);

-- ===== Grants =====
-- Neither table existed when 0006_roles_and_grants.sql's blanket
-- `GRANT SELECT ON ALL TABLES IN SCHEMA core` ran (PostgreSQL's
-- `ALL TABLES IN SCHEMA` only covers tables that already existed at GRANT
-- time), so both grants are this migration's own responsibility, same
-- pattern `0011_ops_grants_b23.sql` used for `ops.audit_log`.
GRANT SELECT ON core.consent_matrix_cells, core.consent_persistence_checks TO tibyan_api, tibyan_worker;
GRANT INSERT ON core.consent_matrix_cells, core.consent_persistence_checks TO tibyan_worker;
