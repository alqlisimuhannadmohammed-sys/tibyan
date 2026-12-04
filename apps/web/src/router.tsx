/**
 * Minimal hash-based router — no `react-router` dependency added for four
 * screens (submit / status / result / list), matching B1's own minimal-
 * footprint precedent (`doc/DECISIONS.md#D-ENG-B1-2`: "no more engineering
 * than the base actually needs"). A real multi-route app with nested
 * layouts/data loaders would earn a router library; this does not yet.
 */
import { useEffect, useState } from "react";

export type Route =
  /** Task 3 — the real "الرئيسية" landing page; now the app's default
   * route (see `parseHash`'s fallback below). */
  | { name: "home" }
  | { name: "submit" }
  | { name: "status"; auditId: string }
  | { name: "result"; auditId: string }
  | { name: "list" }
  | { name: "methodology" }
  | { name: "about" }
  /** WEB-10 — وضع الإعادة (Analysis 6 §7.7.13's `/demo/:slug`): نفس
   * واجهات القراءة لتدقيق محفوظ فعلاً، بلا فحص حيّ. `auditId` هنا هو
   * المعرّف الحقيقي لمراجعة محفوظة بالفعل — لا "slug" مستقل مُخترَع، نفس
   * نمط مسارات `status`/`result` أعلاه. */
  | { name: "demo"; auditId: string }
  /** Task 2 (AppShell restructure) — placeholder routes for the report
   * sub-menu's "تفاصيل الأدلة" and "الصلة التنظيمية" links. Both are keyed
   * off a real, already-known audit id (never invented data) and render
   * `ResultPage` for now; task 4 (evidence explorer) and task 5
   * (regulatory relevance page) replace their rendering in `App.tsx`
   * without needing to touch this router again. */
  | { name: "evidence"; auditId: string }
  | { name: "regulatory"; auditId: string };

function parseHash(hash: string): Route {
  const path = hash.replace(/^#\/?/, "");
  const [segment, id] = path.split("/");
  if (segment === "status" && id) return { name: "status", auditId: id };
  if (segment === "result" && id) return { name: "result", auditId: id };
  if (segment === "demo" && id) return { name: "demo", auditId: id };
  if (segment === "evidence" && id) return { name: "evidence", auditId: id };
  if (segment === "regulatory" && id) return { name: "regulatory", auditId: id };
  if (segment === "list") return { name: "list" };
  if (segment === "methodology") return { name: "methodology" };
  if (segment === "about") return { name: "about" };
  if (segment === "submit") return { name: "submit" };
  if (segment === "home" || segment === "") return { name: "home" };
  // Unknown non-empty segment — fall back to home rather than guessing.
  return { name: "home" };
}

export function useRoute(): [Route, (route: Route) => void] {
  const [route, setRouteState] = useState<Route>(() => parseHash(window.location.hash));

  useEffect(() => {
    const onHashChange = () => {
      setRouteState(parseHash(window.location.hash));
    };
    window.addEventListener("hashchange", onHashChange);
    return () => {
      window.removeEventListener("hashchange", onHashChange);
    };
  }, []);

  const navigate = (next: Route) => {
    const hash =
      next.name === "status"
        ? `#/status/${next.auditId}`
        : next.name === "result"
          ? `#/result/${next.auditId}`
          : next.name === "demo"
            ? `#/demo/${next.auditId}`
            : next.name === "evidence"
              ? `#/evidence/${next.auditId}`
              : next.name === "regulatory"
                ? `#/regulatory/${next.auditId}`
                : next.name === "methodology"
                  ? "#/methodology"
                  : next.name === "about"
                    ? "#/about"
                    : next.name === "list"
                      ? "#/list"
                      : next.name === "submit"
                        ? "#/submit"
                        : "#/";
    window.location.hash = hash;
    setRouteState(next);
  };

  return [route, navigate];
}
