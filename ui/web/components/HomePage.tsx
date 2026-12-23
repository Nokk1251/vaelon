"use client";

import { useEffect, useState, type ReactNode } from "react";
import { VaelonApi, type BillsOverview, type BudgetMonth, type CalEvent, type ChatRow, type PayReminder, type Shown } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import type { HomeStyle } from "@/lib/prefs";
import { category } from "@/lib/categories";
import CatIcon from "./CatIcon";
import Icon from "./Icon";
import MiniOrb from "./MiniOrb";
import { money, tabAllowed, tabShown, type MoneyTab } from "./BillsPanel";
import { locale, monthName } from "@/lib/locale";
import { catName, suggestionsFor } from "@/lib/coreText";

const DAY = 86_400_000;
const dayDiff = (a: string, b: string) => Math.round((Date.parse(a.slice(0, 10)) - Date.parse(b.slice(0, 10))) / DAY);
const pad = (n: number) => String(n).padStart(2, "0");
/** Today as YYYY-MM-DD in the LOCAL time zone (toISOString would give the UTC day). */
const localDay = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fill = (s: string, n: number | string) => s.replace("{n}", String(n));
/** Amounts in several currencies: "45.20 EUR + 10.00 USD". */
const sum = (items: { amount: number; currency: string }[]) => {
  const by: Record<string, number> = {};
  for (const i of items) by[i.currency] = (by[i.currency] || 0) + i.amount;
  return Object.entries(by).map(([c, v]) => money(v, c)).join(" + ");
};

type Need = { key: string; cat: string; title: string; when: string; late: boolean; amount: string; plus?: boolean; open: () => void };
type Ev = { ev: CalEvent; day: string };

/** The home page. Four looks (Settings > Look and sound): the assistant and today (default), the assistant first,
 *  Vaelon briefs you, or the money overview. It only READS: every change happens in the sections or by asking Vaelon,
 *  so nothing here can move money or send anything. */
export default function HomePage(props: {
  token: string; t: Strings; perms: string[] | null; show: Shown; owner: boolean; ready: boolean; hello: string; refresh: number;
  look: HomeStyle; suggest: boolean; working: number; asking: boolean;
  onAsk: (text: string) => void; onChat: () => void; onMoney: (tab: MoneyTab) => void; onCalendar: () => void;
  onOpenChat: (id: string) => void;
}) {
  const { token, t, perms, show, owner, look } = props;
  const h = t.homeP;
  const mayBudget = tabAllowed("budget", perms) && tabShown("budget", show);
  const mayBills = tabAllowed("due", perms) && tabShown("due", show);
  const mayInvoices = tabAllowed("invoices", perms) && tabShown("invoices", show);
  const [month, setMonth] = useState<BudgetMonth | null>(null);
  const [bills, setBills] = useState<BillsOverview | null>(null);
  const [drafts, setDrafts] = useState<PayReminder[]>([]);
  const [events, setEvents] = useState<Ev[] | null>(null); // null = not known (loading or failed)
  const [chats, setChats] = useState<ChatRow[]>([]);

  useEffect(() => {
    if (!owner) {
      setEvents(null); // the calendar and the conversations are the owner's alone
      setChats([]);
    }
    if (!props.ready) return; // who is here is not known yet: ask for nothing
    const api = new VaelonApi(token);
    let live = true;
    if (mayBudget) api.budget().then((m) => live && setMonth(m)).catch(() => undefined);
    if (mayBills || mayInvoices) api.bills().then((b) => live && setBills(b)).catch(() => undefined);
    if (mayInvoices) api.payReminders().then((r) => live && setDrafts(r.drafts)).catch(() => undefined);
    if (owner) {
      api.calendar("", 7).then((c) => {
        const now = Date.now(), today = localDay(), next: Ev[] = [];
        for (const d of c.days)
          for (const ev of d.events) {
            if (ev.start.slice(0, 10) !== d.date) continue; // an overnight / multi-day one: only on the day it starts
            if (next.length < 3 && (ev.all_day ? dayDiff(ev.start, today) >= 0 : Date.parse(ev.start) >= now)) next.push({ ev, day: d.date });
          }
        if (live) setEvents(next);
      }).catch(() => undefined);
    }
    return () => {
      live = false;
    };
  }, [token, mayBudget, mayBills, mayInvoices, owner, props.ready, props.refresh]);
  useEffect(() => {
    if (!owner || !props.ready || look !== "today") return;
    let live = true;
    new VaelonApi(token).chats().then((c) => live && setChats(c.filter((x) => x.count > 0).slice(0, 3))).catch(() => undefined);
    return () => {
      live = false;
    };
  }, [token, owner, look, props.ready, props.refresh]);
  const [draft, setDraft] = useState(""); // what is typed in the message box (a suggestion fills it, never sends it)

  // ---------- what the four looks share ----------
  const today = bills?.today ?? localDay();
  const lateBills = mayBills && bills ? bills.unpaid.filter((b) => b.overdue) : [];
  const soonBills = mayBills && bills
    ? bills.unpaid.filter((b) => !b.overdue && b.due && Number.isFinite(dayDiff(b.due, today)) && dayDiff(b.due, today) <= 7) : [];
  const lateInvoices = mayInvoices && bills ? bills.invoices.filter((v) => v.status === "unpaid" && v.overdue) : [];
  const ready = (id: string) => drafts.some((r) => r.invoice === id);
  /** A sum of bills; "~" in front when one of them is only an estimate (the next bill of a series). */
  const about = (list: { amount: number; currency: string; estimate: boolean }[]) => (list.some((b) => b.estimate) ? "~" : "") + sum(list);
  const late = (n: number) => (n === 1 ? h.dayLate : fill(h.daysLate, n));
  const names = (list: { vendor: string }[]) => list.slice(0, 2).map((b) => b.vendor).join(", ") + (list.length > 2 ? ` +${list.length - 2}` : "");
  const dayName = (iso: string) => {
    const now = localDay();
    if (iso === now) return t.today;
    const d = new Date(`${now}T12:00`);
    d.setDate(d.getDate() + 1);
    if (iso === localDay(d)) return t.tomorrow;
    return new Date(`${iso}T12:00`).toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  };
  const when = (e: Ev) => (e.ev.all_day ? dayName(e.day) : `${dayName(e.day)} · ${e.ev.start.slice(11, 16)}`);
  const limit = month?.total_limit ?? 0;
  const budgetLine = mayBudget && month
    ? limit
      ? month.spent > limit
        ? { text: fill(h.budgetOver, money(month.spent - limit, month.currency)), cls: "bad" }
        : { text: fill(h.budgetLeft, money(limit - month.spent, month.currency)), cls: month.spent > limit * 0.85 ? "warn" : "good" }
      : { text: fill(h.spentSoFar, money(month.spent, month.currency)), cls: "" }
    : null;

  // what needs you: late or soon bills, clients who are late, the next appointment
  const needs: Need[] = [];
  for (const b of [...lateBills, ...soonBills].sort((x, y) => x.due.localeCompare(y.due))) {
    const d = dayDiff(b.due, today);
    needs.push({
      key: "b" + b.id, cat: b.category || "other", title: b.vendor, late: b.overdue,
      when: b.overdue ? late(-d) : d === 0 ? h.today : d === 1 ? h.tomorrow : fill(h.inDays, d),
      amount: money(b.amount, b.currency), open: () => props.onMoney("due"),
    });
  }
  for (const v of lateInvoices)
    needs.push({
      key: "i" + v.id, cat: "invoice", title: h.owes.replace("{who}", v.client), late: true, plus: true,
      when: late(-dayDiff(v.due, today)) + (ready(v.id) ? ` · ${h.reminderReady}` : ""),
      amount: money(v.total, v.currency), open: () => props.onMoney(ready(v.id) ? "reminders" : "invoices"),
    });
  if (owner && events?.[0]) needs.push({ key: "e" + events[0].ev.id + events[0].ev.start, cat: "event", title: events[0].ev.title, when: when(events[0]), late: false, amount: "", open: props.onCalendar });

  const askBox = <AskBox t={t} value={draft} onChange={setDraft} onAsk={props.onAsk} onChat={props.onChat} big={look !== "money"} />;
  const chips = props.suggest ? (
    <div className={`home-chips ${look === "today" ? "left" : ""}`}>
      {suggestionsFor(t, show).filter((s) => owner || !/calendar|remind/i.test(s)).map((s) => (
        <button type="button" key={s} onClick={() => {
          setDraft(s);
          setTimeout(() => document.querySelector<HTMLInputElement>(".home-ask input")?.focus(), 0);
        }}>{s}</button>
      ))}
    </div>
  ) : null;
  const working = (props.working > 0 || props.asking) && (
    <button type="button" className={`working ${props.asking ? "ask" : ""}`} onClick={props.onChat}>
      <i /> {props.asking ? h.approval : `${h.working} · ${props.working}`}
    </button>
  );
  const date = new Date().toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
  const hello = props.hello.replace(/\.$/, "");

  // ---------- 1. the assistant first: the swarm, the question, a thin strip of "today" ----------
  if (look === "assistant")
    return (
      <section className="home centred" aria-label={t.nav.home}>
        <div className="home-in">
          {working && <div className="working-row">{working}</div>}
          <MiniOrb size={190} />
          <h1>{hello}.</h1>
          <p className="home-sub">{h.whatCanI}</p>
          {askBox}
          {chips}
          {needs.length + (budgetLine ? 1 : 0) > 0 && (
            <div className="home-pills">
              {needs.slice(0, 4).map((n) => (
                <button type="button" key={n.key} className="pill-x" onClick={n.open}>
                  <CatIcon name={n.cat} size={30} />
                  <span>{n.title} <small className={n.late ? "bad" : ""}>· {n.when}</small></span>
                </button>
              ))}
              {budgetLine && (
                <button type="button" className="pill-x" onClick={() => props.onMoney("budget")}>
                  <CatIcon name="income" size={30} />
                  <span>{h.budgets} <small className={budgetLine.cls}>· {budgetLine.text}</small></span>
                </button>
              )}
            </div>
          )}
        </div>
      </section>
    );

  // ---------- 3. Vaelon briefs you: a few sentences in its own words, with buttons to act on them ----------
  if (look === "brief") {
    const said: ReactNode[] = [];
    if (owner && events)
      said.push(events[0] ? (
        <p key="cal">{h.briefNext} <b>{events[0].ev.title}</b>, <span className="home-hl">{when(events[0])}</span>.
          {events[1] && <> {h.briefThen} <b>{events[1].ev.title}</b>, {when(events[1])}.</>}</p>
      ) : <p key="cal">{h.briefFree}</p>);
    if (mayBills && bills)
      said.push(lateBills.length || soonBills.length ? (
        <p key="bills">
          {lateBills.length > 0 && <><span className="home-hl bad">{fill(lateBills.length === 1 ? h.briefLate1 : h.briefLateN, lateBills.length)}</span> ({about(lateBills)}). </>}
          {soonBills.length > 0 && <>{fill(soonBills.length === 1 ? h.briefSoon1 : h.briefSoonN, soonBills.length)} ({about(soonBills)}).</>}
        </p>
      ) : <p key="bills">{h.briefNoBills}</p>);
    if (lateInvoices.length)
      said.push(lateInvoices.length === 1 ? (
        <p key="inv"><b>{lateInvoices[0].client}</b> {h.briefOwes} <span className="home-hl good">{money(lateInvoices[0].total, lateInvoices[0].currency)}</span>
          {ready(lateInvoices[0].id) ? ` ${h.briefReminder}` : "."}</p>
      ) : <p key="inv">{fill(h.briefOwesN, new Set(lateInvoices.map((v) => v.client)).size)} <span className="home-hl good">{sum(lateInvoices.map((v) => ({ amount: v.total, currency: v.currency })))}</span>.</p>);
    if (budgetLine) said.push(<p key="bud">{budgetLine.text}.</p>);
    return (
      <section className="home" aria-label={t.nav.home}>
        <div className="home-in brief-in">
          <div className="hello">
            <div>
              <div className="hello-date">{date}</div>
              <h1>{hello}.</h1>
            </div>
            {working}
          </div>
          <div className="brief-say">
            <MiniOrb size={56} />
            <div className="brief-bubble">{said.length ? said : <p>{h.whatCanI}</p>}</div>
          </div>
          <div className="brief-acts">
            {lateBills.length > 0 && <button type="button" onClick={() => props.onMoney("due")}>{h.actLate}</button>}
            {lateInvoices.some((v) => ready(v.id)) && <button type="button" onClick={() => props.onMoney("reminders")}>{h.actReminder}</button>}
            {owner && <button type="button" onClick={props.onCalendar}>{h.actCalendar}</button>}
            {mayBudget && <button type="button" onClick={() => props.onMoney("budget")}>{h.actBudget}</button>}
          </div>
          {askBox}
          {chips}
        </div>
      </section>
    );
  }

  // ---------- 2. the assistant and today: the question on the left, today's calendar and money on the right ----------
  if (look === "today")
    return (
      <section className="home" aria-label={t.nav.home}>
        <div className="home-in wide">
          <div className="today-grid">
            <div>
              <div className="hello">
                <div className="hello-orb">
                  <MiniOrb size={110} />
                  <div>
                    <div className="hello-date">{date}</div>
                    <h1>{hello}.</h1>
                    <p className="home-sub left">{h.whatCanI}</p>
                  </div>
                </div>
                {working}
              </div>
              {askBox}
              {chips}
              {owner && chats.length > 0 && (
                <div className="home-convs">
                  <div className="label-x">{h.pickUp}</div>
                  {chats.map((c) => (
                    <button type="button" key={c.id} className="home-conv" onClick={() => props.onOpenChat(c.id)}>
                      <span className="cat-ic plain"><Icon name="chats" size={18} /></span>
                      <span className="row-t">
                        <b>{c.title || t.chatUntitled}</b>
                        <small>{new Date(c.updated * 1000).toLocaleDateString(locale(), { day: "numeric", month: "short" })} · {c.count === 1 ? h.message1 : fill(h.messages, c.count)}</small>
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
            <aside className="today-col" aria-label={h.todayTitle}>
              <div className="label-x">{h.todayTitle}</div>
              {owner && (
                <div className="tcard">
                  <h3>{t.nav.calendar} <button type="button" onClick={props.onCalendar}>{h.open}</button></h3>
                  {events?.length === 0 && <p className="tmuted">{h.briefFree}</p>}
                  {events === null && <p className="tmuted">{h.calUnknown}</p>}
                  {events?.map((e) => (
                    <div className="tli" key={e.ev.id + e.ev.start}>
                      <CatIcon name="event" size={36} />
                      <span className="row-t"><b>{e.ev.title}</b><small>{when(e)}</small></span>
                    </div>
                  ))}
                </div>
              )}
              {(mayBills || mayInvoices || mayBudget) && (
                <div className="tcard">
                  <h3>{h.money} {mayBills && <button type="button" onClick={() => props.onMoney("due")}>{h.open}</button>}</h3>
                  {lateBills.length > 0 && (
                    <button type="button" className="tli" onClick={() => props.onMoney("due")}>
                      <CatIcon name={lateBills[0].category || "other"} size={36} />
                      <span className="row-t"><b>{fill(lateBills.length === 1 ? h.briefLate1 : h.briefLateN, lateBills.length)}</b><small>{names(lateBills)}</small></span>
                      <span className="row-amt bad">{about(lateBills)}</span>
                    </button>
                  )}
                  {soonBills.length > 0 && (
                    <button type="button" className="tli" onClick={() => props.onMoney("due")}>
                      <CatIcon name={soonBills[0].category || "other"} size={36} />
                      <span className="row-t"><b>{fill(soonBills.length === 1 ? h.briefSoon1 : h.briefSoonN, soonBills.length)}</b><small>{names(soonBills)}</small></span>
                      <span className="row-amt">{about(soonBills)}</span>
                    </button>
                  )}
                  {lateInvoices.length > 0 && (
                    <button type="button" className="tli" onClick={() => props.onMoney(lateInvoices.some((v) => ready(v.id)) ? "reminders" : "invoices")}>
                      <CatIcon name="invoice" size={36} />
                      <span className="row-t">
                        <b>{lateInvoices.length === 1 ? h.owes.replace("{who}", lateInvoices[0].client) : fill(h.briefOwesN, new Set(lateInvoices.map((v) => v.client)).size)}</b>
                        <small>{lateInvoices.some((v) => ready(v.id)) ? h.reminderReady : h.late}</small>
                      </span>
                      <span className="row-amt plus">{sum(lateInvoices.map((v) => ({ amount: v.total, currency: v.currency })))}</span>
                    </button>
                  )}
                  {month && budgetLine && (
                    <button type="button" className="tli col" onClick={() => props.onMoney("budget")}>
                      <span className="tli-row">
                        <CatIcon name="income" size={36} />
                        <span className="row-t"><b>{h.budgets}</b><small className={budgetLine.cls}>{budgetLine.text}</small></span>
                      </span>
                      {limit > 0 && (
                        <span className="track"><span className={`fill ${month.spent > limit ? "over" : month.spent > limit * 0.85 ? "near" : ""}`}
                          style={{ width: `${Math.min(100, (month.spent / limit) * 100)}%`, ["--c" as string]: "var(--ok)" }} /></span>
                      )}
                    </button>
                  )}
                  {!lateBills.length && !soonBills.length && !lateInvoices.length && !month && <p className="tmuted">{h.nothingNeeds}</p>}
                </div>
              )}
            </aside>
          </div>
        </div>
      </section>
    );

  // ---------- 4. the money overview ----------
  return (
    <section className="home" aria-label={t.nav.home}>
      <div className="home-in">
        <div className="hello">
          <div>
            <div className="hello-date">{date}</div>
            <h1>{hello}</h1>
          </div>
          {working}
        </div>
        {askBox}
        {chips}

        {mayBudget && month && <MonthCard t={t} m={month} onOpen={() => props.onMoney("budget")} />}

        <div className="sec">
          <h2>{h.needs}</h2>
          {mayBills && <button type="button" onClick={() => props.onMoney("due")}>{h.seeAll}</button>}
        </div>
        {needs.length === 0 ? (
          <p className="home-empty">{h.nothingNeeds}</p>
        ) : (
          <div className="needs">
            {needs.map((n) => (
              <button type="button" key={n.key} className="need" onClick={n.open}>
                <CatIcon name={n.cat} />
                <span>
                  <b>{n.title}</b>
                  <small className={n.late ? "bad" : ""}>{n.when}</small>
                </span>
                {n.amount && <span className={`need-amt ${n.plus ? "plus" : ""}`}>{n.amount}</span>}
              </button>
            ))}
          </div>
        )}

        {mayBudget && month && month.rows.some((r) => r.limit) && (
          <>
            <div className="sec">
              <h2>{h.budgets}</h2>
              <button type="button" onClick={() => props.onMoney("budget")}>{h.all}</button>
            </div>
            <div className="budgets">
              {month.rows.filter((r) => r.limit).map((r) => {
                const p = Math.min(100, (r.spent / (r.limit || 1)) * 100);
                return (
                  <button type="button" key={r.category} className="bud" onClick={() => props.onMoney("budget")}>
                    <span className="bud-top">
                      <CatIcon name={r.category} size={40} />
                      <span>
                        <b>{catName(t, r.category)}</b>
                        <small>{money(Math.max(0, (r.limit || 0) - r.spent), month.currency)} {h.left2} {money(r.limit || 0, month.currency)}</small>
                      </span>
                    </span>
                    <span className="track">
                      <span className={`fill ${p >= 100 ? "over" : p >= 85 ? "near" : ""}`} style={{ width: `${p}%`, ["--c" as string]: category(r.category).colour }} />
                    </span>
                  </button>
                );
              })}
            </div>
          </>
        )}

        {mayBudget && month && (
          <>
            <div className="sec">
              <h2>{h.recent}</h2>
            </div>
            {month.entries.length === 0 ? (
              <p className="home-empty">{h.nothingYet}</p>
            ) : (
              <div className="list">
                {[...month.entries].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 6).map((e) => (
                  <button type="button" key={e.id} className="row" onClick={() => props.onMoney("budget")}>
                    <CatIcon name={e.kind === "income" ? "income" : e.category} />
                    <span className="row-t">
                      <b>{e.note || catName(t, e.category)}</b>
                      <small>{catName(t, e.category)} · {e.date}</small>
                    </span>
                    <span className={`row-amt ${e.kind === "income" ? "plus" : ""}`}>
                      {e.kind === "income" ? "+ " : "− "}{money(e.amount, e.currency)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </>
        )}
        {props.ready && !mayBudget && !mayBills && !mayInvoices && <p className="home-empty">{h.noMoney}</p>}
      </div>
    </section>
  );
}

/** The message box of the Home page: Enter sends to the chat; an empty Enter just opens the chat. */
function AskBox({ t, value: ask, onChange: setAsk, onAsk, onChat, big }: { t: Strings; value: string; onChange: (s: string) => void;
  onAsk: (s: string) => void; onChat: () => void; big: boolean }) {
  return (
    <form
      className={`home-ask ${big ? "big" : ""}`}
      onSubmit={(e) => {
        e.preventDefault();
        const text = ask.trim();
        if (!text) return onChat();
        onAsk(text);
        setAsk("");
      }}
    >
      <Icon name="examples" />
      <input value={ask} onChange={(e) => setAsk(e.target.value)} placeholder={t.homeP.ask} aria-label={t.homeP.ask} />
      <button type="submit" className="go" aria-label={t.send}>
        <Icon name="send" size={18} />
      </button>
    </form>
  );
}

/** This month: what is left, money in and out, and how the spending grew day by day (against the budget line). */
function MonthCard({ t, m, onOpen }: { t: Strings; m: BudgetMonth; onOpen: () => void }) {
  const h = t.homeP;
  const days = new Date(Number(m.month.slice(0, 4)), Number(m.month.slice(5, 7)), 0).getDate();
  const daily = new Array(days).fill(0);
  for (const e of m.entries) if (e.kind === "expense" && e.currency === m.currency) daily[Number(e.date.slice(8, 10)) - 1] += e.amount;
  for (const b of m.bills) if (b.currency === m.currency) daily[Number(b.date.slice(8, 10)) - 1] += b.amount;
  const now = new Date();
  const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}` === m.month;
  const upTo = thisMonth ? now.getDate() : days;
  const pts: number[] = [];
  let run = 0;
  for (let i = 0; i < upTo; i++) pts.push((run += daily[i]));
  const limit = m.total_limit ?? 0;
  const top = Math.max(limit, run, 1) * 1.08;
  const W = 300, H = 80;
  const xy = pts.map((v, i) => [(i / Math.max(1, days - 1)) * W, H - (v / top) * H]);
  const line = xy.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const end = xy.length ? xy[xy.length - 1][0].toFixed(1) : "0";
  const status = !limit ? null : m.spent > limit ? ["bad", h.over] : m.spent > limit * 0.85 ? ["warn", h.near] : ["ok", h.onTrack];
  return (
    <button type="button" className="month" onClick={onOpen}>
      <span className="month-top">
        <span>{monthName(m.month)}</span>
        {status && <span className={`tagx ${status[0]}`}>{status[1]}</span>}
      </span>
      <span className="month-big">{money(limit ? limit - m.spent : m.spent, m.currency)}</span>
      <span className="month-sub">{limit ? h.left : h.spentMonth}</span>
      {pts.length > 1 && (
        <svg className="month-chart" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
          <defs>
            <linearGradient id="month-fill" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0" stopColor="var(--accent)" stopOpacity=".45" />
              <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
            </linearGradient>
          </defs>
          {limit > 0 && <line x1="0" x2={W} y1={H - (limit / top) * H} y2={H - (limit / top) * H} className="month-limit" />}
          <path d={`${line} L${end},${H} L0,${H} Z`} fill="url(#month-fill)" />
          <path d={line} className="month-line" />
        </svg>
      )}
      <span className="month-row">
        <span><i className="dot in" />{h.inn} <b>{money(m.income, m.currency)}</b></span>
        <span><i className="dot out" />{h.spent} <b>{money(m.spent, m.currency)}</b></span>
        {limit > 0 && <span className="dim">- - {h.budget} {money(limit, m.currency)}</span>}
      </span>
    </button>
  );
}
