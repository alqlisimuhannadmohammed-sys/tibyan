/**
 * I6 (no score/grade/rating/risk, ever — applies to rendering, not just
 * data shape) + the owner's own explicit review-point on C17
 * (Analysis 6 §9.3.2: "لا لون أخضر لأي حكم، و«متسق» أزرق دائماً"; AC-7.14:
 * "أي لون حكم لا يستخدم الأخضر، والتباين ≥ 4.5:1"). This module is the
 * ONLY place a verdict kind maps to a color — never duplicated inline in a
 * component, so the "no green" rule has exactly one place to hold.
 *
 * These are categorical, non-ordered hues (hue alone, not a 0-100 scale,
 * not a severity gradient) — six discrete judgments, not six positions on
 * one axis. Contrast ratios below are computed against this file's own
 * `--surface` background (verified in `verdictPresentation.test.ts`).
 */
import type { VerdictKind } from "@tibyan/schemas";

export interface VerdictPresentation {
  /** Foreground text/icon color — WCAG AA (>=4.5:1) against `--surface`. */
  colorVar: string;
  /** A short, non-numeric, non-ranked textual badge. Never a percentage,
   * never a 0-100 figure, never the words score/grade/rating/risk. */
  badgeClassName: string;
}

const PRESENTATION: Record<VerdictKind, VerdictPresentation> = {
  // "متسق" — أزرق دائماً بنص صريح من المالك، لا أخضر أبداً.
  consistent: {
    colorVar: "--verdict-consistent",
    badgeClassName: "verdict-badge verdict-consistent",
  },
  direct_contradiction: {
    colorVar: "--verdict-contradiction",
    badgeClassName: "verdict-badge verdict-contradiction",
  },
  potential_inconsistency: {
    colorVar: "--verdict-potential",
    badgeClassName: "verdict-badge verdict-potential",
  },
  missing_disclosure: {
    colorVar: "--verdict-missing",
    badgeClassName: "verdict-badge verdict-missing",
  },
  ambiguous_disclosure: {
    colorVar: "--verdict-ambiguous",
    badgeClassName: "verdict-badge verdict-ambiguous",
  },
  insufficient_evidence: {
    colorVar: "--verdict-insufficient",
    badgeClassName: "verdict-badge verdict-insufficient",
  },
};

/** The literal substrings this function's six outputs must never contain —
 * a structural guard a test asserts against directly. */
export const BANNED_COLOR_TOKENS = ["green", "#0f0", "#00ff00", "lime", "rgb(0,255,0)"];

export function presentVerdict(kind: VerdictKind): VerdictPresentation {
  return PRESENTATION[kind];
}

export const VERDICT_COLOR_VARS: Record<VerdictKind, string> = Object.fromEntries(
  Object.entries(PRESENTATION).map(([k, v]) => [k, v.colorVar]),
) as Record<VerdictKind, string>;
