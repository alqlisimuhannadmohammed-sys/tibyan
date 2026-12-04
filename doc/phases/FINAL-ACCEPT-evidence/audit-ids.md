# FINAL-ACCEPT real audits — public URL (https://matted-remember-crushable.ngrok-free.dev)

All submitted with `mode=live`, `authorization.ack_version=2026-1-open-targets`
(open-targets mode), after the run_sessions/Playwright fix (D-ENG-B37-2/3).

| Target | Audit ID | Status | Claims | PDF |
|---|---|---|---|---|
| wikipedia.org (policy_url=foundation.wikimedia.org privacy policy) | `02c2e09c-0f2f-4d56-909d-888abbd68f97` | completed | 9 | `wikipedia-org-report.pdf` |
| moh.gov.sa (auto-discovered policy) | `4bb01c27-cd65-4f23-bc6a-2aac57bb6fc5` | completed | 24 | `moh-gov-sa-report.pdf` |
| iana.org (auto-discovered policy; ran solo, uncontended — the clean timing baseline) | `5a9ea9e2-2b65-47b5-a79d-309066cab90a` | completed | 20 | `iana-org-report.pdf` |
| example.com (genuinely has no privacy policy) | `41568771-d4da-4eb3-a510-4cc29492b0da` | failed (`policy_not_found`/`no_link`, friendly recovery UI) | 0 | not built |

SSRF re-proofs (after the fix), same public URL:
- `411d6b3b-864d-4dce-b16c-c80006e5bb4c` (192.168.1.1) — failed, `target_forbidden`/`blocked`
- `e6ad020e-7ea0-49be-8c32-d01d8ae27fb9` (169.254.169.254) — failed, `target_forbidden`/`blocked`
- `4dcfbd5b-e68b-4e6a-972c-a4d152f99810` (127.0.0.1) — failed, `target_forbidden`/`blocked`
