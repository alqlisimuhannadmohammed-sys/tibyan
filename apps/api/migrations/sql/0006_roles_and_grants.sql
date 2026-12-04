-- 0006_roles_and_grants.sql — Roles and privileges.
-- Source: Analysis/Detailed Analysis 3.txt §4.5.7.
--
-- | Role             | Privileges                                                              |
-- |------------------|--------------------------------------------------------------------------|
-- | tibyan_owner     | migrations + ops.purge_audit only. Never used at runtime.                |
-- | tibyan_api       | SELECT core/ref/evid (not ops.audit_secrets/ops.llm_calls raw). INSERT   |
-- |                  | core.targets/audits/audit_stages/human_reviews and ops.jobs. No INSERT  |
-- |                  | on evid.*.                                                                |
-- | tibyan_worker    | INSERT on derived core.*, UPDATE ops.jobs/core.audits(status)/           |
-- |                  | core.audit_stages, EXECUTE evid.seal_evidence, INSERT evid.* (ingest).   |
-- | tibyan_readonly  | SELECT on specific views only.                                          |
-- | scanner/renderer | NO database role at all (they speak the /agent/v1 protocol only).       |
--
-- No one, including tibyan_api/tibyan_worker, ever gets UPDATE/DELETE/TRUNCATE
-- on evid.* — REVOKE here is belt-and-braces on top of the triggers in 0004
-- ("دفاع مزدوج" per the analysis).
--
-- Passwords below are non-secret local dev/test defaults, matching the
-- existing convention in docker-compose.yml (POSTGRES_PASSWORD=
-- tibyan_dev_only_not_a_secret). Production deployment must rotate these via
-- the ops secret manager before go-live — tracked in doc/OPEN_QUESTIONS.md.

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tibyan_owner') THEN
    CREATE ROLE tibyan_owner LOGIN PASSWORD 'tibyan_owner_dev_only_not_a_secret';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tibyan_api') THEN
    CREATE ROLE tibyan_api LOGIN PASSWORD 'tibyan_api_dev_only_not_a_secret';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tibyan_worker') THEN
    CREATE ROLE tibyan_worker LOGIN PASSWORD 'tibyan_worker_dev_only_not_a_secret';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tibyan_readonly') THEN
    CREATE ROLE tibyan_readonly LOGIN PASSWORD 'tibyan_readonly_dev_only_not_a_secret';
  END IF;
END $$;

-- ===== tibyan_owner: full ownership-level rights, migrations/purge only =====
GRANT USAGE, CREATE ON SCHEMA ref, core, evid, ops TO tibyan_owner;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA ref, core, evid, ops TO tibyan_owner;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA ref, core, evid, ops TO tibyan_owner;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA ref, core, evid, ops TO tibyan_owner;

-- ===== tibyan_api =====
GRANT USAGE ON SCHEMA ref, core, evid, ops TO tibyan_api;
GRANT SELECT ON ALL TABLES IN SCHEMA ref TO tibyan_api;
GRANT SELECT ON ALL TABLES IN SCHEMA core TO tibyan_api;
GRANT SELECT ON ALL TABLES IN SCHEMA evid TO tibyan_api;
REVOKE ALL ON ops.audit_secrets FROM tibyan_api;
REVOKE ALL ON ops.llm_calls FROM tibyan_api;   -- raw request/response bodies: worker/owner only
GRANT INSERT ON core.targets, core.audits, core.audit_stages, core.human_reviews TO tibyan_api;
GRANT INSERT ON ops.jobs TO tibyan_api;

-- ===== tibyan_worker =====
GRANT USAGE ON SCHEMA ref, core, evid, ops TO tibyan_worker;
GRANT SELECT ON ALL TABLES IN SCHEMA ref, core, evid TO tibyan_worker;
GRANT SELECT, UPDATE ON ops.jobs TO tibyan_worker;
GRANT UPDATE (status, failure_code, started_at, finished_at,
              evidence_sealed_at, evidence_seal_hash, result_sealed_at, result_seal_hash)
  ON core.audits TO tibyan_worker;
GRANT SELECT, INSERT, UPDATE ON core.audit_stages TO tibyan_worker;
GRANT INSERT ON
  core.audit_entities, core.event_analysis, core.identifier_findings, core.document_norms,
  core.claims, core.claim_predicates, core.dropped_claims, core.contradictions,
  core.matches, core.verdicts, core.verdict_evidence, core.verdict_legal_refs,
  core.observations, core.coverage, core.graph_nodes, core.graph_edges,
  core.manifests, core.reports
  TO tibyan_worker;
GRANT INSERT ON evid.documents, evid.sessions, evid.events, evid.value_observations,
  evid.input_actions, evid.artifacts, evid.artifact_lifecycle, evid.capture_receipts
  TO tibyan_worker;   -- through the ingest service only, per §4.5.9
GRANT INSERT, SELECT, UPDATE, DELETE ON ops.audit_secrets TO tibyan_worker;  -- writes the fp_key, seal_evidence deletes it
GRANT INSERT, SELECT ON ops.llm_calls, ops.llm_cache, ops.audit_progress TO tibyan_worker;
GRANT EXECUTE ON FUNCTION evid.seal_evidence(uuid) TO tibyan_worker;
GRANT EXECUTE ON FUNCTION evid.verify_chain(uuid) TO tibyan_worker;

-- ===== tibyan_readonly =====
GRANT USAGE ON SCHEMA evid TO tibyan_readonly;
GRANT SELECT ON evid.v_cookies, evid.v_storage_items TO tibyan_readonly;
GRANT USAGE ON SCHEMA core TO tibyan_readonly;
GRANT SELECT ON core.manifests, core.reports TO tibyan_readonly;

-- ===== Double defense: no one but the table owner may mutate evid.* =====
DO $$
DECLARE tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'evid.documents', 'evid.sessions', 'evid.events', 'evid.value_observations',
    'evid.input_actions', 'evid.artifacts', 'evid.artifact_lifecycle',
    'evid.capture_receipts', 'evid.ledger'
  ] LOOP
    EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON %s FROM tibyan_api, tibyan_worker, tibyan_readonly, PUBLIC;', tbl);
  END LOOP;
END $$;

-- scanner/renderer nodes: explicitly NO role is created for them. They reach
-- the system only through the /agent/v1 protocol (mTLS + Ed25519), never a
-- database connection string.
