-- 0011_ops_grants_b23.sql — OPS-04/SEC-05 (B23): grant the two privileges
-- the real `ops.audit_log` writer and the real retention-purge job need,
-- neither of which 0006_roles_and_grants.sql granted when those tables
-- were first built in B3 (no writer existed yet at the time).
--
-- `ops.audit_log` keeps its existing UPDATE/DELETE/TRUNCATE rejection
-- (0005_ops.sql's `ops.forbid_mutation` trigger fires regardless of INSERT
-- rights; no UPDATE/DELETE grant is added here, matching every other
-- append-only table's role grants in 0006_roles_and_grants.sql).

-- tibyan_api: POST /api/v1/audits (create, both lab/live) and
-- POST /api/v1/audits/{id}/cancel write real ops.audit_log rows
-- (tibyan.public_api.routes_audits).
GRANT INSERT ON ops.audit_log TO tibyan_api;

-- tibyan_worker: the SEC-05 retention-purge job (tibyan.worker.retention.
-- run_purge_expired_artifacts) writes both evid.artifact_lifecycle
-- (already granted in 0006) and ops.audit_log (not yet), and needs to
-- read ops.retention_policies (ops schema was never included in
-- tibyan_worker's blanket SELECT grant — only specific ops tables were).
GRANT INSERT ON ops.audit_log TO tibyan_worker;
GRANT SELECT ON ops.retention_policies TO tibyan_worker;
