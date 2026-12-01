"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { VaelonApi, type CashFlow } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import { money, type MoneyTab } from "./BillsPanel";
import Icon from "./Icon";
import { locale } from "@/lib/locale";

const HORIZONS = [30, 60, 90];
const short = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(locale(), { day: "numeric", month: "short" });

/** Planning > Cash flow (issue #42, look of #67): what comes in and goes out, week by week, from what Vaelon already
 *  knows (unpaid invoices and bills, repeating bills, the usual income and spending of the last 3 months). Deals are
 *  shown apart and never counted. Nothing here moves money; the balance is a number the user types in. */
export default function CashFlowTab(props: { token: string; t: Strings; onNote: (s: string) => void; onOpen?: (tab: MoneyTab) => void }) {
  const { token, t, onNote, onOpen } = props;
  const c = t.cf;
  const [days, setDays] = useState(90);
  const [data, setData] = useState<CashFlow | null>(null);
  const [balance, setBalance] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const req = useRef(0); // only the newest answer is shown (quick clicks on 30 / 60 / 90)

  const load = useCallback(async () => {
    const n = ++req.current;
    setLoading(true);
    try {
      const f = await new VaelonApi(token).cashflow(days);
      if (n !== req.current) return;
      setData(f);
      setFailed(false);
    } catch {
      if (n !== req.current) return;
      setFailed(true);
    }
    setLoading(false);
  }, [token, days]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveBalance = async (value: string) => {
    setBusy(true);
    try {
      const r = await new VaelonApi(token).budgetAct({ action: "balance", amount: value });
      onNote(r.ok ? (value ? t.cfBalanceSaved : t.cfBalanceRemoved) : r.error || t.budgetFail);
      if (r.ok) setBalance("");
      await load();
    } catch {
      onNote(t.budgetFail);
    }
    setBusy(false);
  };

  if (!data) return <p className="muted small" role="status">{failed ? t.cfFail : t.cfLoading}</p>;
  const cur = data.currency;
  const known = data.balance !== null;
  const peak = Math.max(1, ...data.weeks.map((w) => Math.max(w.in, w.out)));
  const possible = data.possible.reduce((s, p) => s + p.weighted, 0);
  const net = data.in_total - data.out_total;

  /** One "worth a look" card; the whole card opens the list it is about. */
  const look = (kind: "in" | "out" | "undated" | "deals", title: string, sum: number, sub: string, tab: keyof typeof c.see,
    extra?: ReactNode) => {
    const inside = (
      <>
        <span className="cf-look-t">{title}</span>
        <b>{money(sum, cur)}</b>
        <small>{sub}</small>
        {extra}
        {onOpen && <span className="cf-look-go">{c.see[tab]} <Icon name="next" size={14} /></span>}
      </>
    );
    return onOpen ? (
      <button key={kind} type="button" className={`cf-look ${kind}`} onClick={() => onOpen(tab)}>{inside}</button>
    ) : (
      <div key={kind} className={`cf-look ${kind}`}>{inside}</div>
    );
  };

  return (
    <div className="cashflow">
      <div className="cf-top">
        <div className="cf-range" role="group" aria-label={c.range}>
          {HORIZONS.map((n) => (
            <button key={n} type="button" className={days === n ? "on" : ""} aria-pressed={days === n} onClick={() => setDays(n)}>
              {t.cfDays.replace("{n}", String(n))}
            </button>
          ))}
        </div>
      </div>

      {data.short_week && (
        <p className="cf-alert" role="alert">{t.cfShort.replace("{week}", short(data.short_week))}</p>
      )}

      <div className="cf-kpis" aria-busy={loading}>
        <div className="cf-kpi in">
          <span>{c.comingIn}</span>
          <b>{money(data.in_total, cur)}</b>
          <small>{c.nextDays.replace("{n}", String(data.days))}</small>
        </div>
        <div className="cf-kpi out">
          <span>{c.goingOut}</span>
          <b>{money(data.out_total, cur)}</b>
          <small>{c.nextDays.replace("{n}", String(data.days))}</small>
        </div>
        {known && data.lowest ? (
          <div className={`cf-kpi ${data.lowest.balance < 0 ? "out" : "low"}`}>
            <span>{c.lowest}</span>
            <b>{money(data.lowest.balance, cur)}</b>
            <small>{c.weekOf.replace("{date}", short(data.lowest.week))}</small>
          </div>
        ) : (
          <div className={`cf-kpi ${net < 0 ? "out" : "low"}`}>
            <span>{t.cfChange}</span>
            <b>{net > 0 ? "+" : ""}{money(net, cur)}</b>
            <small>{c.noBalance}</small>
          </div>
        )}
      </div>

      <form className="cf-balance" onSubmit={(e) => { e.preventDefault(); if (balance.trim()) void saveBalance(balance.trim()); }}>
        <div className="cf-balance-t">
          <b>{t.cfBalanceNow}</b>
          <small>{known ? `${money(data.balance ?? 0, cur)} · ${t.cfBalanceAsOf.replace("{date}", data.balance_on ? short(data.balance_on) : "-")}` : t.cfNoBalance}</small>
        </div>
        <div className="cf-balance-f">
          <input value={balance} onChange={(e) => setBalance(e.target.value)} inputMode="decimal" disabled={busy}
            placeholder={t.cfBalancePlaceholder.replace("{cur}", cur)} aria-label={t.cfBalanceNow} />
          <button type="submit" className="btn" disabled={busy || !balance.trim()}>{known ? c.update : t.cfBalanceSave}</button>
          {known && (
            <button type="button" className="btn ghost" disabled={busy} onClick={() => void saveBalance("")}>{t.cfBalanceClear}</button>
          )}
        </div>
      </form>

      {failed && <p className="small bad" role="alert">{t.cfFail}</p>}
      <div className="cf-weeks">
        <table className="cf-table" aria-label={t.cfTable} aria-busy={loading} style={{ opacity: loading ? 0.6 : 1 }}>
          <thead>
            <tr><th>{t.cfWeek}</th><th>{t.cfIn}</th><th>{t.cfOut}</th><th>{known ? t.cfBalance : t.cfChange}</th></tr>
          </thead>
          <tbody>
            {data.weeks.map((w) => (
              <tr key={w.from} className={known && w.balance < 0 ? "neg" : ""}>
                <td>{short(w.from)}</td>
                <td>
                  <span className="cf-bar in" style={{ width: `${(w.in / peak) * 100}%` }} />
                  {w.in ? money(w.in, cur) : "–"}
                </td>
                <td>
                  <span className="cf-bar out" style={{ width: `${(w.out / peak) * 100}%` }} />
                  {w.out ? money(w.out, cur) : "–"}
                </td>
                <td className={w.balance < 0 ? "bad" : ""}>{money(w.balance, cur)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {(data.late_in > 0 || data.late_out > 0 || data.undated_out > 0 || possible > 0) && (
        <>
          <h4 className="budhead">{c.worthALook}</h4>
          <div className="cf-looks">
            {data.late_in > 0 && look("in", c.lateInTitle, data.late_in, c.lateInSub, "invoices")}
            {data.late_out > 0 && look("out", c.lateOutTitle, data.late_out, c.lateOutSub, "due")}
            {data.undated_out > 0 && look("undated", c.undatedTitle, data.undated_out, c.undatedSub, "due")}
            {possible > 0 && look("deals", c.possibleTitle, possible, c.possibleSub, "deals",
              <span className="cf-deals">
                {data.possible.slice(0, 3).map((p, i) => (
                  <span key={`${i}-${p.client}`}>{p.client}{p.title ? ` · ${p.title}` : ""} <em>{money(p.weighted, cur)} · {short(p.close)}</em></span>
                ))}
                {data.possible.length > 3 && <span className="muted">{c.more.replace("{n}", String(data.possible.length - 3))}</span>}
              </span>)}
          </div>
        </>
      )}
      {Object.keys(data.apart).length > 0 && (
        <p className="muted small">
          {t.cfApart} {Object.entries(data.apart).map(([k, v]) => `${money(Math.abs(v), k)} ${v < 0 ? t.cfOutShort : t.cfInShort}`).join(", ")}
        </p>
      )}
      <p className="muted small">{t.cfHow}</p>
    </div>
  );
}
