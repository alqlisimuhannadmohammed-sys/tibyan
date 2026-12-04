-- B33c/I14: the real `sa_visitor_v1` observation-window outcome
-- (`tibyan_scanner.capture.browser_session.run_browser_session`'s own
-- min/quiet/max loop) for each captured session -- additive columns only,
-- no existing column touched, same append-only `evid` discipline as the
-- rest of this schema.
ALTER TABLE evid.sessions
  ADD COLUMN observation_window_ms int,
  ADD COLUMN observation_window_capped boolean NOT NULL DEFAULT false;
