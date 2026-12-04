-- B33 scanner-fix: `evid.value_observations.entropy_millibits` (and
-- `value_len`, same unit-overflow family) were declared `int` (int4, max
-- ~2.147e9). `entropy_millibits = round(shannon_entropy_bits(data) *
-- len(data) * 1000)` (packages/tibyan-common/tibyan_common/entropy.py)
-- overflows int4 for any single real captured value above roughly 256 KB
-- at max entropy (8 bits/byte) -- a real, observed value on a real site
-- (not a lab fixture), confirmed by `.local-run/agent_api.log`:
--   psycopg.errors.NumericValueOutOfRange: integer out of range
-- raised from `apps/api/tibyan/adapters/db/evidence_ingest.py::insert_browser_capture`
-- while handling a real `/jobs/{id}/complete` POST. That unhandled
-- exception is what crashed the agent_api request thread mid-response,
-- which is what the scanner observed as
-- `http.client.RemoteDisconnected: Remote end closed connection without response`.
--
-- Fix: widen both columns to `bigint` (int8, max ~9.2e18) -- comfortably
-- beyond any realistic captured-value size -- so a legitimately large
-- captured value is stored, never rejected by the schema. No existing rows
-- are narrowed; this is a pure widen, safe under I9 (evid is append-only,
-- this is DDL on the column type, not a data rewrite of any existing row's
-- *value*).
-- `evid.v_cookies`/`evid.v_storage_items` (0003_evid.sql) are plain
-- `SELECT *` rule views over this table -- Postgres refuses `ALTER COLUMN
-- ... TYPE` while any view's rule still depends on the column, so both
-- must be dropped and recreated around the two ALTERs (identical
-- definitions, no behavior change).
DROP VIEW evid.v_cookies;
DROP VIEW evid.v_storage_items;
ALTER TABLE evid.value_observations ALTER COLUMN value_len TYPE bigint;
ALTER TABLE evid.value_observations ALTER COLUMN entropy_millibits TYPE bigint;
CREATE VIEW evid.v_cookies AS SELECT * FROM evid.value_observations WHERE source_kind IN ('response_set_cookie', 'cookie_jar');
CREATE VIEW evid.v_storage_items AS SELECT * FROM evid.value_observations WHERE source_kind IN ('local_storage', 'session_storage');
-- Recreating a view resets its privileges -- re-apply the exact same GRANT
-- `0006_roles_and_grants.sql` already made (`tibyan_readonly` may SELECT
-- these two views, nothing more) so this migration is a pure schema widen
-- with zero privilege regression.
GRANT SELECT ON evid.v_cookies, evid.v_storage_items TO tibyan_readonly;
