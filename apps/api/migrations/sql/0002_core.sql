-- 0002_core.sql — Core derived state (core schema) + ops.audit_secrets.
-- Source: Analysis/Detailed Analysis 3.txt §4.5.3, with C1-C12 applied directly
-- (doc/DECISIONS.md#D-ENG-B3-*), not as later ALTERs:
--   C1  evid.sessions (0003) already supports reject#1/reject#2 via repetition_no
--       + UNIQUE(audit_id,flow,repetition_no) — no core.* change needed here.
--   C2  potential_gate requires entity_confidence IN (documented,verified) and
--       level >= required_level, same as i1_direct (no "entity below documented
--       => still potential" loophole).
--   C3  potential_gate requires g_condition_satisfied.
--   C4  g_required_level column (from ref.predicate_specs) replaces the fixed
--       "required_level=2 always" assumption; core.event_analysis gets
--       phenomenon_key (Analysis 4 §5.14 patch note).
--   C5  g_quote_method column + i1_direct requires exact/normalized_exact.
--   C7  g_relation (ref.match_relation) + llm_proposed retyped to
--       ref.verdict_ceiling (not ref.verdict_kind as the original §4.5.3 draft
--       had it — §6.13 flags this explicitly as a fix) enter i1_direct/potential_gate.
--   C8  consistent_gate (NEW) with g_states_complete/g_min_state_runs.
--   C9  ambiguity_basis text[] + ambiguous_basis/insufficient_reason CHECKs
--       (an insufficient/ambiguous verdict must name a reason — G5).
--   C10 missing_gate adds g_runs_reproduced>=2, g_disclosure_expected,
--       g_cover_status='none'; reverse_kinds CHECK restricts direction='reverse'
--       verdicts to missing_disclosure/ambiguous_disclosure only.
--   C12 taxonomy_version column added to core.verdicts so
--       ref.codes_valid(...) can validate limitations/unmet_conditions/
--       ambiguity_basis (§6.13 says ambiguity_basis "يخضع لـ codes_valid كبقية
--       أعمدة الأكواد" — that requires a version column, which the original
--       draft did not have; see doc/DECISIONS.md#D-ENG-B3-TAXVERSION for why
--       a single normalized version '1.2' is used instead of replaying the
--       three historical per-kind version tags from the taxonomy/*.schema.json
--       files literally).
-- OPEN_QUESTIONS.md#11 (closed here): core.identifier_findings.detection gets a
-- real CHECK against the four closed codes (was cardinality-only).

CREATE TABLE core.users (
  user_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  login text UNIQUE NOT NULL, role text NOT NULL CHECK (role IN ('admin', 'reviewer', 'api_client')),
  created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE core.authorized_domains (        -- SEC-06: authorized-for-display list
  etld1 text PRIMARY KEY, basis text NOT NULL, authorized_by text NOT NULL,
  expires_at timestamptz);

CREATE TABLE core.targets (
  target_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  normalized_origin text UNIQUE NOT NULL, etld1 text NOT NULL,
  is_self boolean NOT NULL DEFAULT false, created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE core.audits (
  audit_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  target_id uuid NOT NULL REFERENCES core.targets,
  owner_id uuid REFERENCES core.users,                         -- NULL today; used by R4 RLS
  source text NOT NULL CHECK (source IN ('web', 'lens', 'api', 'ci_self_check')),
  mode text NOT NULL CHECK (mode IN ('live', 'lab')),
  status ref.audit_status NOT NULL DEFAULT 'queued',
  failure_code text,
  authorization_ack jsonb NOT NULL,                            -- {text_version, accepted_at, requester_hash}
  scan_profile jsonb NOT NULL,
  vantage_pool text NOT NULL DEFAULT 'sa',
  allow_fallback_vantage boolean NOT NULL DEFAULT false,
  vantage_country char(2),
  comparison_group_id uuid,                                    -- R4
  replay_of_audit_id uuid REFERENCES core.audits,              -- EVD-08
  taxonomy_version text NOT NULL REFERENCES ref.taxonomy_versions,
  ruleset_version text NOT NULL, prompt_set_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  started_at timestamptz, finished_at timestamptz,
  evidence_sealed_at timestamptz, evidence_seal_hash bytea CHECK (octet_length(evidence_seal_hash) = 32),
  result_sealed_at timestamptz,   result_seal_hash   bytea CHECK (octet_length(result_seal_hash) = 32),
  CHECK ((evidence_sealed_at IS NULL) = (evidence_seal_hash IS NULL)),
  CHECK ((result_sealed_at IS NULL)   = (result_seal_hash IS NULL)),
  CHECK (mode = 'live' OR source IN ('ci_self_check', 'api', 'web')));
CREATE INDEX ON core.audits (target_id, created_at DESC);
CREATE INDEX ON core.audits (status) WHERE status IN ('queued', 'running');
CREATE INDEX ON core.audits (comparison_group_id) WHERE comparison_group_id IS NOT NULL;

CREATE TABLE core.audit_stages (
  audit_id uuid NOT NULL REFERENCES core.audits, stage text NOT NULL,
  status text NOT NULL CHECK (status IN ('pending', 'running', 'succeeded', 'degraded', 'failed')),
  started_at timestamptz, finished_at timestamptz, error jsonb,
  PRIMARY KEY (audit_id, stage));

CREATE TABLE ops.audit_secrets (               -- fingerprint key; deleted when evidence is sealed
  audit_id uuid PRIMARY KEY REFERENCES core.audits, fp_key bytea NOT NULL);

-- Snapshot of entities used (replayable even if the registry changes later)
CREATE TABLE core.audit_entities (
  audit_entity_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits, etld1 text NOT NULL,
  registry_entity_id uuid REFERENCES ref.entities,
  confidence ref.entity_conf NOT NULL,
  resolution_basis text NOT NULL CHECK (resolution_basis IN ('registry', 'intersection', 'llm_suggestion', 'none')),
  snapshot jsonb NOT NULL,                     -- row copy + sources + license at scan time
  llm_suggestion jsonb,                        -- ENT-06: never raises confidence above inferred
  geo_indicator jsonb,                         -- ENT-08 (R3): basis + confidence, two layers
  UNIQUE (audit_id, etld1),
  CHECK (llm_suggestion IS NULL OR confidence IN ('inferred', 'unknown')));

-- Derived event analysis
CREATE TABLE core.event_analysis (
  event_id bigint PRIMARY KEY,                 -- FK to evid.events added in 0003
  audit_id uuid NOT NULL REFERENCES core.audits,
  party_relation ref.party_relation NOT NULL,
  audit_entity_id bigint REFERENCES core.audit_entities,
  evidence_level smallint CHECK (evidence_level BETWEEN 0 AND 3),   -- NULL = client_blocked
  level_reasons text[] NOT NULL DEFAULT '{}',
  data_categories text[] NOT NULL DEFAULT '{}',
  phenomenon_key text NOT NULL,                 -- C4/§5.14: (consent_state, etld1, class, sorted identifiers)
  ruleset_version text NOT NULL);
CREATE INDEX ON core.event_analysis (audit_id, audit_entity_id);
CREATE INDEX ON core.event_analysis (audit_id, evidence_level);
CREATE INDEX ON core.event_analysis (audit_id, phenomenon_key);

CREATE TABLE core.identifier_findings (
  vo_id bigint PRIMARY KEY,                    -- FK to evid.value_observations added in 0003
  audit_id uuid NOT NULL REFERENCES core.audits,
  identifier_class ref.identifier_class NOT NULL,
  detection text[] NOT NULL CHECK (cardinality(detection) >= 1
      AND detection <@ ARRAY['known_name', 'two_session', 'entropy', 'cross_domain']::text[]),
  -- OPEN_QUESTIONS.md#11 (closed): the taxonomy/identifier-detection.schema.json
  -- enum enforced by name, not cardinality alone.
  cluster_fp bytea,                            -- cross-domain sync detection
  detail jsonb NOT NULL DEFAULT '{}', ruleset_version text NOT NULL);
CREATE INDEX ON core.identifier_findings (audit_id, cluster_fp);

-- Text derivatives
CREATE TABLE core.document_norms (
  document_id uuid NOT NULL, norm_version text NOT NULL,
  text_norm text NOT NULL, offset_map_z bytea NOT NULL,       -- packed offset array
  PRIMARY KEY (document_id, norm_version));

CREATE TABLE core.claims (
  claim_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  document_id uuid NOT NULL,                   -- FK to evid.documents added in 0003
  seq int NOT NULL, section_path text[],
  quote_text text NOT NULL, span_start int NOT NULL, span_end int NOT NULL,
  quote_method text NOT NULL CHECK (quote_method IN ('exact', 'normalized_exact', 'fuzzy_located')),
  quote_match_ratio real,                      -- I6: named quote_match_ratio, never "score"
  language text NOT NULL CHECK (language IN ('ar', 'en', 'mixed')),
  claim_type text NOT NULL,                    -- free text, deliberately not a closed list (doc/DECISIONS.md#D-ENG-B2-4)
  polarity text NOT NULL CHECK (polarity IN ('negative', 'affirmative')),
  modality text NOT NULL CHECK (modality IN ('COMMITMENT', 'PRACTICE', 'PERMISSION', 'POSSIBILITY')),
  taxonomy_version text NOT NULL REFERENCES ref.taxonomy_versions,
  actions text[] NOT NULL, data_categories text[] NOT NULL,
  data_scope text NOT NULL CHECK (data_scope IN ('stated', 'implied_all_user_data')),
  recipient_types text[] NOT NULL DEFAULT '{}',
  recipient_scope text CHECK (recipient_scope IN ('named', 'category', 'unspecified')),
  recipient_named text[] NOT NULL DEFAULT '{}',
  purposes text[] NOT NULL DEFAULT '{}', purpose_bound boolean NOT NULL DEFAULT false,
  condition_type text NOT NULL, condition_text text, condition_span int4range,
  exceptions jsonb NOT NULL DEFAULT '[]', applies_to text,
  vagueness_flags text[] NOT NULL DEFAULT '{}',
  verifiability ref.verif_class NOT NULL, verifiability_reason text NOT NULL,
  extraction jsonb NOT NULL,                   -- {model, prompt_version, llm_confidence, llm_call_id}
  CHECK (span_end > span_start),
  CHECK (ref.codes_valid(taxonomy_version, 'action', actions)),
  CHECK (ref.codes_valid(taxonomy_version, 'data_category', data_categories)),
  CHECK (ref.codes_valid(taxonomy_version, 'recipient_type', recipient_types)),
  CHECK (ref.codes_valid(taxonomy_version, 'purpose', purposes)),
  CHECK (ref.codes_valid(taxonomy_version, 'vagueness', vagueness_flags)),
  CHECK (ref.codes_valid(taxonomy_version, 'condition', ARRAY[condition_type])),
  UNIQUE (audit_id, document_id, seq));
CREATE INDEX ON core.claims (audit_id, verifiability);
CREATE INDEX ON core.claims (audit_id) WHERE purpose_bound;
CREATE INDEX claims_data_gin ON core.claims USING gin (data_categories);

-- predicate_id is NOT a FK to ref.predicate_specs: that table only carries the
-- five rows explicitly sourced from Analysis 4 §5.3(e) (doc/OPEN_QUESTIONS.md),
-- while testable-predicates.schema.json has ten valid codes (including
-- P.NONE_TESTABLE and five not yet given a required_level/states_rule). A FK
-- here would wrongly reject claims using a real, taxonomy-valid predicate that
-- simply has no spec row yet. Taxonomy-membership is enforced at the JSON
-- Schema/Pydantic layer (B2); predicate_specs is a lookup qarina joins against
-- when present, not a gate on which predicates may be recorded.
CREATE TABLE core.claim_predicates (
  claim_id uuid NOT NULL REFERENCES core.claims, ord smallint NOT NULL,
  predicate_id text NOT NULL, params jsonb NOT NULL DEFAULT '{}',
  PRIMARY KEY (claim_id, ord));

CREATE TABLE core.dropped_claims (             -- quote_invalid: dropped and logged (I2)
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits, llm_call_id bigint,
  raw jsonb NOT NULL, reason text NOT NULL);

CREATE TABLE core.contradictions (
  contradiction_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  type text NOT NULL CHECK (type IN ('POLARITY', 'SCOPE', 'PURPOSE', 'RETENTION', 'CROSS_DOC', 'CROSS_LANG')),
  claim_a uuid NOT NULL REFERENCES core.claims, claim_b uuid NOT NULL REFERENCES core.claims,
  method text NOT NULL CHECK (method IN ('rule', 'llm', 'rule+llm')), detail jsonb NOT NULL,
  CHECK (claim_a <> claim_b));

CREATE TABLE core.matches (                    -- atomic relations (gate input, not a verdict)
  match_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  claim_id uuid REFERENCES core.claims, audit_entity_id bigint REFERENCES core.audit_entities,
  consent_state ref.consent_state,
  relation text NOT NULL CHECK (relation IN ('CONTRADICTS', 'COVERED_BY', 'EXCEEDS', 'UNRELATED', 'INDETERMINATE')),
  method text NOT NULL CHECK (method IN ('rule', 'llm')),
  detail jsonb NOT NULL, llm_call_id bigint,
  CHECK (claim_id IS NOT NULL OR audit_entity_id IS NOT NULL));
CREATE INDEX ON core.matches (audit_id, claim_id);

CREATE TABLE core.verdicts (
  verdict_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  direction text NOT NULL CHECK (direction IN ('forward', 'reverse')),
  claim_id uuid REFERENCES core.claims,
  audit_entity_id bigint REFERENCES core.audit_entities,
  verdict ref.verdict_kind NOT NULL,
  ceiling ref.verdict_ceiling NOT NULL,
  llm_proposed ref.verdict_ceiling,             -- C7 (§6.13): was ref.verdict_kind in the original draft — fixed
  -- Gate facts as recorded by qarina (FactSheet columns, g_* prefix)
  g_quote_verified boolean,
  g_quote_method text CHECK (g_quote_method IN ('exact', 'normalized_exact', 'fuzzy_located')),  -- C5
  g_required_level smallint CHECK (g_required_level BETWEEN 1 AND 3),                             -- C4
  g_max_evidence_level smallint,
  g_entity_confidence ref.entity_conf, g_condition_satisfied boolean,
  g_exceptions_ruled_out boolean, g_runs_reproduced smallint,
  g_purpose_bound boolean, g_purpose_attribution smallint, g_verifiability ref.verif_class,
  g_relation ref.match_relation,                -- C7
  g_states_complete boolean,                    -- C8
  g_min_state_runs smallint,                    -- C8
  g_disclosure_expected boolean,                -- C10
  g_cover_status text CHECK (g_cover_status IN ('none', 'vague', 'explicit')),                    -- C10
  taxonomy_version text NOT NULL REFERENCES ref.taxonomy_versions,  -- C12 (see doc/DECISIONS.md)
  unmet_conditions text[] NOT NULL DEFAULT '{}',               -- EVD-06
  ambiguity_basis text[] NOT NULL DEFAULT '{}',                -- C9
  limitations text[] NOT NULL,                                 -- I5
  gate_trace jsonb NOT NULL, rules_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),

  CHECK ((direction = 'forward' AND claim_id IS NOT NULL)
      OR (direction = 'reverse' AND audit_entity_id IS NOT NULL AND claim_id IS NULL)),

  CONSTRAINT i5_limitations CHECK (cardinality(limitations) >= 1),
  CONSTRAINT taxonomy_codes_valid CHECK (
      ref.codes_valid(taxonomy_version, 'limitation', limitations)
      AND ref.codes_valid(taxonomy_version, 'unmet_condition', unmet_conditions)
      AND ref.codes_valid(taxonomy_version, 'ambiguity_basis', ambiguity_basis)),

  -- C9: the "insufficient_evidence"/"ambiguous_disclosure" verdicts must each name a
  -- reason (G5 "الإحجام حكم له سبب"); direct/potential are governed by i1_direct/
  -- potential_gate below, consistent/missing have their own gates.
  CONSTRAINT insufficient_reason CHECK (verdict <> 'insufficient_evidence' OR cardinality(unmet_conditions) >= 1),
  CONSTRAINT ambiguous_basis    CHECK (verdict <> 'ambiguous_disclosure'  OR cardinality(ambiguity_basis) >= 1),

  -- C10: direction='reverse' can only ever produce missing_disclosure/ambiguous_disclosure.
  CONSTRAINT reverse_kinds CHECK (direction = 'forward' OR verdict IN ('missing_disclosure', 'ambiguous_disclosure')),

  -- I1 + I4 + I13 + I16 + C2 + C3 + C4 + C5 + C7 as one DB constraint.
  -- NOTE on the NULL trap (CLAUDE.md / Analysis 4 §6.3): a boolean column being
  -- NULL makes a bare `AND` expression evaluate to NULL, and NULL in a CHECK
  -- constraint PASSES (is not treated as a violation) unless wrapped in
  -- `IS TRUE`. Every gate CHECK below ends the whole parenthesized boolean
  -- expression in `IS TRUE` for exactly this reason — this is tested explicitly
  -- in apps/api/tests/db/test_invariants.py (insert a row with every other
  -- gate fact correct but one boolean NULL, expect REJECTION, not silent pass).
  CONSTRAINT i1_direct CHECK (verdict <> 'direct_contradiction' OR (
      direction = 'forward' AND ceiling = 'direct'
      AND llm_proposed = 'direct' AND g_relation = 'CONTRADICTS'
      AND g_quote_verified AND g_quote_method IN ('exact', 'normalized_exact')
      AND g_required_level BETWEEN 1 AND 3 AND g_max_evidence_level >= g_required_level
      AND g_entity_confidence IN ('documented', 'verified') AND g_condition_satisfied
      AND g_exceptions_ruled_out AND g_runs_reproduced >= 2
      AND g_verifiability IN ('A', 'B') AND cardinality(unmet_conditions) = 0
      AND (NOT g_purpose_bound OR g_purpose_attribution = 2)) IS TRUE),

  CONSTRAINT potential_gate CHECK (verdict <> 'potential_inconsistency' OR (
      direction = 'forward' AND ceiling >= 'potential' AND g_relation = 'CONTRADICTS'
      AND g_quote_verified
      AND g_required_level BETWEEN 1 AND 3 AND g_max_evidence_level >= g_required_level
      AND g_entity_confidence IN ('documented', 'verified') AND g_condition_satisfied
      AND g_verifiability IN ('A', 'B') AND cardinality(unmet_conditions) >= 1) IS TRUE),

  CONSTRAINT consistent_gate CHECK (verdict <> 'consistent' OR (
      direction = 'forward' AND g_verifiability IN ('A', 'B')
      AND g_relation IN ('COVERED_BY', 'UNRELATED') AND g_condition_satisfied
      AND g_states_complete AND g_min_state_runs >= 2
      AND cardinality(unmet_conditions) = 0) IS TRUE),

  CONSTRAINT missing_gate CHECK (verdict <> 'missing_disclosure' OR (
      direction = 'reverse' AND g_max_evidence_level >= 1
      AND g_entity_confidence IN ('documented', 'verified')
      AND (g_disclosure_expected OR g_max_evidence_level >= 2)
      AND g_runs_reproduced >= 2 AND g_cover_status = 'none') IS TRUE),

  CONSTRAINT i13_consistent CHECK (verdict <> 'consistent' OR g_verifiability IN ('A', 'B')));

CREATE UNIQUE INDEX verdict_one_per_claim  ON core.verdicts (audit_id, claim_id) WHERE direction = 'forward';
CREATE UNIQUE INDEX verdict_one_per_entity ON core.verdicts (audit_id, audit_entity_id) WHERE direction = 'reverse';
CREATE INDEX ON core.verdicts (audit_id, verdict);

CREATE TABLE core.verdict_evidence (
  verdict_id uuid NOT NULL REFERENCES core.verdicts,
  event_id bigint NOT NULL,                    -- FK to evid.events added in 0003
  role text NOT NULL CHECK (role IN ('supporting', 'reproduction', 'counter')),
  PRIMARY KEY (verdict_id, event_id, role));

CREATE TABLE core.verdict_legal_refs (         -- layer 3: snapshot of the official excerpt
  verdict_id uuid NOT NULL REFERENCES core.verdicts, legal_ref_id uuid NOT NULL REFERENCES ref.legal_refs,
  topic_id text NOT NULL, excerpt_snapshot text NOT NULL,
  PRIMARY KEY (verdict_id, legal_ref_id));

CREATE TABLE core.human_reviews (              -- adds a record, never edits the verdict (G8/I9)
  review_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  verdict_id uuid NOT NULL REFERENCES core.verdicts,
  state text NOT NULL CHECK (state IN ('confirmed', 'rejected', 'amended')),
  -- C12 (Analysis 5 §6.13): new taxonomy kind 'review_reason', six closed codes.
  -- Source: packages/schemas/src/schema/taxonomy/review-reason-codes.schema.json
  -- (added in this phase — see doc/DECISIONS.md#D-ENG-B3-REVIEWREASON). Enforced
  -- by a direct CHECK (not ref.codes_valid) because human_reviews carries no
  -- taxonomy_version column of its own, matching how several B2 taxonomies
  -- with x_taxonomy.kind=null are enforced (e.g. charset_class, source_kind).
  reason_code text CHECK (reason_code IS NULL OR reason_code IN (
      'quote_out_of_context', 'entity_misidentified', 'exception_applies',
      'capture_artifact', 'understated', 'other')),
  comment text, amended_note text,
  reviewer_id uuid NOT NULL REFERENCES core.users, created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON core.human_reviews (verdict_id, created_at DESC);

CREATE TABLE core.observations (               -- I18: no FK from here to verdicts/matches, or back
  observation_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  type text NOT NULL, payload jsonb NOT NULL,
  limitations text[] NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON core.observations (audit_id, type);

CREATE TABLE core.coverage (                   -- fractions, never a composite score (I6)
  audit_id       uuid NOT NULL REFERENCES core.audits,
  metric         text NOT NULL CHECK (metric IN ('claim', 'event', 'identity')),
  scope          text NOT NULL CHECK (scope IN ('all', 'zero_action')),
  verif_class    char(1) CHECK (verif_class IN ('A', 'B', 'C', 'D')),
  num            integer NOT NULL,
  den            integer NOT NULL,
  detail         jsonb   NOT NULL DEFAULT '{}',
  ruleset_version text   NOT NULL,
  CONSTRAINT fraction_valid CHECK ((num >= 0 AND den >= 0 AND num <= den) IS TRUE),
  CONSTRAINT claim_scope    CHECK ((metric <> 'claim' OR scope = 'all') IS TRUE));
CREATE UNIQUE INDEX coverage_uq ON core.coverage
  (audit_id, metric, scope, COALESCE(verif_class, '-'));

CREATE TABLE core.graph_nodes (
  node_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  kind text NOT NULL CHECK (kind IN ('claim', 'event', 'entity', 'session', 'document', 'verdict',
                                     'artifact', 'legal_ref', 'limitation', 'observation')),
  ref_id text NOT NULL, label text,
  UNIQUE (audit_id, kind, ref_id));

CREATE TABLE core.graph_edges (
  edge_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL REFERENCES core.audits,
  src uuid NOT NULL REFERENCES core.graph_nodes, dst uuid NOT NULL REFERENCES core.graph_nodes,
  type text NOT NULL CHECK (type IN ('QUOTED_FROM', 'OBSERVED_IN', 'SENT_TO', 'INITIATED_BY', 'IDENTIFIED_AS',
        'SUPPORTS', 'CONTRADICTS', 'COVERED_BY', 'LIMITED_BY', 'RELEVANT_TO', 'REPRODUCED_IN')),
  props jsonb NOT NULL DEFAULT '{}',
  UNIQUE (audit_id, src, dst, type));
CREATE INDEX ON core.graph_edges (audit_id, src, type);
CREATE INDEX ON core.graph_edges (audit_id, dst, type);

CREATE TABLE core.manifests (
  audit_id uuid PRIMARY KEY REFERENCES core.audits,
  manifest jsonb NOT NULL, manifest_sha256 bytea NOT NULL CHECK (octet_length(manifest_sha256) = 32));

CREATE TABLE core.reports (
  report_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  audit_id uuid NOT NULL REFERENCES core.audits,
  format text NOT NULL CHECK (format IN ('json', 'html', 'pdf', 'bundle')),
  storage_key text NOT NULL, sha256 bytea NOT NULL, template_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now());
