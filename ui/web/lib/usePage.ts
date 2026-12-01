"use client";

import { useEffect, useRef, useState, type RefObject } from "react";

/** Layers that sit above a full page and take their own Esc: a panel, a bottom sheet, the PIN sign-in, the setup wizard. */
const ABOVE = ".panel-wrap, .bsheet-wrap, .signin-wrap, .wizard-wrap";

/** What every full page (a money section, the calendar) does with the keyboard:
 *  - focus moves to the page's title when it opens, and back where it was when it closes;
 *  - Esc goes to `onEscape` (close a form first, then the page), unless a layer above the page is open. */
export function usePage(heading: RefObject<HTMLElement | null>, onEscape: () => void) {
  // the control that opened the page, read once at the first render (React's development double-run of effects
  // would otherwise see the page's own title as "where we were")
  const [opener] = useState(() => (typeof document === "undefined" ? null : (document.activeElement as HTMLElement | null)));
  const esc = useRef(onEscape);
  useEffect(() => {
    esc.current = onEscape; // always the newest one, without adding and removing the key listener on every render
  });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || document.querySelector(ABOVE)) return;
      esc.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    const before = opener;
    heading.current?.focus();
    return () => {
      const now = document.activeElement;
      if (now && now !== document.body) return; // the user already moved on (another menu button): leave it there
      if (before?.isConnected && before !== document.body) before.focus();
      else document.querySelector<HTMLElement>(".rail .nav.on, .tabbar .nav.on")?.focus();
    };
  }, [heading, opener]);
}
