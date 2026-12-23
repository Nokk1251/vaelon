// The day as the Home page "Assistant and today" tells it: what is over, what is on, what comes next, and what waits
// in the next 30 days. Pure functions over the calendar's answer, so the page itself only draws.
import type { CalDay, CalEvent } from "./vaelonApi";
import { clock, wallMinutes } from "./calDates";

export const AHEAD_DAYS = 30;
const SHOW_TODAY = 6;
const SHOW_AHEAD = 5;

export type State = "all" | "past" | "on" | "next" | "later";
/** One line of the Today card. `from` / `to`: minutes from today's midnight (below 0: it began yesterday). */
export type DayItem = { ev: CalEvent; from: number; to: number; state: State };
export type AheadItem = { ev: CalEvent; day: string; days: number };

/** Which greeting fits this hour. */
export function greeting(t: { greetMorning: string; greetDay: string; greetEvening: string }, at = new Date()): string {
  const h = at.getHours();
  return h < 5 ? t.greetEvening : h < 12 ? t.greetMorning : h < 18 ? t.greetDay : t.greetEvening;
}

/** Today's events in order, each marked as over, going on, next or later. `now`: minutes since midnight. */
export function dayItems(events: CalEvent[], day: string, now: number): DayItem[] {
  const items = events
    .map((ev): DayItem => {
      const from = wallMinutes(ev.start, day), to = from + ev.minutes;
      const whole = ev.all_day || (from <= 0 && to >= 1440);
      return { ev, from, to, state: whole ? "all" : to <= now ? "past" : from <= now ? "on" : "later" };
    })
    .sort((a, b) => Number(b.state === "all") - Number(a.state === "all") || a.from - b.from || a.to - b.to);
  const first = items.find((i) => i.state === "later");
  if (first) for (const i of items) if (i.state === "later" && i.from === first.from) i.state = "next";
  return items;
}

/** The lines that fit in the card. A full day keeps the last thing that is over and shows what is still to come. */
export function shownToday(items: DayItem[]): DayItem[] {
  if (items.length <= SHOW_TODAY) return items;
  const whole = items.filter((i) => i.state === "all").slice(0, 2);
  const timed = items.filter((i) => i.state !== "all");
  const room = SHOW_TODAY - whole.length;
  const live = timed.findIndex((i) => i.state !== "past");
  const start = Math.max(0, Math.min(live < 0 ? timed.length : live - 1, timed.length - room));
  return [...whole, ...timed.slice(start, start + room)];
}

/** What waits after today. A repeating event is listed once, by its next date; a daily one that is also today is left
 *  out: it is no news. */
export function aheadItems(days: CalDay[], today: string): AheadItem[] {
  const seen = new Set(days.filter((d) => d.date === today).flatMap((d) => d.events).filter((e) => e.repeat === "daily").map((e) => e.id));
  const out: AheadItem[] = [];
  for (const d of days) {
    if (d.date <= today) continue;
    for (const ev of d.events) {
      if (ev.start.slice(0, 10) !== d.date || seen.has(ev.id)) continue; // a long one: only on the day it starts
      seen.add(ev.id);
      out.push({ ev, day: d.date, days: Math.round(wallMinutes(`${d.date}T00:00`, today) / 1440) });
    }
  }
  return out;
}
export const shownAhead = (items: AheadItem[]) => items.slice(0, SHOW_AHEAD);

/** The line of the day runs from 06:00 to midnight, or from earlier when the day itself started earlier.
 *  `at` gives the place of a minute in percent. */
export function dayLine(items: DayItem[], now: number): { at: (min: number) => number; dots: DayItem[] } {
  const dots = items.filter((i) => i.state !== "all" && i.from >= 0);
  const start = Math.min(360, Math.floor(now / 60) * 60, ...dots.map((i) => Math.floor(i.from / 60) * 60));
  return { at: (min) => Math.min(100, Math.max(0, ((min - start) / (1440 - start)) * 100)), dots };
}

export { clock };
