"use client";

import { useEffect, useState, type ReactNode } from "react";
import type { BillsOverview, BudgetMonth, CalDay, CalEvent, ChatRow, PayReminder } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import { AHEAD_DAYS, aheadItems, clock, dayItems, dayLine, greeting, shownAhead, shownToday, type DayItem } from "@/lib/day";
import { isoDay, wallMinutes } from "@/lib/calDates";
import { locale } from "@/lib/locale";
import { money, type MoneyTab } from "./BillsPanel";
import HomeFlock from "./HomeFlock";

const SHOW_BILLS = 4;
const fill = (s: string, n: number | string) => s.replace("{n}", String(n));
/** A name inside the sentence: a very long one is cut, the cards show more of it. */
const short = (s: string) => (s.length > 48 ? `${s.slice(0, 46).trimEnd()}…` : s);
const daysTo = (iso: string, today: string) => Math.round(wallMinutes(`${iso.slice(0, 10)}T00:00`, today) / 1440);
const date = (iso: string, how: Intl.DateTimeFormatOptions) => new Date(`${iso}T12:00`).toLocaleDateString(locale(), how);
/** Amounts in several currencies: "45.20 EUR + 10.00 USD". */
export const total = (items: { amount: number; currency: string }[]) => {
  const by: Record<string, number> = {};
  for (const i of items) by[i.currency] = (by[i.currency] || 0) + i.amount;
  return Object.entries(by).map(([c, v]) => money(v, c)).join(" + ");
};

/** The local time, looked at again every 15 seconds: the line of the day moves while the page stays open. */
export function useNow(on: boolean): Date {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    if (!on) return;
    const look = () => setNow((old) => {
      const d = new Date();
      return d.getMinutes() === old.getMinutes() && d.getHours() === old.getHours() && d.getDate() === old.getDate() ? old : d;
    });
    look();
    const id = setInterval(look, 15_000);
    return () => clearInterval(id);
  }, [on]);
  return now;
}

/** The Home look "Assistant and today": the flock, the greeting and the question on the left; the day, what is coming
 *  and (when it is turned on) money on the right. `days` and `chats`: undefined = still loading, null = not known. */
export default function TodayHome(props: {
  t: Strings; now: Date; ready: boolean; owner: boolean; days: CalDay[] | null | undefined; everPlanned: boolean; chats: ChatRow[] | null | undefined;
  bills: BillsOverview | null; month: BudgetMonth | null; drafts: PayReminder[]; mayBills: boolean; mayInvoices: boolean; mayBudget: boolean;
  working: ReactNode; ask: ReactNode; chips: ReactNode;
  onMoney: (tab: MoneyTab) => void; onCalendar: () => void; onOpenChat: (id: string) => void;
}) {
  const { t, now, owner, days, chats, bills, month, mayBills, mayInvoices, mayBudget } = props;
  const h = t.homeP;
  const today = isoDay(now), minute = now.getHours() * 60 + now.getMinutes();
  const items = days ? dayItems(days.find((d) => d.date === today)?.events ?? [], today, minute) : [];
  const ahead = days ? aheadItems(days, today) : [];
  const inDays = (n: number) => (n === 0 ? h.today : n === 1 ? h.tomorrow : fill(h.inDays, n));

  // ---------- money: only what the caller says may be shown ----------
  const unpaid = mayBills && bills
    ? bills.unpaid.filter((b) => b.overdue || (b.due && daysTo(b.due, today) <= AHEAD_DAYS)).sort((a, b) => a.due.localeCompare(b.due)) : [];
  const lateBills = unpaid.filter((b) => b.overdue);
  const lateInvoices = mayInvoices && bills ? bills.invoices.filter((v) => v.status === "unpaid" && v.overdue) : [];
  const reminder = lateInvoices.some((v) => props.drafts.some((r) => r.invoice === v.id));
  const limit = month?.total_limit ?? 0;
  const budget = mayBudget && month && (limit > 0 || month.spent > 0 || month.income > 0) ? month : null;
  const late = (n: number) => (n === 1 ? h.dayLate : fill(h.daysLate, n));
  const hasMoney = unpaid.length > 0 || lateInvoices.length > 0 || budget !== null;

  // ---------- a first day: everything is known, and there is nothing yet ----------
  const moneyKnown = (!(mayBills || mayInvoices) || bills !== null) && (!mayBudget || month !== null);
  const nothing = owner && !!days && !props.everPlanned && !items.length && !ahead.length && chats?.length === 0 && !hasMoney
    && moneyKnown && !(bills && bills.unpaid.length + bills.paid.length + bills.invoices.length);
  const alone = nothing || (props.ready && !owner && moneyKnown && !hasMoney); // no cards: one calm column, no empty boxes

  // ---------- one sentence: what is left today and what is next ----------
  const say = (): string => {
    if (!props.ready || (owner && days === undefined)) return ""; // loading: the place is kept, nothing is claimed
    if (nothing) return h.firstDay;
    const said: string[] = [];
    if (owner && days) {
      const left = items.filter((i) => i.state === "next" || i.state === "later");
      const on = items.find((i) => i.state === "on"), whole = items.find((i) => i.state === "all");
      const put = (s: string, i: { ev: CalEvent }) => s.replace("{what}", () => short(i.ev.title));
      if (on) said.push(put(h.sayOn.replace("{time}", clock(on.to)), on));
      if (left.length) said.push(put((left.length === 1 ? h.sayLeft1 : fill(h.sayLeftN, left.length)).replace("{time}", clock(left[0].from)), left[0]));
      else if (!on) {
        said.push(now.getHours() >= 18 ? h.sayDone : whole ? put(h.sayWhole, whole) : items.length ? h.sayNoMore : h.sayFree);
        const next = ahead[0];
        if (next) said.push(put(h.sayNext.replace("{when}", inDays(next.days) + (next.ev.all_day ? "" : ` ${h.at} ${next.ev.start.slice(11, 16)}`)), next));
      }
    }
    if (lateBills.length) said.push(lateBills.length === 1 ? h.sayBill.replace("{what}", () => short(lateBills[0].vendor)) : `${fill(h.briefLateN, lateBills.length)}.`);
    return said.join(" ") || h.sayAsk;
  };

  const shown = shownToday(items), hidden = items.length - shown.length;
  const line = dayLine(items, minute);
  const word: Record<DayItem["state"], string> = { all: "", past: h.isOver, on: h.isOn, next: h.isNext, later: "" };
  const under = (i: DayItem) => [i.state === "on" ? h.until.replace("{time}", clock(i.to)) : "", i.state === "next" || i.state === "on" ? i.ev.place : ""].filter(Boolean).join(" · ");
  const more = (n: number, open: () => void, end?: ReactNode) => n > 0 && (
    <li><button type="button" className="day-row more" onClick={open}><span className="day-n">{fill(h.more, n)}</span>{end}</button></li>
  );
  const convs = owner && !!chats?.length;

  return (
    <div className={`home-in wide ${alone ? "first" : ""}`}>
      <div className={alone ? "" : "today-grid"}>
        <div>
          {props.working && <div className="day-working">{props.working}</div>}
          <div className="day-hello">
            <HomeFlock />
            <div>
              <div className="hello-date">{now.toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" })}</div>
              <h1>{greeting(t, now)}</h1>
              <p className="day-say">{say()}</p>
            </div>
          </div>
          {props.ask}
          {props.chips}
          <p className="day-ai">{h.aiLine}</p>
          {convs && (
            <section className="home-convs" aria-labelledby="home-talks">
              <h2 className="day-h" id="home-talks">{h.pickUp}</h2>
              {chats.map((c) => (
                <button type="button" key={c.id} className="day-talk" onClick={() => props.onOpenChat(c.id)}>
                  <b>{c.title || t.chatUntitled}</b>
                  <small>{new Date(c.updated * 1000).toLocaleDateString(locale(), { day: "numeric", month: "long" })} · {c.count === 1 ? h.message1 : fill(h.messages, c.count)}</small>
                </button>
              ))}
            </section>
          )}
        </div>
        {!alone && (
          <div className="day-side">
            {owner && days !== undefined && (
              <section className="day-card" aria-labelledby="home-today">
                <div className="day-top">
                  <h2 className="day-h" id="home-today">{h.todayTitle}</h2>
                  <time>{clock(minute)}</time>
                  <button type="button" onClick={props.onCalendar} aria-label={h.actCalendar}>{h.open}</button>
                </div>
                {days === null ? <p className="day-quiet">{h.calUnknown}</p> : (
                  <>
                    <div className="dayline" aria-hidden="true">
                      <i style={{ width: `${line.at(minute)}%` }} />
                      {line.dots.map((d) => <b key={d.ev.id + d.ev.start} className={d.state} style={{ left: `${line.at(d.from)}%` }} />)}
                      <em style={{ left: `${line.at(minute)}%` }} />
                    </div>
                    {items.length === 0 ? <p className="day-quiet">{now.getHours() >= 18 ? h.sayNoMore : h.sayFree}</p> : (
                      <ul>
                        {shown.map((i) => (
                          <li key={i.ev.id + i.ev.start}>
                            <button type="button" className={`day-row ${i.state}`} onClick={props.onCalendar}>
                              <span className="day-t">{i.state === "all" ? t.calP.allDay : clock(i.from)}</span>
                              <span className="day-n"><span>{i.ev.title}</span>{word[i.state] && <span className="sr-only">, {word[i.state]}</span>}{under(i) && <small>{under(i)}</small>}</span>
                            </button>
                          </li>
                        ))}
                        {more(hidden, props.onCalendar)}
                      </ul>
                    )}
                  </>
                )}
              </section>
            )}
            {owner && ahead.length > 0 && (
              <section className="day-card" aria-labelledby="home-ahead">
                <div className="day-top"><h2 className="day-h" id="home-ahead">{h.ahead}</h2><span>{fill(h.aheadSpan, AHEAD_DAYS)}</span></div>
                <ul>
                  {shownAhead(ahead).map((a) => (
                    <li key={a.ev.id}>
                      <button type="button" className="day-row" onClick={props.onCalendar}>
                        <span className="day-t">{inDays(a.days)}</span>
                        <span className="day-n"><span>{a.ev.title}</span><small>{date(a.day, { weekday: "long", day: "numeric", month: "long" })}{a.ev.all_day ? "" : ` · ${a.ev.start.slice(11, 16)}`}</small></span>
                      </button>
                    </li>
                  ))}
                  {more(ahead.length - shownAhead(ahead).length, props.onCalendar)}
                </ul>
              </section>
            )}
            {hasMoney && (
              <section className="day-card" aria-labelledby="home-money">
                <div className="day-top">
                  <h2 className="day-h" id="home-money">{h.money}</h2>
                  {mayBills && <button type="button" onClick={() => props.onMoney("due")} aria-label={`${h.open}: ${h.money}`}>{h.open}</button>}
                </div>
                <ul>
                  {unpaid.slice(0, SHOW_BILLS).map((b) => {
                    const n = daysTo(b.due, today);
                    return (
                      <li key={b.id}>
                        <button type="button" className={`day-row ${b.overdue ? "late" : ""}`} onClick={() => props.onMoney("due")}>
                          <span className="day-t">{b.overdue ? h.late : inDays(n)}</span>
                          <span className="day-n"><span>{b.vendor}</span>{b.overdue && <small>{late(-n)}</small>}</span>
                          <span className="day-a">{b.estimate ? "~" : ""}{money(b.amount, b.currency)}</span>
                        </button>
                      </li>
                    );
                  })}
                  {more(unpaid.length - SHOW_BILLS, () => props.onMoney("due"), <span className="day-a">{unpaid.slice(SHOW_BILLS).some((b) => b.estimate) ? "~" : ""}{total(unpaid.slice(SHOW_BILLS))}</span>)}
                  {lateInvoices.length > 0 && (
                    <li>
                      <button type="button" className="day-row" onClick={() => props.onMoney(reminder ? "reminders" : "invoices")}>
                        <span className="day-t bad">{h.late}</span>
                        <span className="day-n">
                          {lateInvoices.length === 1 ? h.owes.replace("{who}", () => lateInvoices[0].client) : fill(h.briefOwesN, new Set(lateInvoices.map((v) => v.client)).size).replace(/:$/, "")}
                          {reminder && <small>{h.reminderReady}</small>}
                        </span>
                        <span className="day-a plus">{total(lateInvoices.map((v) => ({ amount: v.total, currency: v.currency })))}</span>
                      </button>
                    </li>
                  )}
                  {budget && (
                    <li>
                      <button type="button" className="day-row budget" onClick={() => props.onMoney("budget")}>
                        <span>{!limit ? fill(h.spentSoFar, money(budget.spent, budget.currency))
                          : budget.spent > limit ? fill(h.budgetOver, money(budget.spent - limit, budget.currency)) : fill(h.budgetLeft, money(limit - budget.spent, budget.currency))}</span>
                        {limit > 0 && (
                          <span className="track"><span className={`fill ${budget.spent > limit ? "over" : budget.spent > limit * 0.85 ? "near" : ""}`}
                            style={{ width: `${Math.min(100, (budget.spent / limit) * 100)}%`, ["--c" as string]: "var(--ok)" }} /></span>
                        )}
                      </button>
                    </li>
                  )}
                </ul>
              </section>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
