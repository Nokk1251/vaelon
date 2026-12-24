// The day as the Home page "Assistant and today" tells it: what is over, what is on, what comes next, and what waits
// in the next 30 days. The look "Sky" (lib/sky.ts) uses the same rules. Pure functions over the core's answers, so the
// pages themselves only draw.
import type { Bill, CalDay, CalEvent } from "./vaelonApi";
import type { Strings } from "./i18n";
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

/** Whole days from `today` to a date; below 0: it is over. */
export const daysTo = (iso: string, today: string) => Math.round(wallMinutes(`${iso.slice(0, 10)}T00:00`, today) / 1440);

/** The unpaid bills that belong on Home: the late ones and what is due in the next 30 days, by date. */
export const dueSoon = (unpaid: Bill[], today: string): Bill[] =>
  unpaid.filter((b) => b.overdue || (b.due && daysTo(b.due, today) <= AHEAD_DAYS)).sort((a, b) => a.due.localeCompare(b.due));

const fill = (s: string, n: number | string) => s.replace("{n}", String(n));
/** A name inside the sentence: a very long one is cut, the page shows more of it. */
const short = (s: string) => (s.length > 48 ? `${s.slice(0, 46).trimEnd()}…` : s);
export const inDays = (h: Strings["homeP"], n: number) => (n === 0 ? h.today : n === 1 ? h.tomorrow : fill(h.inDays, n));

/** The sentence under the greeting: what is left today and what is next, then a late bill. `days`: undefined = still
 *  loading, null = could not be read (the caller says so). "" while loading: the place is kept, nothing is claimed. */
export function daySentence(h: Strings["homeP"], d: { now: Date; ready: boolean; owner: boolean; days: CalDay[] | null | undefined;
  items: DayItem[]; ahead: AheadItem[]; lateBills: Bill[]; firstDay: boolean }): string {
  if (!d.ready || (d.owner && d.days === undefined)) return "";
  if (d.firstDay) return h.firstDay;
  const said: string[] = [];
  if (d.owner && d.days) {
    const left = d.items.filter((i) => i.state === "next" || i.state === "later");
    const on = d.items.find((i) => i.state === "on"), whole = d.items.find((i) => i.state === "all");
    const put = (s: string, i: { ev: CalEvent }) => s.replace("{what}", () => short(i.ev.title));
    if (on) said.push(put(h.sayOn.replace("{time}", clock(on.to)), on));
    if (left.length) said.push(put((left.length === 1 ? h.sayLeft1 : fill(h.sayLeftN, left.length)).replace("{time}", clock(left[0].from)), left[0]));
    else if (!on) {
      said.push(d.now.getHours() >= 18 ? h.sayDone : whole ? put(h.sayWhole, whole) : d.items.length ? h.sayNoMore : h.sayFree);
      const next = d.ahead[0];
      if (next) said.push(put(h.sayNext.replace("{when}", inDays(h, next.days) + (next.ev.all_day ? "" : ` ${h.at} ${next.ev.start.slice(11, 16)}`)), next));
    }
  }
  const late = d.lateBills.length;
  if (late) said.push(late === 1 ? h.sayBill.replace("{what}", () => short(d.lateBills[0].vendor)) : `${fill(h.briefLateN, late)}.`);
  return said.join(" ") || h.sayAsk;
}

export { clock };
