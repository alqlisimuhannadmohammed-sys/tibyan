export type Theme = "dark" | "light";

const STORAGE_KEY = "tibyan:theme";

/** UI-THEME item 4: real persisted choice, try/catch only -- storage can
 * genuinely be unavailable (private mode, blocked, quota). Falls back to
 * whatever `<html data-theme>` the no-flash inline script in index.html
 * already set (dark by default) when storage can't be read at all. */
export function getStoredTheme(): Theme {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    /* fall through */
  }
  const attr = document.documentElement.getAttribute("data-theme");
  return attr === "light" ? "light" : "dark";
}

export function setTheme(theme: Theme): void {
  document.documentElement.setAttribute("data-theme", theme);
  try {
    window.localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    /* real app, real storage failure -- theme still applied this session */
  }
}
