# VERDICT-POWER-5 — rollback decision

Circuit-breaker fixes (a/b/c) worked as intended: `llm_provider_circuit_open` fired only once
(groq, after a real `LLMQuotaExceededError`, not a deadline error), never cascaded to all four
providers. But bounded concurrency (4) still only reached **2 of 13 segments analysed** on a live
facebook.com re-run (audit `386de245-5c14-45d9-87de-db9adabff349`, 180s total) — below the
owner's 4/13 rollback threshold.

Worker-log evidence: `LLMDeadlineExceededError` still appears for deepseek/gemini/grok throughout
the run (not just at the very end), meaning the shared 90s stage deadline is exhausted well before
most segments get a real chance — four concurrent threads hitting the same few real providers does
not multiply real throughput when the providers themselves are the bottleneck (grok/groq genuinely
slow or quota-thin today).

**Rolled back**: `EXTRACTION_MAX_PARALLEL_SEGMENTS` 4 → 1 (sequential, the pre-VERDICT-POWER-4
value). Circuit-breaker fixes (a/b/c) are kept — they are independently correct and did not cause
the regression.

**Root cause of low per-provider throughput remains open** — not fixed this pass. Likely needs:
measuring real per-provider latency under load, and/or reducing per-segment prompt size, rather
than more concurrency against the same rate-limited providers.
