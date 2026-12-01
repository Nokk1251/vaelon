"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent as KeyEv, type MouseEvent } from "react";
import { VaelonApi, type CalDay, type CalEvent } from "@/lib/vaelonApi";
import { STRINGS, type Lang } from "@/lib/i18n";
import { category } from "@/lib/categories";
import { usePage } from "@/lib/usePage";
import { CAL_VIEWS, readPrefs, writePrefs, type CalView } from "@/lib/prefs";
import { addDays, addMonths, clock, isoDay, monday, nextHour, pad, parseDay, placeDay, wallMinutes } from "@/lib/calDates";
import Icon from "./Icon";
import { locale } from "@/lib/locale";

const HOUR = 44; // pixels per hour in the week view
const fill = (s: string, n: number | string) => s.replace("{n}", String(n));
const fmt = (iso: string, o: Intl.DateTimeFormatOptions) => parseDay(iso).toLocaleDateString(locale(), o);
/** The event's own colour: always the same for the same title, so "Dentist" is recognised at a glance. */
const tint = (ev: CalEvent) => ({ "--c": category(ev.title).colour }) as CSSProperties;
const keyOf = (ev: CalEvent) => `${ev.id}|${ev.start}`; // a repeating event has one id and many starts

type Form = { title: string; date: string; time: string; minutes: number; remind: number | null; repeat: string; place: string };

/** The calendar as a full page: a month, a week with the hours, or a list of the next two weeks, and on the side the
 *  chosen day (its events, cancel) or the form for a new event. Everything is stored encrypted on this computer;
 *  Vaelon reminds you before each appointment. */
export default function CalendarPanel(props: { token: string; lang: Lang; startAdding?: boolean; onClose: () => void;
  onNote: (s: string) => void }) {
  const { token, lang, onClose, onNote } = props;
  const t = STRINGS[lang];
  const c = t.calP;
  const dur = (m: number) => (m < 60 || m % 60 ? fill(t.minShort, m) : fill(t.hourShort, m / 60)); // "45 min", "2 h" in the language
  const weekdays = Array.from({ length: 7 }, (_, i) => fmt(addDays("2024-01-01", i), { weekday: "short" })); // 2024-01-01 was a Monday
  const [now, setNow] = useState(() => new Date());
  const today = isoDay(now);
  const [view, setView] = useState<CalView>(() => readPrefs().calView);
  const [day, setDay] = useState(today); // the chosen day: the month, week or list around it is shown
  const [days, setDays] = useState<CalDay[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState<string | null>(null); // the event whose cancel is being confirmed
  const [picked, setPicked] = useState<string | null>(null); // the event clicked in the month or week
  const [adding, setAdding] = useState(!!props.startAdding);
  const [form, setForm] = useState<Form>(() => ({ title: "", date: today, time: nextHour(), minutes: 60, remind: 15, repeat: "",
    place: "" }));
  const heading = useRef<HTMLHeadingElement>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const hours = useRef<HTMLDivElement>(null);
  const seq = useRef(0); // only the newest answer is shown when the user pages quickly
  const [focusTo, setFocusTo] = useState<{ selector: string } | null>(null); // a new object each time, so the same target works twice

  // the days the view needs (the core gives at most 62 at once)
  const [from, count] = view === "month" ? [monday(`${day.slice(0, 8)}01`), 42] : view === "week" ? [monday(day), 7] : [day, 14];

  const load = useCallback(async () => {
    const n = ++seq.current;
    try {
      const r = await new VaelonApi(token).calendar(from, count);
      if (n === seq.current) setDays(r.days);
    } catch {
      if (n === seq.current) onNote(t.calFail);
    }
  }, [token, from, count, onNote, t.calFail]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const tick = window.setInterval(() => setNow(new Date()), 60_000); // the "now" line and "today" follow the clock
    return () => window.clearInterval(tick);
  }, []);

  usePage(heading, () => {
    if (asking) backOut();
    else if (adding) closeForm();
    else onClose();
  });

  useEffect(() => {
    if (!focusTo) return; // runs after the new buttons are on the page; "a || b" = the first one that exists
    focusTo.selector.split("||").map((q) => document.querySelector<HTMLElement>(q.trim())).find(Boolean)?.focus();
  }, [focusTo]);

  useEffect(() => {
    if (adding) formRef.current?.querySelector<HTMLInputElement>("input")?.focus(); // straight into "What"
  }, [adding]);

  useEffect(() => {
    if (view === "week" && hours.current) hours.current.scrollTop = 7 * HOUR; // the morning, not midnight (the day names stay on top)
  }, [view]);

  useEffect(() => {
    if (picked) document.querySelector(".cal-side .cal-ev.on")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [picked]);

  const loaded = !!days && days[0]?.date === from && days.length === count;
  const byDate = useMemo(() => new Map((loaded ? days : []).map((d) => [d.date, d.events])), [days, loaded]);
  const eventsOn = (d: string) => byDate.get(d) ?? [];

  /** Focus a control once React has drawn it (a removed button would leave the keyboard on the page body). */
  const focusSoon = (selector: string) => setFocusTo({ selector });
  const closeForm = () => {
    setAdding(false);
    focusSoon(".cal-plus || .cal-new");
  };
  const askCancel = (key: string) => {
    setAsking(key);
    focusSoon(".cal-ev .chatask button");
  };
  const backOut = () => {
    const key = asking;
    setAsking(null);
    focusSoon(`.cal-ev .x[data-ev="${CSS.escape(key ?? "")}"]`);
  };
  const choose = (d: string) => {
    setDay(d);
    setPicked(null);
    setAsking(null);
    if (adding) setForm((f) => ({ ...f, date: d })); // the form follows the calendar, as the calendar follows the form
  };
  /** A tap on a day: on a narrow screen the chosen day's card is under the month, so bring it into view. */
  const tapDay = (d: string) => {
    choose(d);
    if (window.matchMedia("(max-width: 1100px)").matches)
      requestAnimationFrame(() => document.querySelector(".cal-side")?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  };
  const openForm = (date: string, time?: string) => {
    setDay(date);
    // a click on an hour while the form says "all day" means a timed event at that hour
    setForm((f) => ({ ...f, date, time: time ?? f.time, minutes: time && f.minutes === 0 ? 60 : f.minutes }));
    setAsking(null);
    setAdding(true);
  };
  const pick = (d: string, ev: CalEvent) => {
    setDay(d);
    setPicked(keyOf(ev));
    setAdding(false);
  };
  const changeView = (v: CalView) => {
    setView(v);
    writePrefs({ ...readPrefs(), calView: v });
  };
  const step = (dir: 1 | -1) => {
    if (view !== "month") return choose(addDays(day, dir * (view === "week" ? 7 : 14)));
    const first = addMonths(day, dir);
    choose(first.slice(0, 7) === today.slice(0, 7) ? today : first);
  };

  const add = async () => {
    if (!form.title.trim() || busy) return;
    setBusy(true);
    try {
      const allDay = form.minutes === 0;
      const r = await new VaelonApi(token).calendarAct({ action: "add", title: form.title, date: form.date,
        time: allDay ? "" : form.time, minutes: allDay ? undefined : form.minutes, remind: form.remind, repeat: form.repeat,
        place: form.place });
      if (!r.ok) onNote(r.error || t.calFail);
      else {
        const clash = r.clashes?.length ? ` ${t.calClash}: ${r.clashes.map((x) => `${x.start.slice(11)} ${x.title}`).join(", ")}` : "";
        onNote(`${t.calAdded}${clash}`);
        setForm((f) => ({ ...f, title: "", place: "" }));
        closeForm();
        setDay(form.date);
        await load();
      }
    } catch {
      onNote(t.calFail);
    }
    setBusy(false);
  };

  const cancel = async (ev: CalEvent, onlyThis: boolean) => {
    setBusy(true);
    try {
      const r = await new VaelonApi(token).calendarAct(onlyThis ? { action: "skip", id: ev.id, start: ev.start } : { action: "cancel", id: ev.id });
      onNote(r.ok ? (onlyThis ? t.calSkipped : t.calCancelled) : r.error || t.calFail);
      await load();
    } catch {
      onNote(t.calFail);
    }
    setAsking(null);
    setBusy(false);
  };

  const exportIcs = async () => {
    setBusy(true);
    try {
      const r = await new VaelonApi(token).calendarAct({ action: "export" });
      onNote(r.ok ? `${t.calExported}: ${r.path}` : r.error || t.calFail);
    } catch {
      onNote(t.calFail);
    }
    setBusy(false);
  };

  // ---------- words ----------
  const when = (ev: CalEvent) => {
    if (ev.all_day) return c.allDay;
    const start = wallMinutes(ev.start, ev.start.slice(0, 10));
    return `${clock(start)} – ${clock(start + ev.minutes)}`;
  };
  const repeatWord = (r: string) =>
    ({ daily: t.calDaily, weekly: t.calWeekly, monthly: t.calMonthly, yearly: t.calYearly } as Record<string, string>)[r] ?? r;
  const remindWord = (ev: CalEvent, m: number) => {
    if (m === 0) return c.remindStart;
    if (ev.all_day && m > 0 && m < 1440) return fill(c.dayBeforeAt, `${pad(Math.floor((1440 - m) / 60))}:${pad((1440 - m) % 60)}`); // 900 = 09:00 the day before
    if (m === 1440) return c.dayBefore;
    return fill(c.remindAt, dur(m));
  };
  const dayWord = (d: string) =>
    d === today ? t.today : d === addDays(today, 1) ? t.tomorrow : fmt(d, { weekday: "long" });
  const howMany = (n: number) => (n === 1 ? c.event1 : fill(c.events, n));
  const range =
    view === "month"
      ? fmt(day, { month: "long", year: "numeric" })
      : `${fmt(from, { day: "numeric", month: "short" })} – ${fmt(addDays(from, count - 1), { day: "numeric", month: "short", year: "numeric" })}`;

  // ---------- one event, with cancel ----------
  const card = (ev: CalEvent) => {
    const key = keyOf(ev);
    return (
      <div key={key} className={`cal-ev ${picked === key ? "on" : ""}`} style={tint(ev)}>
        <div className="cal-ev-main">
          <span className="cal-ev-when">{when(ev)}</span>
          <b className="cal-ev-title">{ev.title}</b>
          {(ev.place || ev.repeat || ev.remind !== null) && (
            <span className="cal-ev-meta">
              {ev.place && <span><Icon name="pin" size={13} />{ev.place}</span>}
              {ev.repeat && <span><Icon name="repeat" size={13} />{repeatWord(ev.repeat)}</span>}
              {ev.remind !== null && <span><Icon name="bell" size={13} />{remindWord(ev, ev.remind)}</span>}
            </span>
          )}
          {ev.notes && <span className="cal-ev-notes">{ev.notes}</span>}
          {asking === key && (
            <span className="chatask">
              {ev.repeat && (
                <button type="button" className="btn ghost" disabled={busy} onClick={() => void cancel(ev, true)}>{t.calOnlyThis}</button>
              )}
              <button type="button" className="btn" disabled={busy} onClick={() => void cancel(ev, false)}>
                {ev.repeat ? t.calAllOfThem : t.chatDelete}
              </button>
              <button type="button" className="btn ghost" onClick={backOut}>{t.chatKeep}</button>
            </span>
          )}
        </div>
        {asking !== key && (
          <button type="button" className="x" data-ev={key} aria-label={`${t.chatDelete}: ${ev.title}`} onClick={() => askCancel(key)}>✕</button>
        )}
      </div>
    );
  };

  // ---------- the form for a new event ----------
  const newForm = (
    <form ref={formRef} className="calform cal-form" aria-label={c.newEvent}
      onSubmit={(e) => {
        e.preventDefault();
        void add();
      }}>
      <div className="cal-form-head">
        <h2>{c.newEvent}</h2>
        <button type="button" className="x" aria-label={c.cancel} onClick={closeForm}>✕</button>
      </div>
      <input className="cal-what" aria-label={t.calWhat} placeholder={t.calWhat} maxLength={200} value={form.title}
        onChange={(e) => setForm({ ...form, title: e.target.value })} />
      <label className="cal-f">
        <span>{t.calDate}</span>
        <input type="date" value={form.date} required
          onChange={(e) => {
            setForm({ ...form, date: e.target.value });
            // the calendar follows the form (not while a year is half typed: the input passes "0002-...")
            if (/^\d{4}-\d{2}-\d{2}$/.test(e.target.value) && Number(e.target.value.slice(0, 4)) >= 1900) setDay(e.target.value);
          }} />
      </label>
      <div className="calrow">
        <label className="cal-f">
          <span>{t.calTime}</span>
          <input type="time" value={form.time} disabled={form.minutes === 0} required={form.minutes !== 0} onChange={(e) => setForm({ ...form, time: e.target.value })} />
        </label>
        <label className="cal-f">
          <span>{t.calLength}</span>
          <select value={form.minutes} onChange={(e) => setForm({ ...form, minutes: Number(e.target.value) })}>
            {[15, 30, 45, 60, 90, 120, 180].map((m) => (
              <option key={m} value={m}>{dur(m)}</option>
            ))}
            <option value={0}>{t.calAllDay}</option>
          </select>
        </label>
      </div>
      <div className="calrow">
        <label className="cal-f">
          <span>{t.calRemind}</span>
          <select value={form.remind ?? -1} onChange={(e) => setForm({ ...form, remind: Number(e.target.value) < 0 ? null : Number(e.target.value) })}>
            <option value={-1}>{t.calNoRemind}</option>
            {[5, 15, 30, 60, 1440].map((m) => (
              <option key={m} value={m}>{m === 1440 ? t.calDayBefore : `${t.calRemind} ${dur(m)}`}</option>
            ))}
          </select>
        </label>
        <label className="cal-f">
          <span>{t.calRepeat}</span>
          <select value={form.repeat} onChange={(e) => setForm({ ...form, repeat: e.target.value })}>
            <option value="">{t.calOnce}</option>
            <option value="daily">{t.calDaily}</option>
            <option value="weekly">{t.calWeekly}</option>
            <option value="monthly">{t.calMonthly}</option>
            <option value="yearly">{t.calYearly}</option>
          </select>
        </label>
      </div>
      <input aria-label={t.calPlace} placeholder={t.calPlace} maxLength={200} value={form.place}
        onChange={(e) => setForm({ ...form, place: e.target.value })} />
      <div className="cal-form-acts">
        <button type="button" className="btn ghost" onClick={closeForm}>{c.cancel}</button>
        <button type="submit" className="btn" disabled={busy || !form.title.trim() || !form.date || (form.minutes !== 0 && !form.time)}>{t.calAdd}</button>
      </div>
    </form>
  );

  // ---------- the chosen day ----------
  const dayEvents = eventsOn(day);
  const side = (
    <aside className="cal-side" aria-label={fmt(day, { weekday: "long", day: "numeric", month: "long" })}>
      {adding ? (
        newForm
      ) : (
        <>
          <div className="cal-side-head">
            <div>
              <small>{dayWord(day)}</small>
              <h2>{fmt(day, { day: "numeric", month: "long" })}</h2>
            </div>
            <button type="button" className="cal-plus" aria-label={c.addOnDay} title={c.addOnDay} onClick={() => openForm(day)}>
              <Icon name="plus" />
            </button>
          </div>
          {!loaded ? (
            <p className="muted scan">{t.loading}</p>
          ) : dayEvents.length ? (
            dayEvents.map(card)
          ) : (
            <div className="cal-empty">
              <p>{c.nothing}</p>
              <button type="button" className="btn ghost" onClick={() => openForm(day)}>+ {c.addOnDay}</button>
            </div>
          )}
        </>
      )}
    </aside>
  );

  // ---------- month ----------
  const arrows = (e: KeyEv) => {
    const move = ({ ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 } as Record<string, number>)[e.key];
    if (!move) return;
    e.preventDefault();
    const next = addDays(day, move);
    choose(next);
    focusSoon(`.cal-cell[data-day="${next}"]`);
  };
  const month = (
    <div className="cal-month" onKeyDown={arrows}>
      <div className="cal-wd" aria-hidden="true">
        {weekdays.map((w) => <span key={w}>{w}</span>)}
      </div>
      <div className="cal-cells">
        {Array.from({ length: 42 }, (_, i) => {
          const d = addDays(from, i);
          const evs = eventsOn(d);
          return (
            <button key={d} type="button" data-day={d} tabIndex={d === day ? 0 : -1} aria-pressed={d === day}
              className={`cal-cell ${d.slice(0, 7) !== day.slice(0, 7) ? "out" : ""} ${d === today ? "today" : ""} ${d === day ? "on" : ""}`}
              aria-label={`${fmt(d, { weekday: "long", day: "numeric", month: "long" })}${evs.length ? `, ${howMany(evs.length)}` : ""}`}
              aria-current={d === today ? "date" : undefined} onClick={() => tapDay(d)} onDoubleClick={() => openForm(d)}>
              <span className="cal-num">{Number(d.slice(8))}</span>
              <span className="cal-chips" aria-hidden="true">
                {evs.slice(0, 3).map((ev) => (
                  <span key={keyOf(ev)} className="cal-chip" style={tint(ev)}>
                    <i />
                    <span className="cal-chip-t">
                      {!ev.all_day && <b>{ev.start.slice(11, 16)} </b>}
                      {ev.title}
                    </span>
                  </span>
                ))}
                {evs.length > 3 && <span className="cal-more">{fill(c.more, evs.length - 3)}</span>}
              </span>
              <span className="cal-dots" aria-hidden="true">
                {evs.slice(0, 4).map((ev) => <i key={keyOf(ev)} style={tint(ev)} />)}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );

  // ---------- week ----------
  const week = Array.from({ length: 7 }, (_, i) => addDays(from, i));
  const nowMin = now.getHours() * 60 + now.getMinutes();
  const slot = (e: MouseEvent<HTMLDivElement>, d: string) => {
    const box = e.currentTarget.getBoundingClientRect();
    const min = Math.min(23 * 60 + 30, Math.max(0, Math.floor(((e.clientY - box.top) / HOUR) * 2) * 30)); // to the half hour
    openForm(d, `${pad(Math.floor(min / 60))}:${pad(min % 60)}`);
  };
  const weekView = (
    <div className="cal-wk" ref={hours}>
      <div className="cal-wk-top">
        <div className="cal-wk-head">
          <span />
          {week.map((d) => (
            <button key={d} type="button" className={`cal-wk-day ${d === today ? "today" : ""} ${d === day ? "on" : ""}`}
              aria-pressed={d === day} aria-label={fmt(d, { weekday: "long", day: "numeric", month: "long" })} onClick={() => choose(d)}>
              <small>{fmt(d, { weekday: "short" })}</small>
              <b>{Number(d.slice(8))}</b>
            </button>
          ))}
        </div>
        <div className="cal-wk-all">
          <span className="cal-gut">{c.allDay}</span>
          {week.map((d) => (
            <div key={d} className="cal-wk-allcol">
              {eventsOn(d).filter((ev) => ev.all_day).map((ev) => (
                <button key={keyOf(ev)} type="button" className={`cal-blk all ${picked === keyOf(ev) ? "on" : ""}`} style={tint(ev)}
                  onClick={() => pick(d, ev)}>
                  <b>{ev.title}</b>
                </button>
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="cal-wk-grid" style={{ height: 24 * HOUR, "--hour": `${HOUR}px` } as CSSProperties}>
        <div className="cal-wk-gut" aria-hidden="true">
          {Array.from({ length: 23 }, (_, h) => <span key={h} style={{ top: (h + 1) * HOUR }}>{pad(h + 1)}:00</span>)}
        </div>
        {week.map((d) => (
          <div key={d} className={`cal-wk-col ${d === today ? "today" : ""}`} title={c.clickToAdd} onClick={(e) => slot(e, d)}>
            {placeDay(d, eventsOn(d)).map((p) => (
              <button key={keyOf(p.ev)} type="button" className={`cal-blk ${picked === keyOf(p.ev) ? "on" : ""} ${p.len < 40 ? "short" : ""}`}
                style={{ ...tint(p.ev), top: (p.top * HOUR) / 60, height: Math.max(16, (p.len * HOUR) / 60 - 2),
                  left: `calc(${(p.lane / p.lanes) * 100}% + 2px)`, width: `calc(${100 / p.lanes}% - 4px)` }}
                aria-label={`${p.ev.title}, ${fmt(d, { weekday: "long", day: "numeric", month: "long" })}, ${when(p.ev)}`}
                title={`${p.ev.title}, ${when(p.ev)}`}
                onClick={(e) => {
                  e.stopPropagation(); // not a click on the empty hour under it
                  pick(d, p.ev);
                }}>
                <b>{p.ev.title}</b>
                <small>{when(p.ev)}</small>
              </button>
            ))}
            {d === today && <i className="cal-now" style={{ top: (nowMin * HOUR) / 60 }} />}
          </div>
        ))}
      </div>
    </div>
  );

  // ---------- list ----------
  const listDays = Array.from({ length: count }, (_, i) => addDays(from, i)).filter((d) => eventsOn(d).length);
  const list = (
    <div className="cal-list">
      {!loaded ? (
        <p className="muted scan">{t.loading}</p>
      ) : listDays.length === 0 ? (
        <div className="cal-empty">
          <p>{c.nothingList}</p>
          <button type="button" className="btn ghost" onClick={() => openForm(day)}>+ {c.newEvent}</button>
        </div>
      ) : (
        listDays.map((d) => (
          <section key={d} className={`cal-lday ${d === today ? "today" : ""}`} aria-label={fmt(d, { weekday: "long", day: "numeric", month: "long" })}>
            <div className="cal-ldate" aria-hidden="true">
              <small>{fmt(d, { weekday: "short" })}</small>
              <b>{Number(d.slice(8))}</b>
              <small>{fmt(d, { month: "short" })}</small>
            </div>
            <div className="cal-levs">{eventsOn(d).map(card)}</div>
          </section>
        ))
      )}
    </div>
  );

  return (
    <div className="mpage-wrap">
      <section className="mpage cal" role="region" aria-labelledby="mpage-title">
        <header className="mpage-head">
          <button type="button" className="mpage-back" onClick={onClose}>
            <Icon name="back" size={18} /> {t.nav.back}
          </button>
          <h1 id="mpage-title" ref={heading} tabIndex={-1}>{t.calendar}</h1>
          <p>{t.calPrivate}</p>
        </header>

        <div className="cal-bar">
          <div className="cal-nav">
            <button type="button" className="cal-arrow" aria-label={c.prev[view]} title={c.prev[view]} onClick={() => step(-1)}>
              <Icon name="back" />
            </button>
            <button type="button" className="cal-arrow" aria-label={c.next[view]} title={c.next[view]} onClick={() => step(1)}>
              <Icon name="next" />
            </button>
            <h2 className="cal-range" aria-live="polite">{range}</h2>
            <button type="button" className="btn ghost cal-today" onClick={() => choose(today)}>{t.today}</button>
          </div>
          <div className="cal-views" role="group" aria-label={c.view}>
            {CAL_VIEWS.map((v) => (
              <button key={v} type="button" aria-pressed={view === v} className={view === v ? "on" : ""} onClick={() => changeView(v)}>
                {c[v]}
              </button>
            ))}
          </div>
          <button type="button" className="btn cal-new" onClick={() => openForm(day)}>
            <Icon name="plus" size={16} /> {c.newEvent}
          </button>
        </div>

        {view === "list" ? (
          <div className="cal-layout solo">
            {adding && <div className="cal-side">{newForm}</div>}
            {list}
          </div>
        ) : (
          <div className="cal-layout">
            {view === "month" ? month : weekView}
            {side}
          </div>
        )}

        <div className="cal-foot">
          <p className="muted small">{view === "month" ? `${c.tip} ${t.calSay}` : view === "week" ? `${c.clickToAdd}. ${t.calSay}` : t.calSay}</p>
          <button type="button" className="btn ghost" disabled={busy} onClick={() => void exportIcs()}>{t.calExport}</button>
        </div>
      </section>
    </div>
  );
}
