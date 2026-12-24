// Look-and-sound choices of this computer's user (Settings > Look and sound). Kept in the browser storage of the app
// (a convenience, nothing private); every open Vaelon window follows a change at once.

import { LANGS, type Lang } from "./i18n";

export type Prefs = {
  glitchVisual: boolean; // the swarm's glitch moments (split / shake / flicker / tear bars)
  glitchVoice: boolean; // the voice crackles with them while Vaelon speaks
  avatarDot: boolean; // the small orange dot in front of Vaelon's answers
  homeStyle: HomeStyle; // what the Home page puts first
  suggestions: boolean; // example questions under the message box (Home and an empty chat)
  menuHover: boolean; // the menu stays hidden until the mouse comes near the left edge (desktop)
  calView: CalView; // the calendar page shows a month, a week or a list
  lang: Lang | "auto"; // the interface language ("auto" = the system's, when there is a table for it)
};
export type HomeStyle = "today" | "sky" | "assistant" | "brief" | "money";
export const HOME_STYLES: HomeStyle[] = ["today", "sky", "assistant", "brief", "money"];
export type CalView = "month" | "week" | "list";
export const CAL_VIEWS: CalView[] = ["month", "week", "list"];

const KEY = "vaelon_prefs";
export const DEFAULT_PREFS: Prefs = { glitchVisual: true, glitchVoice: true, avatarDot: true, homeStyle: "today", suggestions: true,
  menuHover: true, calView: "month", lang: "auto" };

export function readPrefs(): Prefs {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "{}") as Partial<Prefs>;
    return {
      glitchVisual: raw.glitchVisual !== false,
      glitchVoice: raw.glitchVoice !== false,
      avatarDot: raw.avatarDot !== false,
      homeStyle: HOME_STYLES.includes(raw.homeStyle as HomeStyle) ? (raw.homeStyle as HomeStyle) : DEFAULT_PREFS.homeStyle,
      suggestions: raw.suggestions !== false,
      menuHover: raw.menuHover !== false,
      calView: CAL_VIEWS.includes(raw.calView as CalView) ? (raw.calView as CalView) : DEFAULT_PREFS.calView,
      lang: raw.lang === "auto" || LANGS.includes(raw.lang as Lang) ? (raw.lang as Lang | "auto") : DEFAULT_PREFS.lang,
    };
  } catch {
    return { ...DEFAULT_PREFS };
  }
}

export function writePrefs(next: Prefs): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    /* private mode: this window still follows the change below */
  }
  window.dispatchEvent(new CustomEvent("vaelon-prefs", { detail: next }));
}

/** Call `apply` now and whenever the choices change - in this window or in another Vaelon window. */
export function watchPrefs(apply: (p: Prefs) => void): () => void {
  apply(readPrefs());
  const own = (e: Event) => apply((e as CustomEvent<Prefs>).detail);
  const other = (e: StorageEvent) => {
    if (e.key === KEY) apply(readPrefs());
  };
  window.addEventListener("vaelon-prefs", own);
  window.addEventListener("storage", other);
  return () => {
    window.removeEventListener("vaelon-prefs", own);
    window.removeEventListener("storage", other);
  };
}
