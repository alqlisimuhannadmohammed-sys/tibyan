-- 0001_ref.sql — Foundations and vocabularies (ref schema).
-- Hand-written SQL (CLAUDE.md: no Alembic autogenerate — triggers/CHECKs/partial
-- indexes are not safely produced by diffing tools). Source: Analysis/Detailed
-- Analysis 3.txt §4.5.2, with corrections C1-C20 applied directly (see
-- doc/DECISIONS.md#D-ENG-B3-*) instead of as later ALTERs, per task instruction
-- to avoid rework.
--
-- Corrections baked in here (vs. the original §4.5.2 draft):
--   * ref.match_relation type added (C7, Analysis 5 §6.13) for core.verdicts.g_relation.
--   * ref.taxonomy_terms.kind CHECK extended with 'unmet_condition' (C4/§5.13,
--     C7/§6.13), 'capture_failure' (§5.13), 'ambiguity_basis' (C9/§6.13) — on
--     top of the original 11 kinds — for 14 kinds total, matching every
--     taxonomy/*.schema.json file whose x_taxonomy.kind is non-null.
--   * ref.entity_categories(code, label_ar, label_en, disclosure_expected)
--     (C4, Analysis 4 §5.14 patch note + Analysis 4 §5.7) — a dedicated table,
--     not a ref.taxonomy_terms row, matching entity-category.schema.json's
--     own x_taxonomy.backing note.
--   * ref.category_recipient_map(category, recipient_type) (C4) — deterministic
--     mapping used by the gate's matches_recipient rule (Analysis 5 §6.4).
--   * ref.predicate_specs(predicate_id, required_level, states_rule,
--     allowed_classes) (C4) — only the five rows explicitly sourced from
--     Analysis 4 §5.3(e) are seeded in 0007; the rest of
--     testable-predicates.schema.json's ten codes are deliberately left
--     unseeded (doc/OPEN_QUESTIONS.md), not invented.
--   * ref.entities.category now REFERENCES ref.entity_categories(code) — closes
--     a gap parallel to doc/OPEN_QUESTIONS.md#11 (a text column described as a
--     closed list in prose but unenforced in the published §4.5.2 draft).

CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS ref;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS evid;
CREATE SCHEMA IF NOT EXISTS ops;

-- ===== Closed PostgreSQL enum types (changing these = a deliberate migration) =====
CREATE TYPE ref.verdict_kind AS ENUM (
  'direct_contradiction', 'potential_inconsistency', 'missing_disclosure',
  'ambiguous_disclosure', 'consistent', 'insufficient_evidence');
CREATE TYPE ref.verdict_ceiling AS ENUM ('insufficient', 'potential', 'direct');  -- order matters
CREATE TYPE ref.consent_state AS ENUM (
  'before', 'after_reject', 'reload_after_reject', 'after_accept', 'after_withdraw');
CREATE TYPE ref.entity_conf AS ENUM ('unknown', 'inferred', 'documented', 'verified');
CREATE TYPE ref.verif_class AS ENUM ('A', 'B', 'C', 'D');
CREATE TYPE ref.event_type AS ENUM (
  'REQUEST', 'COOKIE_SET', 'STORAGE_WRITE', 'SCRIPT_LOAD', 'PIXEL',
  'REDIRECT', 'WEBSOCKET', 'FP_API_CALL', 'BANNER_EVENT');
CREATE TYPE ref.party_relation AS ENUM ('third_party', 'first_party', 'first_party_cname', 'unknown');
CREATE TYPE ref.identifier_class AS ENUM (
  'PERSISTENT_USER_ID', 'SESSION_ID', 'SECURITY_TOKEN', 'CONSENT_RECORD',
  'LOAD_BALANCER', 'PREFERENCE', 'UNKNOWN_HIGH_ENTROPY', 'NOT_IDENTIFIER');
CREATE TYPE ref.audit_status AS ENUM (
  'queued', 'running', 'completed', 'completed_with_limitations', 'failed', 'canceled');
-- C7 (Analysis 5 §6.13): used by core.matches.relation (text CHECK, forward direction)
-- and by core.verdicts.g_relation (this enum type) — same vocabulary, two enforcement
-- mechanisms on two columns, exactly as documented in match-relation.schema.json.
CREATE TYPE ref.match_relation AS ENUM ('CONTRADICTS', 'COVERED_BY', 'EXCEEDS', 'UNRELATED', 'INDETERMINATE');

-- ===== Exported closed vocabularies (I17) =====
CREATE TABLE ref.taxonomy_versions (
  version text PRIMARY KEY,
  released_at timestamptz NOT NULL DEFAULT now(),
  notes text);

CREATE TABLE ref.taxonomy_terms (
  version  text NOT NULL REFERENCES ref.taxonomy_versions,
  kind     text NOT NULL CHECK (kind IN (
           'data_category', 'action', 'purpose', 'recipient_type', 'condition',
           'modality', 'vagueness', 'limitation', 'predicate', 'observation_type',
           'banner_outcome', 'unmet_condition', 'capture_failure', 'ambiguity_basis')),
  code     text NOT NULL,
  label_ar text NOT NULL,
  label_en text NOT NULL,
  deprecated boolean NOT NULL DEFAULT false,
  PRIMARY KEY (version, kind, code));

-- Stable because taxonomy_terms rows are append-only within one version (see 0004).
CREATE FUNCTION ref.codes_valid(v text, k text, codes text[]) RETURNS boolean
LANGUAGE sql STABLE AS $$
  SELECT NOT EXISTS (SELECT 1 FROM unnest(codes) c
    WHERE NOT EXISTS (SELECT 1 FROM ref.taxonomy_terms t
                      WHERE t.version = v AND t.kind = k AND t.code = c))
$$;

-- ===== Entity categories (C4) — dedicated table, not a taxonomy_terms row =====
CREATE TABLE ref.entity_categories (
  code text PRIMARY KEY,
  label_ar text NOT NULL,
  label_en text NOT NULL,
  disclosure_expected boolean NOT NULL DEFAULT true);

-- Deterministic category -> recipient_type mapping (Analysis 4 §5.7, C4).
-- recipient_type values are validated against ref.taxonomy_terms(kind='recipient_type')
-- by a trigger-time check in 0004 (no FK, since taxonomy_terms' key also includes version).
CREATE TABLE ref.category_recipient_map (
  category text NOT NULL REFERENCES ref.entity_categories,
  recipient_type text NOT NULL,
  PRIMARY KEY (category, recipient_type));

-- Predicate assignment specs (C4). Only rows explicitly sourced from
-- Analysis 4 §5.3(e) are seeded (0007) — see doc/OPEN_QUESTIONS.md for the
-- remaining testable-predicates codes left without a spec row.
CREATE TABLE ref.predicate_specs (
  predicate_id text PRIMARY KEY,
  required_level smallint CHECK (required_level BETWEEN 1 AND 3),
  states_rule text[] NOT NULL DEFAULT '{}',
  allowed_classes text[] NOT NULL DEFAULT '{}');

-- ===== Entity registry =====
CREATE TABLE ref.entities (
  entity_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  slug text UNIQUE NOT NULL,
  owner_company text, service_name text, service_type text,
  category text NOT NULL REFERENCES ref.entity_categories,
  purpose_attribution smallint NOT NULL DEFAULT 0 CHECK (purpose_attribution BETWEEN 0 AND 2),  -- PA0..PA2
  purpose_basis text,
  role_hint text NOT NULL DEFAULT 'unknown',
  owner_country char(2),
  confidence ref.entity_conf NOT NULL,
  aliases_ar text[] NOT NULL DEFAULT '{}', aliases_en text[] NOT NULL DEFAULT '{}',
  last_verified_at timestamptz,
  synthetic boolean NOT NULL DEFAULT false,
  CHECK (purpose_attribution < 2 OR purpose_basis IS NOT NULL),
  CHECK (confidence IN ('unknown', 'inferred') OR last_verified_at IS NOT NULL));

CREATE TABLE ref.entity_domains (
  entity_id uuid NOT NULL REFERENCES ref.entities ON DELETE CASCADE,
  etld1 text NOT NULL, host_pattern text,
  PRIMARY KEY (entity_id, etld1));
CREATE INDEX ON ref.entity_domains (etld1);

CREATE TABLE ref.entity_sources (
  entity_id uuid NOT NULL REFERENCES ref.entities ON DELETE CASCADE,
  source_name text NOT NULL, license text NOT NULL, url text NOT NULL, retrieved_at timestamptz NOT NULL,
  PRIMARY KEY (entity_id, source_name));

-- array_to_string() is STABLE in PostgreSQL's own catalog (provolatile='s'),
-- not IMMUTABLE — confirmed by actually running the literal CREATE INDEX from
-- Analysis 3 §4.5.2 against a real server: it fails with "functions in index
-- expression must be marked IMMUTABLE". A thin SQL wrapper explicitly declared
-- IMMUTABLE fixes this without changing the indexed expression's meaning
-- (array contents are fixed at write time; this is exactly the documented safe
-- use case for overriding the catalog's conservative default).
CREATE FUNCTION ref.immutable_array_to_string(text[], text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$ SELECT array_to_string($1, $2) $$;

CREATE INDEX entities_alias_trgm ON ref.entities
  USING gin ((ref.immutable_array_to_string(aliases_ar || aliases_en, ' ')) gin_trgm_ops);
-- Deferred trigger (documented, not yet implemented — matches Analysis 3's own
-- "trigger مؤجّل" note): confidence='verified' should require >= 2 independent
-- sources in entity_sources. Tracked in doc/OPEN_QUESTIONS.md, not invented here.

-- ===== Dictionaries =====
CREATE TABLE ref.param_dictionary (
  param_name text NOT NULL, scope_etld1 text NOT NULL DEFAULT '*',
  meaning_code text NOT NULL, data_category text NOT NULL,
  source text NOT NULL,
  PRIMARY KEY (param_name, scope_etld1));

CREATE TABLE ref.known_identifier_names (
  kind text NOT NULL CHECK (kind IN ('cookie', 'param', 'storage')),
  name_pattern text NOT NULL, class ref.identifier_class NOT NULL,
  entity_slug text, source text NOT NULL,
  PRIMARY KEY (kind, name_pattern));

-- ===== Regulatory layer (I3): manually entered from official texts only =====
CREATE TABLE ref.legal_topics (topic_id text PRIMARY KEY, label_ar text NOT NULL, description_ar text);

CREATE TABLE ref.legal_refs (
  legal_ref_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  law_name text NOT NULL, article_ref text NOT NULL,
  topic_id text NOT NULL REFERENCES ref.legal_topics,
  official_text_excerpt text NOT NULL,
  source_url text NOT NULL CHECK (source_url ~ '^https://'),
  verified_by text NOT NULL, verified_at date NOT NULL,
  applicability_note text, superseded_by uuid REFERENCES ref.legal_refs);

CREATE TABLE ref.topic_map (
  pattern_kind text NOT NULL CHECK (pattern_kind IN ('claim_type', 'event_pattern', 'observation_type')),
  pattern_code text NOT NULL, topic_id text NOT NULL REFERENCES ref.legal_topics,
  PRIMARY KEY (pattern_kind, pattern_code, topic_id));
