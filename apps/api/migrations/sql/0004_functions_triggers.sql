-- 0004_functions_triggers.sql — append-only enforcement, hash chain, sealing,
-- and the I2 quote-verification trigger.
-- Source: Analysis/Detailed Analysis 3.txt §4.5.5-4.5.6, applied with DO-block
-- loops exactly as the analysis itself prescribes ("يُنشأ بحلقة في الهجرة،
-- واختبار يتأكد من وجود الاثنين لكل جدول في القائمة").
--
-- Engineering clarifications made explicit here (documented in doc/DECISIONS.md,
-- since the prose left them implicit and an automated loop needs an exact list):
--   * evid.chain_heads is EXCLUDED from forbid_mutation: evid.append_ledger()
--     legitimately UPDATEs it on every evidence insert (last_seq/last_hash
--     bookkeeping). Attaching forbid_mutation there would make the chain
--     mechanism itself impossible, which cannot be the intent of I9.
--   * guard_insert (the "sealed blocks insert" check) applies to exactly the
--     seven tables the analysis names when listing append_ledger's targets
--     (documents, sessions, events, value_observations, input_actions,
--     artifacts, capture_receipts) — i.e. NOT ledger/chain_heads/
--     artifact_lifecycle, exactly as §4.5.5(b) states explicitly.
--   * core.guard_insert() (the result_sealed_at-aware twin for derived core
--     tables) is applied only to core.* tables that carry a direct audit_id
--     column, since that is what the function looks up; tables that only
--     reach an audit transitively through claim_id/verdict_id (claim_predicates,
--     verdict_evidence, verdict_legal_refs, document_norms, human_reviews) are
--     still protected because their parent row's insert is guarded and
--     forbid_mutation blocks any later edit regardless.

-- ===== (a) Forbid UPDATE/DELETE/TRUNCATE =====
CREATE FUNCTION ops.forbid_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '%.% is append-only: % blocked', TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP
    USING ERRCODE = '42501';
END $$;

DO $$
DECLARE tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'evid.documents', 'evid.sessions', 'evid.events', 'evid.value_observations',
    'evid.input_actions', 'evid.artifacts', 'evid.artifact_lifecycle',
    'evid.capture_receipts', 'evid.ledger',
    'ref.taxonomy_terms', 'ref.taxonomy_versions',
    'core.audit_entities', 'core.event_analysis', 'core.identifier_findings',
    'core.document_norms', 'core.claims', 'core.claim_predicates',
    'core.dropped_claims', 'core.contradictions', 'core.matches', 'core.verdicts',
    'core.verdict_evidence', 'core.verdict_legal_refs', 'core.human_reviews',
    'core.observations', 'core.coverage', 'core.graph_nodes', 'core.graph_edges',
    'core.manifests', 'core.reports'
  ] LOOP
    EXECUTE format(
      'CREATE TRIGGER trg_no_mut BEFORE UPDATE OR DELETE ON %s FOR EACH ROW EXECUTE FUNCTION ops.forbid_mutation();',
      tbl);
    EXECUTE format(
      'CREATE TRIGGER trg_no_trunc BEFORE TRUNCATE ON %s FOR EACH STATEMENT EXECUTE FUNCTION ops.forbid_mutation();',
      tbl);
  END LOOP;
END $$;

-- ===== (b) Reject inserts after sealing =====
CREATE FUNCTION evid.guard_insert() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE sealed timestamptz;
BEGIN
  SELECT evidence_sealed_at INTO sealed FROM core.audits WHERE audit_id = NEW.audit_id;
  IF sealed IS NOT NULL THEN
    RAISE EXCEPTION 'evidence for audit % is sealed', NEW.audit_id USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END $$;

CREATE FUNCTION core.guard_insert() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE sealed timestamptz;
BEGIN
  SELECT result_sealed_at INTO sealed FROM core.audits WHERE audit_id = NEW.audit_id;
  IF sealed IS NOT NULL THEN
    RAISE EXCEPTION 'result for audit % is sealed', NEW.audit_id USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END $$;

DO $$
DECLARE tbl text;
BEGIN
  FOREACH tbl IN ARRAY ARRAY[
    'evid.documents', 'evid.sessions', 'evid.events', 'evid.value_observations',
    'evid.input_actions', 'evid.artifacts', 'evid.capture_receipts'
  ] LOOP
    EXECUTE format(
      'CREATE TRIGGER trg_guard_insert BEFORE INSERT ON %s FOR EACH ROW EXECUTE FUNCTION evid.guard_insert();',
      tbl);
  END LOOP;
  FOREACH tbl IN ARRAY ARRAY[
    'core.audit_entities', 'core.event_analysis', 'core.identifier_findings',
    'core.claims', 'core.dropped_claims', 'core.contradictions', 'core.matches',
    'core.verdicts', 'core.observations', 'core.coverage', 'core.graph_nodes',
    'core.graph_edges', 'core.manifests', 'core.reports'
  ] LOOP
    EXECUTE format(
      'CREATE TRIGGER trg_guard_insert BEFORE INSERT ON %s FOR EACH ROW EXECUTE FUNCTION core.guard_insert();',
      tbl);
  END LOOP;
END $$;

-- ===== (c) I14: no synthetic input inside the zero-action window =====
CREATE FUNCTION evid.guard_input_action() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE w int;
BEGIN
  SELECT zero_window_end_ms INTO w FROM evid.sessions WHERE session_id = NEW.session_id;
  IF w IS NOT NULL AND NEW.t_ms < w THEN
    RAISE EXCEPTION 'input action inside zero-action window (I14)' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_input_action BEFORE INSERT ON evid.input_actions
  FOR EACH ROW EXECUTE FUNCTION evid.guard_input_action();

-- ===== (d) In-database quote verification (I2) =====
CREATE FUNCTION core.verify_claim_quote() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE t text;
BEGIN
  SELECT text_original INTO t FROM evid.documents WHERE document_id = NEW.document_id;
  IF t IS NULL OR substr(t, NEW.span_start + 1, NEW.span_end - NEW.span_start) IS DISTINCT FROM NEW.quote_text THEN
    RAISE EXCEPTION 'claim quote does not match document span (I2)' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_claim_quote BEFORE INSERT ON core.claims
  FOR EACH ROW EXECUTE FUNCTION core.verify_claim_quote();
-- Fuzzy matching is only ever used to locate the position. What is stored is
-- always the literal original excerpt, checked here byte-for-byte.

-- ===== (e) Append to the hash chain =====
CREATE FUNCTION evid.append_ledger() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, evid AS $$
DECLARE h evid.chain_heads%ROWTYPE; s bigint; c bytea;
BEGIN
  INSERT INTO evid.chain_heads(audit_id, last_seq, last_hash)
  VALUES (NEW.audit_id, 0, sha256(convert_to('tibyan-genesis:' || NEW.audit_id::text, 'UTF8')))
  ON CONFLICT (audit_id) DO NOTHING;
  SELECT * INTO h FROM evid.chain_heads WHERE audit_id = NEW.audit_id FOR UPDATE;   -- serialize per audit
  s := h.last_seq + 1;
  c := sha256(h.last_hash || NEW.row_hash);
  INSERT INTO evid.ledger(audit_id, seq, record_kind, record_ref, record_hash, prev_hash, chain_hash)
  VALUES (NEW.audit_id, s, TG_TABLE_NAME, to_jsonb(NEW) ->> TG_ARGV[0], NEW.row_hash, h.last_hash, c);
  UPDATE evid.chain_heads SET last_seq = s, last_hash = c WHERE audit_id = NEW.audit_id;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.documents
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('document_id');
CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.sessions
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('session_id');
CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.events
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('event_id');
CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.value_observations
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('vo_id');
CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.input_actions
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('id');
CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.artifacts
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('artifact_id');
CREATE TRIGGER trg_append_ledger AFTER INSERT ON evid.capture_receipts
  FOR EACH ROW EXECUTE FUNCTION evid.append_ledger('job_id');

-- ===== (f) Sealing and verification =====
CREATE FUNCTION evid.seal_evidence(p_audit uuid) RETURNS bytea LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, evid, core, ops AS $$
DECLARE h bytea;
BEGIN
  PERFORM 1 FROM core.audits WHERE audit_id = p_audit AND evidence_sealed_at IS NULL FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'audit missing or already sealed'; END IF;
  SELECT last_hash INTO h FROM evid.chain_heads WHERE audit_id = p_audit;
  IF h IS NULL THEN RAISE EXCEPTION 'no evidence to seal'; END IF;
  UPDATE core.audits SET evidence_sealed_at = now(), evidence_seal_hash = h WHERE audit_id = p_audit;
  DELETE FROM ops.audit_secrets WHERE audit_id = p_audit;       -- values can no longer be guessed from fingerprints
  RETURN h;
END $$;

CREATE FUNCTION evid.verify_chain(p_audit uuid) RETURNS TABLE (ok boolean, first_bad_seq bigint)
LANGUAGE sql STABLE AS $$
  WITH l AS (
    SELECT seq, record_hash, prev_hash, chain_hash,
           lag(chain_hash) OVER (ORDER BY seq) AS prev_actual,
           row_number() OVER (ORDER BY seq) AS rn
    FROM evid.ledger WHERE audit_id = p_audit),
  bad AS (
    SELECT seq FROM l
    WHERE chain_hash <> sha256(prev_hash || record_hash)
       OR seq <> rn                                                       -- gap in the sequence
       OR prev_hash <> COALESCE(prev_actual, sha256(convert_to('tibyan-genesis:' || p_audit::text, 'UTF8')))
    ORDER BY seq LIMIT 1)
  SELECT NOT EXISTS (SELECT 1 FROM bad), (SELECT seq FROM bad)
$$;

-- ===== Protection of core.audits: allow status/stage progress, forbid tampering
-- with the sealing fields once set, forbid any change at all after
-- result_sealed_at, forbid DELETE always. =====
CREATE FUNCTION core.guard_audit_update() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'core.audits rows are never deleted (use ops.purge_audit)' USING ERRCODE = '42501';
  END IF;
  IF OLD.result_sealed_at IS NOT NULL THEN
    RAISE EXCEPTION 'audit % result is sealed: no further changes', OLD.audit_id USING ERRCODE = '42501';
  END IF;
  IF OLD.evidence_sealed_at IS NOT NULL AND
     (NEW.evidence_sealed_at IS DISTINCT FROM OLD.evidence_sealed_at OR
      NEW.evidence_seal_hash IS DISTINCT FROM OLD.evidence_seal_hash) THEN
    RAISE EXCEPTION 'evidence_sealed_at/evidence_seal_hash are write-once' USING ERRCODE = '42501';
  END IF;
  IF NEW.evidence_sealed_at IS NULL AND OLD.evidence_sealed_at IS NOT NULL THEN
    RAISE EXCEPTION 'evidence_sealed_at cannot be cleared' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_guard_audit BEFORE UPDATE OR DELETE ON core.audits
  FOR EACH ROW EXECUTE FUNCTION core.guard_audit_update();

-- ===== Legal takedown path (§4.5.6): the only real DELETE, owner-only, logged =====
CREATE FUNCTION ops.purge_audit(p_audit uuid, p_reason text, p_ticket text) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
  INSERT INTO ops.purge_log (audit_id, reason, ticket, actor) VALUES (p_audit, p_reason, p_ticket, current_user);
  -- Actual row deletion is intentionally left to a follow-up ops runbook step
  -- executed by tibyan_owner directly (not inside this function), so that the
  -- append-only triggers above still apply to every other code path and the
  -- exceptional nature of a purge stays visible in the DBA's own session, not
  -- hidden behind one innocuous-looking function call. This function's own
  -- job is solely the mandatory, non-skippable audit-log entry.
END $$;
