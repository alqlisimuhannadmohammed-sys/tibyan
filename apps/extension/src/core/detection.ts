/**
 * EXT-01 (Analysis 6 §8.5) — pure, read-only detection logic. Deliberately
 * takes plain, already-extracted data (never `Document`/`Window` directly)
 * so it is testable with ordinary objects and so `src/content/detect.ts`
 * (the only file that ever touches the real DOM) stays a thin adapter that
 * extracts these shapes and calls straight back into this module — the
 * same `core/` (pure) vs. `adapters/`+`content/` (I/O) split CLAUDE.md
 * requires of the server (`domain` vs. `adapters`).
 *
 * I6 note: `DetectionConfidence` is a categorical label (`high`/`medium`/
 * `low`), never a 0-100 number — this is detection-heuristic confidence
 * about WHICH LINK IS THE POLICY, not a verdict judgment, but it still
 * never becomes a numeric "score" field, matching how `ref.entity_conf`
 * (`documented`/`verified`/`inferred`/`unknown`) is categorical on the
 * server for the same reason.
 */

import { etld1 } from "./etld1";
import { ALL_BANNER_PHRASES, ALL_POLICY_LINK_PHRASES, POLICY_HREF_HINTS } from "./lexicon";

export type DetectionConfidence = "high" | "medium" | "low";

export interface LinkCandidate {
  href: string;
  text: string;
  inFooter: boolean;
  hreflang?: string | null;
}

export interface PolicyCandidate {
  href: string;
  text: string;
  confidence: DetectionConfidence;
}

/** Normalizes link text the same loose way for every phrase comparison —
 * case-insensitive, collapsed whitespace, no leading/trailing punctuation.
 * Not N1-N7 (that normalization is for Arabic claim text on the server;
 * this is a much smaller "does this link text look like a policy label"
 * comparison). */
function normalizeText(s: string): string {
  return s.trim().toLowerCase().replace(/\s+/g, " ");
}

function matchesAnyPhrase(text: string, phrases: readonly string[]): string | null {
  const normalized = normalizeText(text);
  for (const phrase of phrases) {
    if (normalized.includes(phrase.toLowerCase())) {
      return phrase;
    }
  }
  return null;
}

function hrefLooksLikePolicy(href: string): boolean {
  const lower = href.toLowerCase();
  return POLICY_HREF_HINTS.some((hint) => lower.includes(hint));
}

/**
 * Ranks every candidate the content script found by link text and/or href.
 * §8.5's own stated limits apply: dynamically-loaded content may be
 * missed, and this never guesses a fallback path when no candidate
 * matches — absence is reported as absence, not papered over.
 */
export function findPolicyCandidates(links: readonly LinkCandidate[]): PolicyCandidate[] {
  const candidates: PolicyCandidate[] = [];
  for (const link of links) {
    const textMatch = matchesAnyPhrase(link.text, ALL_POLICY_LINK_PHRASES);
    const hrefMatch = hrefLooksLikePolicy(link.href);
    if (!textMatch && !hrefMatch) {
      continue;
    }
    let confidence: DetectionConfidence = "low";
    if (textMatch && link.inFooter) {
      confidence = "high";
    } else if (textMatch || (hrefMatch && link.inFooter)) {
      confidence = "medium";
    }
    candidates.push({ href: link.href, text: link.text, confidence });
  }
  // Footer + exact-phrase matches first, then the rest — stable order
  // (never re-sorts equal-confidence items relative to DOM order).
  const rank: Record<DetectionConfidence, number> = { high: 0, medium: 1, low: 2 };
  return [...candidates].sort((a, b) => rank[a.confidence] - rank[b.confidence]);
}

export interface BannerHint {
  found: boolean;
  matchedPhrase: string | null;
}

/**
 * Text-only scan (§8.5: "كشف نصي فقط، لا نقر") over every text node this
 * page's content script could read, INCLUDING same-origin/open-shadow-DOM
 * text the caller already flattened into this list — a banner inside a
 * cross-origin `<iframe>` is a disclosed, unavoidable miss (§8.5's own
 * limitation), never silently assumed absent vs. present.
 */
export function detectBannerHint(textNodes: readonly string[]): BannerHint {
  for (const text of textNodes) {
    const match = matchesAnyPhrase(text, ALL_BANNER_PHRASES);
    if (match) {
      return { found: true, matchedPhrase: match };
    }
  }
  return { found: false, matchedPhrase: null };
}

export interface ResourceEntryLike {
  name: string; // absolute URL, as `PerformanceResourceTiming.name` reports it
  initiatorType?: string;
}

export interface DomainSighting {
  host: string;
  etld1: string;
}

export interface ObservedDomainsResult {
  domains: DomainSighting[];
  truncated: boolean;
}

/**
 * §8.5's third row: "رؤية أولية للنطاقات" from
 * `performance.getEntriesByType('resource')` — THIS PAGE, AFTER LOAD, only.
 * Never a cross-page/history view (X6). De-duplicated by eTLD+1 (not by
 * exact host — Analysis 6 names the output as eTLD+1-shaped domains, same
 * level `evid.events.target_etld1` uses server-side, so the extension and
 * the real scanner report "external domains" at the same granularity).
 * `maxEntries` models the browser's own bounded Resource Timing buffer
 * (§8.5: "ذاكرة المؤقت محدودة، وقد تفوت مبكراً") — exceeding it sets
 * `truncated`, never silently drops entries without saying so.
 */
export function observedExternalDomains(
  entries: readonly ResourceEntryLike[],
  pageOrigin: string,
  maxEntries = 500,
): ObservedDomainsResult {
  const truncated = entries.length > maxEntries;
  const slice = truncated ? entries.slice(0, maxEntries) : entries;
  let pageHost: string;
  try {
    pageHost = new URL(pageOrigin).hostname;
  } catch {
    pageHost = pageOrigin;
  }
  const pageEtld1 = etld1(pageHost);
  const seen = new Map<string, DomainSighting>();
  for (const entry of slice) {
    let host: string;
    try {
      host = new URL(entry.name).hostname;
    } catch {
      continue;
    }
    const domainEtld1 = etld1(host);
    if (domainEtld1 === pageEtld1) {
      continue; // first-party, not an "external" domain
    }
    if (!seen.has(domainEtld1)) {
      seen.set(domainEtld1, { host, etld1: domainEtld1 });
    }
  }
  return { domains: [...seen.values()], truncated };
}
