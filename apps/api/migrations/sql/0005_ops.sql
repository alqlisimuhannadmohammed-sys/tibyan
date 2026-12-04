-- 0005_ops.sql — Operational tables: node registry, queue, progress, LLM
-- call log/cache, audit log, purge log, retention, rate limiting.
-- Source: Analysis/Detailed Analysis 3.txt §4.5.8 + §4.6 (queue query shape).

CREATE TABLE ops.nodes (
  node_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text UNIQUE NOT NULL, role text NOT NULL CHECK (role IN ('scanner', 'renderer')),
  pool text NOT NULL, vantage_country char(2), hosting_provider text, egress_asn int,
  status text NOT NULL CHECK (status IN ('active', 'degraded', 'disabled')),
  public_key bytea NOT NULL, key_id text NOT NULL,
  capabilities jsonb NOT NULL DEFAULT '{}',    -- {lab_mode:false, chromium:"…", agent:"…"}
  last_heartbeat_at timestamptz, last_vantage_check_at timestamptz);

CREATE TYPE ops.job_status AS ENUM ('queued', 'running', 'succeeded', 'failed', 'canceled', 'dead');
CREATE TABLE ops.jobs (
  job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid REFERENCES core.audits,
  queue text NOT NULL CHECK (queue IN ('pipeline', 'capture', 'render', 'maintenance')),
  stage text NOT NULL, pool text NOT NULL DEFAULT 'any', group_key text,
  status ops.job_status NOT NULL DEFAULT 'queued',
  priority smallint NOT NULL DEFAULT 100,
  payload jsonb NOT NULL,
  attempts int NOT NULL DEFAULT 0, max_attempts int NOT NULL DEFAULT 3,
  run_after timestamptz NOT NULL DEFAULT now(),
  locked_by text, locked_at timestamptz, lease_expires_at timestamptz,
  last_error jsonb, result_ref jsonb,
  idempotency_key text UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
  CHECK ((status = 'running') = (locked_by IS NOT NULL)));
CREATE INDEX jobs_claim ON ops.jobs (queue, pool, priority, run_after) WHERE status = 'queued';
CREATE INDEX jobs_lease ON ops.jobs (lease_expires_at) WHERE status = 'running';
CREATE INDEX jobs_audit ON ops.jobs (audit_id, stage);

CREATE TABLE ops.audit_progress (              -- SSE source
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits, at timestamptz NOT NULL DEFAULT now(),
  kind text NOT NULL CHECK (kind IN ('stage', 'session', 'observation', 'screenshot', 'limitation', 'done', 'error')),
  data jsonb NOT NULL);
CREATE INDEX ON ops.audit_progress (audit_id, id);

CREATE TABLE ops.llm_calls (
  call_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, audit_id uuid REFERENCES core.audits,
  task text NOT NULL, provider text NOT NULL, model text NOT NULL, prompt_version text NOT NULL,
  input_sha256 bytea NOT NULL, output_sha256 bytea, request_json jsonb, response_json jsonb,   -- for replay (I10)
  tokens_in int, tokens_out int, latency_ms int, status text NOT NULL, cache_hit boolean NOT NULL DEFAULT false,
  attempt smallint NOT NULL DEFAULT 1, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE ops.llm_cache (
  cache_key bytea PRIMARY KEY, response_json jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE ops.audit_log (                   -- OPS-04: who did what (append-only)
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
  actor text NOT NULL, action text NOT NULL, subject text, detail jsonb NOT NULL DEFAULT '{}');
CREATE TABLE ops.purge_log (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(),
  audit_id uuid NOT NULL, reason text NOT NULL, ticket text NOT NULL, actor text NOT NULL);
CREATE TABLE ops.retention_policies (kind text PRIMARY KEY, ttl_days int NOT NULL, action text NOT NULL); -- values: phase 9
CREATE TABLE ops.rate_events (key text NOT NULL, at timestamptz NOT NULL DEFAULT now());                  -- rate limits, no Redis
CREATE INDEX ON ops.rate_events (key, at);

-- NOTIFY: identifiers only (payload cap ~8000 bytes)
CREATE FUNCTION ops.notify_progress() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN PERFORM pg_notify('tibyan_progress', json_build_object('a', NEW.audit_id, 'i', NEW.id)::text); RETURN NULL; END $$;
CREATE TRIGGER trg_progress_notify AFTER INSERT ON ops.audit_progress
  FOR EACH ROW EXECUTE FUNCTION ops.notify_progress();

CREATE FUNCTION ops.notify_job() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN PERFORM pg_notify('tibyan_jobs', json_build_object('queue', NEW.queue, 'pool', NEW.pool)::text); RETURN NULL; END $$;
CREATE TRIGGER trg_job_notify AFTER INSERT ON ops.jobs
  FOR EACH ROW EXECUTE FUNCTION ops.notify_job();

-- Append-only logs get the same anti-tamper trigger as evid.*/core derived tables.
DO $$
DECLARE tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY['ops.audit_log', 'ops.purge_log'] LOOP
    EXECUTE format(
      'CREATE TRIGGER trg_no_mut BEFORE UPDATE OR DELETE ON %s FOR EACH ROW EXECUTE FUNCTION ops.forbid_mutation();',
      tbl);
    EXECUTE format(
      'CREATE TRIGGER trg_no_trunc BEFORE TRUNCATE ON %s FOR EACH STATEMENT EXECUTE FUNCTION ops.forbid_mutation();',
      tbl);
  END LOOP;
END $$;
