/**
 * FINAL-ACCEPT item 1: fast, client-side-only feedback on the new-scan
 * form's URL field — plain Arabic messages for the obviously-wrong cases a
 * user can make before ever reaching the network. This is explicitly NOT
 * the real defence (I8: the scanner's own `tibyan_scanner.ssrf.
 * resolve_and_pin` — real DNS resolution + redirect/sub-request pinning —
 * stays the only thing that actually matters for SSRF); a client can
 * always bypass this and hit the real API directly, so every check here
 * is a strict SUBSET of what the backend already refuses, never a
 * replacement for it. Pure, framework-free string logic — no network, no
 * DNS lookup (the browser cannot safely resolve a hostname itself anyway).
 */

const METADATA_HOSTS = new Set([
  "metadata",
  "metadata.google.internal",
  "metadata.internal",
  "169.254.169.254",
]);

function parseIPv4(host: string): number[] | null {
  const parts = host.split(".");
  if (parts.length !== 4) return null;
  const nums: number[] = [];
  for (const part of parts) {
    if (!/^\d{1,3}$/.test(part)) return null;
    const n = Number(part);
    if (n > 255) return null;
    nums.push(n);
  }
  return nums;
}

function isPrivateOrReservedIPv4(host: string): boolean {
  const nums = parseIPv4(host);
  if (nums === null) return false;
  const a = nums[0] ?? 0;
  const b = nums[1] ?? 0;
  if (a === 127) return true; // 127.0.0.0/8 loopback
  if (a === 10) return true; // 10.0.0.0/8
  if (a === 172 && b >= 16 && b <= 31) return true; // 172.16.0.0/12
  if (a === 192 && b === 168) return true; // 192.168.0.0/16
  if (a === 169 && b === 254) return true; // 169.254.0.0/16 link-local + metadata
  if (a === 100 && b >= 64 && b <= 127) return true; // 100.64.0.0/10 CGNAT
  if (a === 0) return true; // 0.0.0.0/8
  return false;
}

function isReservedIPv6(host: string): boolean {
  // Bracket-stripped by the caller already (`new URL().hostname` keeps the
  // brackets for IPv6; normalize here so both forms match the same way).
  const h = host.replace(/^\[/, "").replace(/\]$/, "").toLowerCase();
  if (h === "::1") return true; // loopback
  if (h === "::") return true; // unspecified
  if (h.startsWith("fe80:")) return true; // link-local
  if (h.startsWith("fc") || h.startsWith("fd")) return true; // unique local fc00::/7
  return false;
}

export interface UrlValidationResult {
  valid: boolean;
  errorAr: string | null;
}

const VALID: UrlValidationResult = { valid: true, errorAr: null };

function invalid(errorAr: string): UrlValidationResult {
  return { valid: false, errorAr };
}

/**
 * Validates a user-entered target URL for the new-scan form. Returns an
 * Arabic error message to show inline, or `{valid: true}` when nothing
 * obviously wrong was found client-side (the real check always happens
 * server-side regardless).
 */
export function validateTargetUrl(input: string): UrlValidationResult {
  const trimmed = input.trim();
  if (trimmed === "") {
    return invalid("الرجاء إدخال عنوان الموقع.");
  }

  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return invalid("عنوان الموقع غير صالح. تأكد من كتابته بشكل صحيح، مثال: https://example.com");
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return invalid("يجب أن يبدأ العنوان بـ http:// أو https:// فقط.");
  }

  const hostname = parsed.hostname;
  if (!hostname) {
    return invalid("عنوان الموقع غير صالح: لا يحتوي على اسم مضيف.");
  }

  const hostLower = hostname.toLowerCase();

  if (hostLower === "localhost" || hostLower.endsWith(".localhost")) {
    return invalid("لا يمكن فحص العناوين المحلية (localhost).");
  }

  if (METADATA_HOSTS.has(hostLower)) {
    return invalid("لا يمكن فحص عناوين البنية التحتية الداخلية (metadata).");
  }

  if (hostLower.startsWith("[") || hostname.includes(":")) {
    // An IPv6 literal (`new URL` keeps brackets in `.hostname` for these).
    if (isReservedIPv6(hostLower)) {
      return invalid("لا يمكن فحص عناوين IP الخاصة أو المحجوزة.");
    }
  } else if (/^\d{1,3}(\.\d{1,3}){3}$/.test(hostLower)) {
    // Looks like a raw IPv4 literal typed directly as the host.
    if (parseIPv4(hostLower) === null) {
      return invalid("عنوان الموقع غير صالح: اسم المضيف غير مفهوم.");
    }
    if (isPrivateOrReservedIPv4(hostLower)) {
      return invalid("لا يمكن فحص عناوين IP الخاصة أو المحجوزة.");
    }
  } else if (
    !/^[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?(\.[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?)+$/i.test(hostname)
  ) {
    // Not an IP literal and not a syntactically plausible DNS hostname
    // (must have at least one dot and valid label characters). Underscores
    // are technically outside strict DNS syntax but allowed here — this
    // project's own authorized `*.lab` fixture hosts use them (e.g.
    // `s1_honors_reject.lab`), and this check is fast feedback only, never
    // the real defence.
    return invalid("عنوان الموقع غير صالح: اسم المضيف غير مفهوم.");
  }

  if (parsed.port !== "" && parsed.port !== "80" && parsed.port !== "443") {
    return invalid("لا يُسمح بمنافذ غير قياسية. استخدم المنفذ الافتراضي (80 أو 443) فقط.");
  }

  return VALID;
}

/**
 * VERDICT-POWER-3 item 3: strip known tracking query parameters for display
 * and idempotency, mirroring `tibyan_common.url_tracking_params.
 * strip_tracking_params` exactly (same closed param list) -- client-side
 * display convenience only; the real submitted URL is unaffected, and the
 * backend applies the same stripping independently for storage/idempotency.
 */
const TRACKING_PARAM_NAMES = new Set(["fbclid", "gclid", "mc_cid", "mc_eid", "ref_src"]);

function isTrackingParam(name: string): boolean {
  const lowered = name.toLowerCase();
  return TRACKING_PARAM_NAMES.has(lowered) || lowered.startsWith("utm_");
}

export function stripTrackingParams(url: string): string {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return url;
  }
  for (const name of [...parsed.searchParams.keys()]) {
    if (isTrackingParam(name)) {
      parsed.searchParams.delete(name);
    }
  }
  const query = parsed.searchParams.toString();
  return `${parsed.origin}${parsed.pathname}${query ? `?${query}` : ""}${parsed.hash}`;
}
