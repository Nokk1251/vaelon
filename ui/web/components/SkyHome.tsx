"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { BillsOverview, BudgetMonth, CalDay, CalEvent, PayReminder } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import { AHEAD_DAYS, aheadItems, clock, dayItems, dayLine, daySentence, daysTo, dueSoon, greeting, inDays as when, type DayItem } from "@/lib/day";
import { isoDay } from "@/lib/calDates";
import { locale } from "@/lib/locale";
import { arcPoint, geometry, place, skyAt, widths, type Flow, type Rect, type Rgb, type Room, type Thing } from "@/lib/sky";
import { createSky, type SkyPicture } from "@/lib/skyGl";
import { money, type MoneyTab } from "./BillsPanel";
import { total } from "./TodayHome";

const fill = (s: string, n: number | string) => s.replace("{n}", String(n));
const longDate = (iso: string) => new Date(`${iso.slice(0, 10)}T12:00`).toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });

// what a star looks like
const WARM: Rgb = [1, 0.86, 0.68], OVER: Rgb = [0.62, 0.45, 0.38], COOL: Rgb = [0.78, 0.84, 1], OUT: Rgb = [1, 0.66, 0.4], IN: Rgb = [0.5, 1, 0.76], LATE: Rgb = [1, 0.25, 0.2];
const TIME: Rgb = [0.5, 0.62, 1], MONEY_IN: Rgb = [0.3, 0.95, 0.62], MONEY_OUT: Rgb = [1, 0.46, 0.17]; // the rivers

/** A star with everything its button and its card say. `what`: which list it belongs to (for "3 more"). */
type Star = Thing & { what: "today" | "ahead" | "bill" | "invoice"; name: string; note: string[]; title: string; size: number; colour: Rgb; pulse: number;
  act: string; open: () => void };

/** The size of a label, measured with the font it is shown in. */
function ruler() {
  const g = document.createElement("canvas").getContext("2d");
  const family = getComputedStyle(document.body).fontFamily;
  return (text: string, bold: boolean, px = 12.5) => {
    if (!g) return text.length * 7;
    g.font = `${bold ? 650 : 400} ${px}px ${family}`;
    return g.measureText(text).width;
  };
}

/** The Home look "Sky": the day is an arc with the sun at this minute and a star for every appointment; under it a
 *  river of the next 30 days (with the business part on: money coming in and money going out). Every star is a real
 *  button that opens a small card. It shows only what the caller says may be shown, and like every Home look it only
 *  reads. `onNoSky`: this computer cannot draw it, so the caller shows "Assistant and today" instead. */
export default function SkyHome(props: {
  t: Strings; now: Date; ready: boolean; owner: boolean; days: CalDay[] | null | undefined; everPlanned: boolean;
  bills: BillsOverview | null; month: BudgetMonth | null; drafts: PayReminder[]; business: boolean; mayBills: boolean; mayInvoices: boolean; mayBudget: boolean;
  working: ReactNode; ask: ReactNode; chips: ReactNode;
  onMoney: (tab: MoneyTab) => void; onCalendar: () => void; onNoSky: () => void;
}) {
  const { t, now, owner, days, bills, month, business, mayBills, mayInvoices, mayBudget, onMoney, onCalendar } = props;
  const h = t.homeP;
  const today = isoDay(now), minute = now.getHours() * 60 + now.getMinutes();

  // ---------- what there is ----------
  const items = useMemo(() => (owner && days ? dayItems(days.find((d) => d.date === today)?.events ?? [], today, minute) : []), [owner, days, today, minute]);
  const ahead = useMemo(() => (owner && days ? aheadItems(days, today) : []), [owner, days, today]);
  const unpaid = useMemo(() => (mayBills && bills ? dueSoon(bills.unpaid, today) : []), [mayBills, bills, today]);
  const owed = useMemo(() => (mayInvoices && bills
    ? bills.invoices.filter((v) => v.status === "unpaid" && (v.overdue || (v.due && daysTo(v.due, today) <= AHEAD_DAYS))) : []), [mayInvoices, bills, today]);
  const lateBills = unpaid.filter((b) => b.overdue);
  const line = useMemo(() => dayLine(items, minute), [items, minute]);
  const nowAt = line.at(minute) / 100;

  const stars = useMemo(() => {
    const out: Star[] = [];
    const inDays = (n: number) => when(h, n);
    const late = (n: number) => (n === 1 ? h.dayLate : fill(h.daysLate, n));
    const calendar = { act: h.actCalendar, open: onCalendar };
    const add = (s: Omit<Star, "title" | "label"> & { head: string; also?: string }) =>
      out.push({ ...s, label: { head: s.head, name: s.name }, title: [`${s.head} ${s.name}`, s.also].filter(Boolean).join(", ") });
    const word: Record<DayItem["state"], string> = { all: "", past: h.isOver, on: h.isOn, next: h.isNext, later: "" };
    items.forEach((i, n) => {
      const key = `d${i.ev.id}${i.ev.start}`, place = i.ev.place;
      if (i.state === "all")
        return add({ key, what: "today", on: 1, at: 0, rank: 5 + n * 0.01, up: business, head: h.today, name: i.ev.title, note: [t.calP.allDay, place], size: 9, colour: COOL, pulse: 0, ...calendar });
      const past = i.state === "past", soon = i.state === "on" || i.state === "next";
      const begun = i.from < 0, until = h.until.replace("{time}", clock(i.to)); // it began on another day: its hour says nothing today
      add({
        key, what: "today", on: "arc", at: line.at(i.from) / 100, rank: i.state === "on" ? 0 : i.state === "next" ? 1 : past ? 500 - n : 10 + n * 0.01,
        head: begun ? until : clock(i.from), name: i.ev.title, also: word[i.state], note: [`${begun ? until : `${clock(i.from)} - ${clock(i.to)}`}${word[i.state] ? ` · ${word[i.state]}` : ""}`, place],
        size: past ? 5 : soon ? 13 : 8.5, colour: past ? OVER : WARM, pulse: soon ? 0.5 : 0, ...calendar,
      });
    });
    const at = (n: number) => Math.min(1, Math.max(0, n / AHEAD_DAYS));
    for (const a of ahead) {
      const time = a.ev.all_day ? "" : a.ev.start.slice(11, 16);
      add({ key: `a${a.ev.id}${a.ev.start}`, what: "ahead", on: 1, at: at(a.days + (time ? (Number(time.slice(0, 2)) * 60 + Number(time.slice(3))) / 1440 : 0)), rank: 20 + a.days,
        up: business, head: inDays(a.days), name: a.ev.title, also: longDate(a.day), note: [`${longDate(a.day)}${time ? ` · ${time}` : ""}`, a.ev.place],
        size: a.days <= 7 ? 10 : 8, colour: COOL, pulse: 0, ...calendar });
    }
    // money: one star for everything that is late (it has no place ahead), one for each sum that is still to come
    if (lateBills.length) {
      const one = lateBills.length === 1 ? lateBills[0] : null, sum = (lateBills.some((b) => b.estimate) ? "~" : "") + total(lateBills);
      add({ key: "late-bills", what: "bill", on: 1, at: 0, rank: 2, head: sum, name: one ? one.vendor : fill(h.briefLateN, lateBills.length),
        also: one ? late(-daysTo(one.due, today)) : "", note: [sum, one ? late(-daysTo(one.due, today)) : ""], size: 12, colour: LATE, pulse: 1,
        act: h.actLate, open: () => onMoney("due") });
    }
    for (const b of unpaid) {
      if (b.overdue) continue;
      const n = daysTo(b.due, today), sum = (b.estimate ? "~" : "") + money(b.amount, b.currency);
      add({ key: `b${b.id}`, what: "bill", on: 1, at: at(n), rank: 19.5 + n, head: sum, name: b.vendor, also: inDays(n), note: [sum, `${inDays(n)} · ${longDate(b.due)}`],
        size: 9, colour: OUT, pulse: 0, act: `${h.open}: ${t.billTabs.due}`, open: () => onMoney("due") });
    }
    const lateIn = owed.filter((v) => v.overdue);
    if (lateIn.length) {
      const one = lateIn.length === 1 ? lateIn[0] : null, reminder = lateIn.some((v) => props.drafts.some((r) => r.invoice === v.id));
      const sum = total(lateIn.map((v) => ({ amount: v.total, currency: v.currency })));
      add({ key: "late-invoices", what: "invoice", on: -1, at: 0, rank: 3, head: sum,
        name: one ? h.owes.replace("{who}", () => one.client) : fill(h.briefOwesN, new Set(lateIn.map((v) => v.client)).size).replace(/:$/, ""),
        also: one ? late(-daysTo(one.due, today)) : "", note: [sum, one ? late(-daysTo(one.due, today)) : "", reminder ? h.reminderReady : ""], size: 12, colour: IN, pulse: 0.6,
        act: reminder ? h.actReminder : `${h.open}: ${t.billTabs.invoices}`, open: () => onMoney(reminder ? "reminders" : "invoices") });
    }
    for (const v of owed) {
      if (v.overdue) continue;
      const n = daysTo(v.due, today), sum = money(v.total, v.currency);
      add({ key: `i${v.id}`, what: "invoice", on: -1, at: at(n), rank: 19 + n, head: sum, name: v.client, also: inDays(n), note: [sum, `${inDays(n)} · ${longDate(v.due)}`],
        size: 9, colour: IN, pulse: 0, act: `${h.open}: ${t.billTabs.invoices}`, open: () => onMoney("invoices") });
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps -- lateBills follows from unpaid; the two openers never change what is shown
  }, [items, ahead, unpaid, owed, line, business, today, t, props.drafts]);

  // ---------- the words ----------
  const limit = month?.total_limit ?? 0;
  const budget = mayBudget && month && (limit > 0 || month.spent > 0 || month.income > 0) ? month : null;
  const hasMoney = !!bills && (bills.unpaid.length + bills.paid.length + bills.invoices.length > 0);
  const moneyKnown = (!(mayBills || mayInvoices) || bills !== null) && (!mayBudget || month !== null);
  const firstDay = owner && !!days && !props.everPlanned && !stars.length && moneyKnown && !hasMoney && !budget;
  const say = daySentence(h, { now, ready: props.ready, owner, days, items, ahead, lateBills, firstDay });
  const about = (list: { amount: number; currency: string; estimate?: boolean }[]) => (list.some((b) => b.estimate) ? "~" : "") + (total(list) || money(0, bills?.currencies[0] ?? "EUR"));
  const caps = firstDay ? null : business
    ? { left: mayInvoices && bills ? [h.comingIn, about(owed.map((v) => ({ amount: v.total, currency: v.currency })))] : [], right: mayBills && bills ? [h.goingOut, about(unpaid)] : [] }
    : owner || unpaid.length ? { left: [h.ahead], right: [fill(h.aheadSpan, AHEAD_DAYS)] } : null;

  // ---------- the places: measured, then worked out by lib/sky.ts ----------
  const root = useRef<HTMLElement>(null), page = useRef<HTMLDivElement>(null), sayBox = useRef<HTMLDivElement>(null), askBox = useRef<HTMLDivElement>(null);
  const [room, setRoom] = useState<Room | null>(null);
  const width = useRef<ReturnType<typeof ruler> | null>(null);
  useLayoutEffect(() => {
    const look = () => {
      const r = root.current, p = page.current, s = sayBox.current, a = askBox.current;
      if (!r || !p || !s || !a) return;
      const pad = getComputedStyle(p), left = parseFloat(pad.paddingLeft) || 0, top = parseFloat(pad.paddingTop) || 0;
      const next: Room = { left, top, width: r.clientWidth - left, height: r.clientHeight - top, say: s.offsetHeight, ask: a.offsetHeight };
      setRoom((old) => (old && (Object.keys(next) as (keyof Room)[]).every((k) => old[k] === next[k]) ? old : next));
    };
    look();
    const watch = new ResizeObserver(look);
    for (const el of [root.current, sayBox.current, askBox.current]) if (el) watch.observe(el);
    return () => watch.disconnect();
  }, []);
  const geo = useMemo(() => (room ? geometry(room, business) : null), [room, business]);
  const capLeft = caps?.left.join("\n") ?? "", capRight = caps?.right.join("\n") ?? "";
  /** A phone has no room for "next 30 days" beside the buttons. */
  const shortCap = (phone: boolean, buttons: number) => phone && !business && buttons > 0;
  const set = useMemo(() => {
    if (!geo || !room) return null;
    const text = (width.current ??= ruler()), wide = geo.phone ? 112 : 168;
    const sun = arcPoint(geo, nowAt), sayWide = Math.min(620, room.width - 24);
    const busy: Rect[] = [
      { x: geo.cx - sayWide / 2, y: geo.sayTop, w: sayWide, h: room.say },
      { x: geo.left, y: geo.h - room.ask, w: room.width, h: room.ask },
      { x: sun[0] - 22, y: sun[1] - 36, w: 44, h: 22 }, // the time over the sun
    ];
    // the line over the river, with its "3 more" buttons: how many are needed is known only after a first try
    const run = (left: number, right: number) => {
      const line = (words: string, buttons: number): Rect | null => {
        const stack = geo.phone && business, parts = stack ? words.split("\n") : [words.replace("\n", " ")]; // a phone: one under the other
        const w = words ? Math.max(...parts.map((p) => text(p, true, 13))) : 0, b = buttons * (text(fill(h.more, 88), true, 13) + 44);
        return w + b ? { x: 0, y: geo.capY, w: (stack ? Math.max(w, b) : w + b) + (geo.phone ? 24 : 38), h: stack ? (words ? 40 : 0) + (b ? 24 : 0) : 22 } : null;
      };
      const l = line(capLeft, left), r = line(shortCap(geo.phone, right) ? "" : capRight, right);
      return place(stars, geo, sun, [...busy, ...(l ? [{ ...l, x: geo.left }] : []), ...(r ? [{ ...r, x: geo.w - r.w }] : [])],
        (s) => ({ w: Math.min(wide, Math.max(text(s.label.head, true), text(s.label.name, false))) + 4, h: 34 }));
    };
    let found = run(0, 0);
    const missed = new Set<Star["what"]>();
    for (let tries = 0; tries < 3; tries++) { // making room for one button can push out a star of another kind
      const before = missed.size;
      for (const s of found.hidden) if (s.what !== "today") missed.add(s.what);
      if (missed.size === before) break;
      found = run(Number(missed.has("invoice")), Number(missed.has("ahead")) + Number(missed.has("bill")));
    }
    return { sun, wide, ...found };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- shortCap reads only `business`
  }, [geo, room, stars, nowAt, capLeft, capRight, business, h]);

  // ---------- the picture ----------
  const [open, setOpen] = useState<string | null>(null);
  const [near, setNear] = useState<string | null>(null); // pointed at or focused
  const holder = useRef<HTMLDivElement>(null), picture = useRef<SkyPicture | null>(null);
  const noSky = useRef(props.onNoSky);
  noSky.current = props.onNoSky;
  useEffect(() => {
    if (!holder.current) return;
    const p = createSky(holder.current, () => noSky.current());
    if (!p) {
      noSky.current();
      return;
    }
    picture.current = p;
    if (process.env.NODE_ENV !== "production") (window as unknown as { __sky?: unknown }).__sky = p; // dev checks only
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
    const follow = () => p.still(calm.matches);
    follow();
    calm.addEventListener("change", follow);
    return () => {
      calm.removeEventListener("change", follow);
      picture.current = null;
      p.dispose();
    };
  }, []);
  const colours = useMemo(() => skyAt(minute / 60), [minute]);
  const rivers = useMemo(() => {
    if (!geo || !caps) return [];
    const at = (due: string, late: boolean) => (late ? 0 : Math.max(0, daysTo(due, today) / AHEAD_DAYS));
    const out: Flow[] = unpaid.map((b) => ({ at: at(b.due, b.overdue), amount: b.amount, currency: b.currency }));
    const inn: Flow[] = owed.map((v) => ({ at: at(v.due, v.overdue), amount: v.total, currency: v.currency }));
    return geo.rivers
      .filter((r) => (r.dir < 0 ? mayInvoices : mayBills || owner))
      .map((r) => ({ ...r, colour: !business ? TIME : r.dir < 0 ? MONEY_IN : MONEY_OUT, knots: widths(r.dir < 0 ? inn : out) }));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- caps only says whether there is a river at all
  }, [geo, !caps, unpaid, owed, business, mayInvoices, mayBills, owner, today]);
  useEffect(() => {
    if (!geo || !set) return;
    picture.current?.show({
      geo, sun: set.sun, ...colours, rivers, lit: open ?? near,
      lights: set.stars.map((s) => ({ key: s.thing.key, x: s.x, y: s.y, size: s.thing.size, colour: s.thing.colour, pulse: s.thing.pulse })),
    });
  }, [geo, set, colours, rivers, open, near]);

  // ---------- the card of a star ----------
  const chosen = set?.stars.find((s) => s.thing.key === open);
  const card = useRef<HTMLDivElement>(null);
  const close = (back: boolean) => {
    if (back && open) page.current?.querySelector<HTMLElement>(`[data-star="${CSS.escape(open)}"]`)?.focus();
    setOpen(null);
  };
  const shown = !!chosen;
  const gone = !!open && !!set && !chosen; // its star lost its place (a smaller window, a new day): the card does not wait for it
  useEffect(() => {
    if (!gone) return;
    setOpen(null);
    if (document.activeElement === document.body) root.current?.focus({ preventScroll: true });
  }, [gone]);
  useEffect(() => {
    if (!shown) return;
    card.current?.querySelector<HTMLElement>("button")?.focus({ preventScroll: true });
    const away = (e: PointerEvent) => {
      const el = e.target as Element;
      if (!card.current?.contains(el) && !el.closest?.("[data-star]")) setOpen(null);
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [shown, open]);

  const lists: { key: string; name: string; of: Star["what"][] }[] = [
    { key: "today", name: h.todayTitle, of: ["today"] }, { key: "ahead", name: h.ahead, of: ["ahead"] }, { key: "money", name: h.money, of: ["bill", "invoice"] },
  ];
  const hidden = (what: Star["what"]) => set?.hidden.filter((s) => s.what === what).length ?? 0;
  const more = (what: Star["what"], label: string, go: () => void) => hidden(what) > 0 && (
    <button type="button" className="sky-more" onClick={go} aria-label={`${fill(h.more, hidden(what))}: ${label}`}><i className={what} />{fill(h.more, hidden(what))}</button>
  );
  const arc = (from: number, to: number) => geo && Array.from({ length: 61 }, (_, i) => arcPoint(geo, from + ((to - from) * i) / 60).map((v) => v.toFixed(1)).join(" ")).join(" ");
  const px = (v: number | undefined) => (v === undefined ? undefined : `${v}px`);

  return (
    <section ref={root} tabIndex={-1} className="home sky-home" aria-label={t.nav.home}>
      <div ref={page} className={`sky-page ${geo?.phone ? "phone" : ""}`} style={{ height: px(geo?.h), visibility: geo ? undefined : "hidden" }}>
        <div ref={holder} className="sky-gl" aria-hidden="true" />
        {geo && set && (
          <svg className="sky-arc" width={geo.w} height={geo.h} aria-hidden="true">
            <polyline points={arc(0, 1) ?? ""} className="all" />
            <polyline points={arc(0, nowAt) ?? ""} className="past" />
          </svg>
        )}
        {geo && set && <time className="sky-now" style={{ left: set.sun[0], top: set.sun[1] }}>{clock(minute)}</time>}

        <div ref={sayBox} className="sky-say" style={{ top: px(geo?.sayTop) }}>
          {props.working && <div className="sky-working">{props.working}</div>}
          {/* the button is in a line that is there anyway: a height that changed with it would move the stars, and so the button */}
          <div className="hello-date">{now.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" })}{more("today", h.actCalendar, onCalendar)}</div>
          <h1>{greeting(t, now)}</h1>
          <p>{say}{days === null && owner ? ` ${h.calUnknown}` : ""}</p>
          {budget && (
            <div className="sky-facts">
                <button type="button" className="sky-more" onClick={() => onMoney("budget")}>
                  {!limit ? fill(h.spentSoFar, money(budget.spent, budget.currency)) : budget.spent > limit
                    ? fill(h.budgetOver, money(budget.spent - limit, budget.currency)) : fill(h.budgetLeft, money(limit - budget.spent, budget.currency))}
                </button>
            </div>
          )}
        </div>

        <div ref={askBox} className="sky-ask">
          {props.ask}
          {props.chips}
          <p className="day-ai">{h.aiLine}</p>
        </div>

        {geo && caps && (
          <div className={`sky-caps ${business ? "two" : ""}`} style={{ top: geo.capY }}>
            <span className={business ? "in" : ""}><span>{caps.left.map((w) => <b key={w}>{w}</b>)}</span>{business && hidden("invoice") > 0 && <em>{more("invoice", t.billTabs.invoices, () => onMoney("invoices"))}</em>}</span>
            <span className={business ? "right out" : "right"}>
              {!shortCap(geo.phone, hidden("ahead") + hidden("bill")) && <span>{caps.right.map((w) => <b key={w}>{w}</b>)}</span>}
              {hidden("ahead") + hidden("bill") > 0 && <em>{more("ahead", h.actCalendar, onCalendar)}{more("bill", t.billTabs.due, () => onMoney("due"))}</em>}
            </span>
          </div>
        )}

        {set && lists.map((l) => {
          const mine = set.stars.filter((s) => l.of.includes(s.thing.what)).sort((a, b) => (a.thing.on === -1 ? 1 : 0) - (b.thing.on === -1 ? 1 : 0) || a.thing.at - b.thing.at);
          return mine.length > 0 && (
            <ul key={l.key} className="sky-stars" aria-label={l.name}>
              {mine.map(({ thing: s, x, y, side, spare }) => (
                <li key={s.key} style={{ left: x, top: y }}>
                  <button type="button" data-star={s.key} aria-label={s.title} aria-haspopup="dialog" aria-expanded={open === s.key}
                    onClick={() => setOpen(open === s.key ? null : s.key)}
                    onPointerEnter={() => setNear(s.key)} onPointerLeave={() => setNear(null)} onFocus={() => setNear(s.key)} onBlur={() => setNear(null)} />
                  <span className={`sky-label ${side ?? `${spare} quiet`} ${s.colour === LATE ? "late" : ""} ${s.colour === OVER ? "past" : ""}`} style={{ maxWidth: set.wide + 4 }} aria-hidden="true">
                    <b>{s.label.head}</b><span>{s.label.name}</span>
                  </span>
                </li>
              ))}
            </ul>
          );
        })}

        {geo && chosen && (
          <div ref={card} className="sky-card" role="dialog" aria-labelledby="sky-card-name"
            style={{ left: Math.min(geo.w - 292, Math.max(geo.left + 12, chosen.x - 140)), ...(chosen.y > geo.h * 0.5 ? { bottom: geo.h - chosen.y + 24 } : { top: chosen.y + 24 }) }}
            onBlur={(e) => { // Tab out of the card closes it (a click on a star decides for itself)
              const to = e.relatedTarget;
              if (to && !e.currentTarget.contains(to) && !to.closest("[data-star]")) setOpen(null);
            }}
            onKeyDown={(e) => {
              if (e.key !== "Escape") return;
              e.stopPropagation();
              close(true);
            }}>
            <h2 id="sky-card-name">{chosen.thing.name}</h2>
            {chosen.thing.note.filter(Boolean).map((n) => <p key={n}>{n}</p>)}
            <div>
              <button type="button" className="act" onClick={chosen.thing.open}>{chosen.thing.act}</button>
              <button type="button" onClick={() => close(true)}>{t.close}</button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
