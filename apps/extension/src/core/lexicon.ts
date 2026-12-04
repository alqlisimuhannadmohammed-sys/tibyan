/**
 * EXT-01 (Analysis 6 §8.5/§8.3.1): the closed ar/en phrase lists used to
 * spot a policy link and a consent-banner hint in the current page's DOM.
 *
 * "المعجمات (روابط السياسة، عبارات اللافتة ar/en) في
 * `packages/schemas/lexicons/*.json` مصدر واحد يولّد نسخة Python لـE1/E3
 * ونسخة TypeScript للإضافة" is the full R1+ architecture; `packages/schemas
 * /lexicons/` does not exist yet (no E1/E3 Python consumer to share it with
 * in this phase — building a two-language codegen pipeline for a single
 * TypeScript consumer would be premature infrastructure, the same
 * reasoning `doc/DECISIONS.md` already applied to `apps/web`'s i18n
 * module). This module is the disclosed, narrower stand-in: one file, one
 * language, so a single read finds every phrase this phase matches on.
 */

export const POLICY_LINK_PHRASES_AR: readonly string[] = [
  "سياسة الخصوصية",
  "سياسة خصوصية",
  "الخصوصية",
  "سياسة ملفات الارتباط",
  "سياسة الكوكيز",
  "شروط الاستخدام",
];

export const POLICY_LINK_PHRASES_EN: readonly string[] = [
  "privacy policy",
  "privacy notice",
  "cookie policy",
  "cookies policy",
  "data policy",
  "terms of use",
  "terms & privacy",
];

export const POLICY_HREF_HINTS: readonly string[] = [
  "privacy",
  "/ar/privacy",
  "/en/privacy",
  "cookie-policy",
  "cookies",
];

export const BANNER_PHRASES_AR: readonly string[] = [
  "نوافق",
  "أوافق",
  "رفض الكل",
  "ارفض الكل",
  "قبول الكل",
  "الموافقة على ملفات تعريف الارتباط",
  "إعدادات الخصوصية",
  "إدارة التفضيلات",
];

export const BANNER_PHRASES_EN: readonly string[] = [
  "accept all",
  "accept cookies",
  "reject all",
  "decline all",
  "i agree",
  "manage preferences",
  "cookie settings",
  "privacy preferences",
];

export const ALL_POLICY_LINK_PHRASES: readonly string[] = [
  ...POLICY_LINK_PHRASES_AR,
  ...POLICY_LINK_PHRASES_EN,
];

export const ALL_BANNER_PHRASES: readonly string[] = [...BANNER_PHRASES_AR, ...BANNER_PHRASES_EN];
