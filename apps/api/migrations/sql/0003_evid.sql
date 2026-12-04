-- 0003_evid.sql — Observed evidence (evid schema), append-only, plus the
-- deferred cross-schema FKs from 0002 and the hash chain tables.
-- Source: Analysis/Detailed Analysis 3.txt §4.5.4.
--
-- General rule (unchanged from the analysis): every evid.* table carries
-- audit_id and row_hash bytea(32), computed by the ingest service from the
-- *semantic* columns (not surrogate keys) using the canonical encoding
-- (RFC 8785 subset: sorted keys, no whitespace, UTF-8, integers only) with a
-- domain separator "tibyan/v1/<table>\n". See doc/spec/canonical-hash.md
-- (written in this phase, apps/api/tibyan/adapters/db/canonical_hash.py).
--
-- Corrections applied directly:
--   C6  evid.documents.detail jsonb — policy-discovery trace (Analysis 4 §5.14).
--   OPEN_QUESTIONS.md#11 (closed): evid.sessions.banner_outcome and
--   evid.value_observations.charset_class get real CHECK (...) lists matching
--   taxonomy/banner-outcomes.schema.json and taxonomy/charset-class.schema.json
--   byte-for-byte (same codes, same casing), not left as plain `text NOT NULL`.

CREATE TABLE evid.documents (
  document_id uuid PRIMARY KEY, audit_id uuid NOT NULL REFERENCES core.audits,
  kind text NOT NULL CHECK (kind IN ('privacy_policy', 'cookie_policy', 'other')),
  source text NOT NULL CHECK (source IN ('auto_discovered', 'user_url', 'user_text', 'lens')),
  url text, final_url text, fetched_at timestamptz NOT NULL, http_status int, content_type text,
  lang text NOT NULL CHECK (lang IN ('ar', 'en', 'mixed', 'other')),
  extraction_method text NOT NULL, node_id uuid,
  sha256_raw bytea, raw_artifact_id uuid,
  text_original text NOT NULL, sha256_text bytea NOT NULL,
  detail jsonb NOT NULL DEFAULT '{}',                           -- C6: policy-discovery trace
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32),
  CONSTRAINT text_hash_matches CHECK (sha256_text = sha256(convert_to(text_original, 'UTF8'))),
  UNIQUE (document_id, audit_id));

CREATE TABLE evid.sessions (
  session_id uuid PRIMARY KEY, audit_id uuid NOT NULL REFERENCES core.audits,
  job_id uuid NOT NULL, node_id uuid NOT NULL,
  flow text NOT NULL CHECK (flow IN ('baseline', 'reject', 'accept', 'partial')),
  repetition_no smallint NOT NULL DEFAULT 1,                     -- C1: reject#1/reject#2 (and later accept#2)
  profile_id text NOT NULL, browser_version text NOT NULL, user_agent text NOT NULL,
  started_at timestamptz NOT NULL, ended_at timestamptz,
  status text NOT NULL CHECK (status IN ('captured', 'failed')),
  failure_code text CHECK (failure_code IS NULL OR failure_code IN (
      'dns_failure', 'tls_error', 'connection_reset', 'http_blocked', 'bot_wall',
      'nav_timeout', 'target_forbidden', 'browser_crash', 'out_of_memory',
      'agent_error', 'schema_invalid')),
  banner_outcome text NOT NULL CHECK (banner_outcome IN (
      'NO_BANNER', 'BANNER_FOUND_REJECT_OK', 'BANNER_FOUND_NO_REJECT_BUTTON',
      'BANNER_FOUND_REJECT_NEEDS_SETTINGS', 'AUTOMATION_FAILED', 'BANNER_BLOCKED_BY_BOT_WALL')),
  banner_info jsonb NOT NULL DEFAULT '{}',
  zero_window_start_ms int NOT NULL DEFAULT 0, zero_window_end_ms int,
  input_actions_in_zero_window int NOT NULL DEFAULT 0,
  egress_country char(2), egress_asn int,
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32),
  CONSTRAINT i14_zero_window CHECK (input_actions_in_zero_window = 0),
  UNIQUE (session_id, audit_id), UNIQUE (audit_id, flow, repetition_no));

CREATE TABLE evid.events (
  event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL, session_id uuid NOT NULL,
  seq int NOT NULL,                            -- assigned by the agent; part of row_hash (event_id is not)
  t_ms int NOT NULL CHECK (t_ms >= 0),
  consent_state ref.consent_state NOT NULL,
  in_zero_window boolean NOT NULL,
  trigger_kind text NOT NULL,
  interaction_level text NOT NULL CHECK (interaction_level IN ('none', 'passive', 'active')),
  type ref.event_type NOT NULL, method text, resource_type text,
  url_scheme text, target_host text NOT NULL, target_etld1 text NOT NULL,
  path_redacted text, query_param_names text[] NOT NULL DEFAULT '{}',
  remote_ip inet, cname_chain text[],
  initiator_chain jsonb NOT NULL DEFAULT '[]',
  payload_status text NOT NULL CHECK (payload_status IN ('readable', 'unreadable', 'not_captured', 'blocked')),
  body_field_names text[] NOT NULL DEFAULT '{}',
  client_blocked boolean NOT NULL DEFAULT false,
  detail jsonb NOT NULL DEFAULT '{}',
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32),
  FOREIGN KEY (session_id, audit_id) REFERENCES evid.sessions (session_id, audit_id),
  CONSTRAINT zero_window_no_active CHECK (NOT in_zero_window OR interaction_level <> 'active'),
  UNIQUE (session_id, seq));
CREATE INDEX ON evid.events (audit_id, target_etld1);
CREATE INDEX ON evid.events (audit_id, consent_state, type);
CREATE INDEX ON evid.events (session_id, t_ms);
CREATE INDEX ON evid.events (audit_id) WHERE in_zero_window;         -- zero-action egress

CREATE TABLE evid.value_observations (         -- cookies/storage/params: attributes only, no values (I7)
  vo_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL, session_id uuid NOT NULL,
  source_kind text NOT NULL CHECK (source_kind IN ('request_query', 'request_header', 'request_body',
      'response_set_cookie', 'cookie_jar', 'local_storage', 'session_storage')),
  event_id bigint REFERENCES evid.events, snapshot_label text, seq int NOT NULL,
  name text NOT NULL, scope_host text,
  value_fp bytea NOT NULL CHECK (octet_length(value_fp) = 16),
  value_len int NOT NULL, entropy_millibits int NOT NULL,
  charset_class text NOT NULL CHECK (charset_class IN (
      'digits', 'hex', 'base64url', 'alnum', 'mixed', 'other')),
  attrs jsonb NOT NULL DEFAULT '{}',           -- domain/path/secure/httponly/samesite/expires
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32),
  FOREIGN KEY (session_id, audit_id) REFERENCES evid.sessions (session_id, audit_id),
  UNIQUE (session_id, seq));
CREATE INDEX ON evid.value_observations (audit_id, value_fp);        -- two-session + sync test
CREATE INDEX ON evid.value_observations (event_id);
CREATE VIEW evid.v_cookies AS SELECT * FROM evid.value_observations WHERE source_kind IN ('response_set_cookie', 'cookie_jar');
CREATE VIEW evid.v_storage_items AS SELECT * FROM evid.value_observations WHERE source_kind IN ('local_storage', 'session_storage');

CREATE TABLE evid.input_actions (              -- proof of I14: every input we made
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  audit_id uuid NOT NULL, session_id uuid NOT NULL, seq int NOT NULL, t_ms int NOT NULL,
  kind text NOT NULL, target_desc text,
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32),
  FOREIGN KEY (session_id, audit_id) REFERENCES evid.sessions (session_id, audit_id),
  UNIQUE (session_id, seq));

CREATE TABLE evid.artifacts (
  artifact_id uuid PRIMARY KEY, audit_id uuid NOT NULL REFERENCES core.audits, session_id uuid,
  kind text NOT NULL CHECK (kind IN ('har_redacted', 'screenshot', 'dom_snapshot', 'policy_html', 'consent_ui_snapshot')),
  storage_backend text NOT NULL, storage_key text NOT NULL,
  sha256 bytea NOT NULL CHECK (octet_length(sha256) = 32), size_bytes bigint NOT NULL, media_type text NOT NULL,
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32));

CREATE TABLE evid.artifact_lifecycle (         -- state changes here, never on artifacts itself
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, artifact_id uuid NOT NULL REFERENCES evid.artifacts,
  action text NOT NULL CHECK (action IN ('created', 'verified', 'body_deleted', 'legal_takedown')),
  reason text, actor text NOT NULL, at timestamptz NOT NULL DEFAULT now());

CREATE TABLE evid.capture_receipts (
  job_id uuid PRIMARY KEY, audit_id uuid NOT NULL REFERENCES core.audits, node_id uuid NOT NULL,
  bundle_sha256 bytea NOT NULL, signature bytea NOT NULL, key_id text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  row_hash bytea NOT NULL CHECK (octet_length(row_hash) = 32));

-- R3 (deferred, not built in R1/B3): evid.lens_submissions / evid.lens_events —
-- structurally separate tables from events (I11): qarina never reads them when
-- computing gate facts, they are shown only alongside the verdict. Matches
-- Analysis 3's own deferral note; see doc/OPEN_QUESTIONS.md for the tracking item.

-- ===== Hash chain =====
CREATE TABLE evid.chain_heads (audit_id uuid PRIMARY KEY REFERENCES core.audits, last_seq bigint NOT NULL, last_hash bytea NOT NULL);
CREATE TABLE evid.ledger (
  audit_id uuid NOT NULL REFERENCES core.audits, seq bigint NOT NULL,
  record_kind text NOT NULL, record_ref text NOT NULL,
  record_hash bytea NOT NULL CHECK (octet_length(record_hash) = 32),
  prev_hash   bytea NOT NULL CHECK (octet_length(prev_hash) = 32),
  chain_hash  bytea NOT NULL CHECK (octet_length(chain_hash) = 32),
  appended_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (audit_id, seq));

-- Deferred cross-schema FKs from 0002 (evid.* did not exist yet when 0002 ran).
ALTER TABLE core.event_analysis ADD FOREIGN KEY (event_id) REFERENCES evid.events;
ALTER TABLE core.identifier_findings ADD FOREIGN KEY (vo_id) REFERENCES evid.value_observations;
ALTER TABLE core.claims ADD FOREIGN KEY (document_id, audit_id) REFERENCES evid.documents (document_id, audit_id);
ALTER TABLE core.verdict_evidence ADD FOREIGN KEY (event_id) REFERENCES evid.events;
