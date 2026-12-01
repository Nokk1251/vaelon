// Date helpers of the calendar page. Days are "YYYY-MM-DD" strings in local time; an event's start is "YYYY-MM-DDTHH:MM".
import type { CalEvent } from "./vaelonApi";

export const pad = (n: number) => String(n).padStart(2, "0");
export const isoDay = (d: Date) => `${String(d.getFullYear()).padStart(4, "0")}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
/** Noon, so a summer-time change never moves the date. */
export const parseDay = (iso: string) => new Date(`${iso}T12:00`);

export function addDays(iso: string, n: number): string {
  const d = parseDay(iso);
  d.setDate(d.getDate() + n);
  return isoDay(d);
}

/** The first day of the month `n` months after the month of `iso`. */
export function addMonths(iso: string, n: number): string {
  const d = parseDay(iso);
  return isoDay(new Date(d.getFullYear(), d.getMonth() + n, 1, 12));
}

/** The Monday of the week of `iso` (weeks start on Monday, as in the core). */
export const monday = (iso: string) => addDays(iso, -((parseDay(iso).getDay() + 6) % 7));

/** Minutes from midnight of `day` to `iso` ("YYYY-MM-DDTHH:MM") by the WALL CLOCK: 10:00 is always 600, also on the
 *  23- and 25-hour days of a summer-time change (real elapsed time would put it at 540 or 660 there). */
export function wallMinutes(iso: string, day: string): number {
  const days = Math.round((parseDay(iso.slice(0, 10)).getTime() - parseDay(day).getTime()) / 86_400_000);
  return days * 1440 + Number(iso.slice(11, 13)) * 60 + Number(iso.slice(14, 16));
}

/** "HH:MM" of a minute of the day (wraps past midnight). */
export const clock = (min: number) => `${pad(Math.floor((((min % 1440) + 1440) % 1440) / 60))}:${pad((((min % 1440) + 1440) % 1440) % 60)}`;

/** The next full hour as "HH:00" (the time a new event starts with). */
export function nextHour(): string {
  const d = new Date();
  d.setHours(d.getHours() + 1, 0, 0, 0);
  return `${pad(d.getHours())}:00`;
}

/** One block of the week view: minutes from the day's midnight, and the lane it takes among the events it overlaps. */
export type Placed = { ev: CalEvent; top: number; len: number; lane: number; lanes: number };

const SHORTEST = 20; // minutes: a 5-minute event still gets a block one can read and click

/** The timed events of `day` laid out side by side where they overlap (all-day events are shown apart).
 *  An event that began the day before or ends the day after is cut at midnight. */
export function placeDay(day: string, events: CalEvent[]): Placed[] {
  const items = events
    .filter((ev) => !ev.all_day)
    .map((ev) => {
      const start = wallMinutes(ev.start, day);
      const top = Math.max(0, start);
      return { ev, top, bottom: Math.min(1440, Math.max(start + ev.minutes, top + SHORTEST)) };
    })
    .filter((it) => it.bottom > it.top)
    .sort((a, b) => a.top - b.top || b.bottom - a.bottom);

  const out: Placed[] = [];
  let group: Placed[] = []; // events that overlap each other, directly or through another one
  let ends: number[] = []; // per lane: the minute its last event ends
  let groupEnd = -1;
  const close = () => {
    for (const p of group) p.lanes = ends.length;
    group = [];
    ends = [];
  };
  for (const it of items) {
    if (it.top >= groupEnd) close();
    let lane = ends.findIndex((end) => end <= it.top);
    if (lane < 0) {
      lane = ends.length;
      ends.push(it.bottom);
    } else ends[lane] = it.bottom;
    const p: Placed = { ev: it.ev, top: it.top, len: it.bottom - it.top, lane, lanes: 1 };
    group.push(p);
    out.push(p);
    groupEnd = Math.max(groupEnd, it.bottom);
  }
  close();
  return out;
}
