"use client";

import { useEffect, useState } from "react";
import { VaelonApi, type BillsOverview, type BudgetMonth, type CalEvent, type PayReminder } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import { category } from "@/lib/categories";
import Icon from "./Icon";
import { money, tabAllowed, type MoneyTab } from "./BillsPanel";

const DAY = 86_400_000;
const dayDiff = (a: string, b: string) => Math.round((Date.parse(a.slice(0, 10)) - Date.parse(b.slice(0, 10))) / DAY);
const pad = (n: number) => String(n).padStart(2, "0");
/** Today as YYYY-MM-DD in the LOCAL time zone (toISOString would give the UTC day). */
const localDay = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fill = (s: string, n: number) => s.replace("{n}", String(n));

/** A round icon in the colour of its category. */
export function CatIcon({ name, size = 44 }: { name: string; size?: number }) {
  const c = category(name);
  return (
    <span className="cat-ic" style={{ ["--c" as string]: c.colour, width: size, height: size }}>
      <Icon name={c.icon} size={Math.round(size * 0.45)} />
    </span>
  );
}

type Need = { key: string; cat: string; title: string; when: string; late: boolean; amount: string; plus?: boolean; open: () => void };

/** The home page: what needs you today, how this month's money looks, the budgets and what happened lately.
 *  It only reads. Every change happens in the sections (or by asking Vaelon), so nothing here can move money. */
export default function HomePage(props: {
  token: string; t: Strings; perms: string[] | null; owner: boolean; ready: boolean; hello: string; refresh: number;
  working: number; asking: boolean;
  onAsk: (text: string) => void; onChat: () => void; onMoney: (tab: MoneyTab) => void; onCalendar: () => void;
}) {
  const { token, t, perms, owner } = props;
  const h = t.homeP;
  const mayBudget = tabAllowed("budget", perms);
  const mayBills = tabAllowed("due", perms);
  const mayInvoices = tabAllowed("invoices", perms);
  const [month, setMonth] = useState<BudgetMonth | null>(null);
  const [bills, setBills] = useState<BillsOverview | null>(null);
  const [drafts, setDrafts] = useState<PayReminder[]>([]);
  const [next, setNext] = useState<{ ev: CalEvent; label: string } | null>(null);
  const [ask, setAsk] = useState("");

  useEffect(() => {
    if (!owner) setNext(null); // the calendar is the owner's alone
    if (!props.ready) return; // who is here is not known yet: ask for nothing
    const api = new VaelonApi(token);
    let live = true;
    if (mayBudget) api.budget().then((m) => live && setMonth(m)).catch(() => undefined);
    if (mayBills || mayInvoices) api.bills().then((b) => live && setBills(b)).catch(() => undefined);
    if (mayInvoices) api.payReminders().then((r) => live && setDrafts(r.drafts)).catch(() => undefined);
    if (owner) {
      api.calendar("", 7).then((c) => {
        const now = Date.now();
        for (const d of c.days)
          for (const ev of d.events)
            if (ev.all_day ? dayDiff(ev.start, localDay()) >= 0 : Date.parse(ev.start) >= now) {
              if (live) setNext({ ev, label: d.label });
              return;
            }
        if (live) setNext(null);
      }).catch(() => undefined);
    }
    return () => {
      live = false;
    };
  }, [token, mayBudget, mayBills, mayInvoices, owner, props.ready, props.refresh]);

  // what needs you: late or soon bills, clients who are late, the next appointment
  const needs: Need[] = [];
  if (bills) {
    const today = bills.today;
    if (mayBills)
      for (const b of [...bills.unpaid].sort((x, y) => x.due.localeCompare(y.due))) {
        if (!b.due) continue; // no due date: nothing to remind of
        const d = dayDiff(b.due, today);
        if (!Number.isFinite(d) || (!b.overdue && d > 7)) continue;
        needs.push({
          key: "b" + b.id, cat: b.category || "other", title: b.vendor, late: b.overdue,
          when: b.overdue ? fill(h.daysLate, -d) : d === 0 ? h.today : d === 1 ? h.tomorrow : fill(h.inDays, d),
          amount: money(b.amount, b.currency), open: () => props.onMoney("due"),
        });
      }
    if (mayInvoices)
      for (const v of bills.invoices.filter((x) => x.status === "unpaid" && x.overdue)) {
        const ready = drafts.some((r) => r.invoice === v.id);
        needs.push({
          key: "i" + v.id, cat: "invoice", title: h.owes.replace("{who}", v.client), late: true, plus: true,
          when: fill(h.daysLate, -dayDiff(v.due, today)) + (ready ? ` · ${h.reminderReady}` : ""),
          amount: money(v.total, v.currency), open: () => props.onMoney(ready ? "reminders" : "invoices"),
        });
      }
  }
  if (owner && next) {
    const time = next.ev.all_day ? next.label : `${next.label} · ${next.ev.start.slice(11, 16)}`;
    needs.push({ key: "e" + next.ev.id, cat: "event", title: next.ev.title, when: time, late: false, amount: "", open: props.onCalendar });
  }

  return (
    <section className="home" aria-label={t.nav.home}>
      <div className="home-in">
        <div className="hello">
          <div>
            <div className="hello-date">{new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}</div>
            <h1>{props.hello.replace(/\.$/, "")}</h1>
          </div>
          {(props.working > 0 || props.asking) && (
            <button type="button" className={`working ${props.asking ? "ask" : ""}`} onClick={props.onChat}>
              <i /> {props.asking ? h.approval : `${h.working} · ${props.working}`}
            </button>
          )}
        </div>

        <form
          className="home-ask"
          onSubmit={(e) => {
            e.preventDefault();
            const text = ask.trim();
            if (!text) return props.onChat();
            props.onAsk(text);
            setAsk("");
          }}
        >
          <Icon name="examples" />
          <input value={ask} onChange={(e) => setAsk(e.target.value)} placeholder={h.ask} aria-label={h.ask} />
          <button type="submit" className="go" aria-label={t.send}>
            <Icon name="send" size={18} />
          </button>
        </form>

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
                        <b>{r.category}</b>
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
                      <b>{e.note || e.category}</b>
                      <small>{e.category} · {e.date}</small>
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
        {!mayBudget && !mayBills && !mayInvoices && <p className="home-empty">{h.noMoney}</p>}
      </div>
    </section>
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
        <span>{m.label}</span>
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
