import { useState } from "react";
import { getStoredTheme, setTheme, type Theme } from "../lib/theme";

/** UI-THEME item 4: fixed at the sidebar bottom (sidebar itself stays
 * sticky, unaffected -- this just renders as its last child). Toggling
 * updates the real `<html data-theme>` attribute (what every CSS variable
 * in styles.css keys off) and persists the choice. */
export function ThemeToggle(): JSX.Element {
  const [theme, setThemeState] = useState<Theme>(() => getStoredTheme());

  function toggle(): void {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    setThemeState(next);
  }

  return (
    <button type="button" className="theme-toggle" onClick={toggle}>
      <span aria-hidden="true">{theme === "dark" ? "☀️" : "🌙"}</span>
      {theme === "dark" ? "الوضع الفاتح" : "الوضع الداكن"}
    </button>
  );
}
