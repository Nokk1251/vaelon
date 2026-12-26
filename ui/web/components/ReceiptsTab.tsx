"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { VaelonApi, type MadeFile, type ReceiptPreview, type ReceiptsOverview } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import { money } from "./BillsPanel";
import { monthName } from "@/lib/locale";
import { catName } from "@/lib/coreText";

type Draft = ReceiptPreview & { refused?: string; edit: { shop: string; amount: string; currency: string; date: string; vat: string; category: string;
  number: string } };
const pad = (n: number) => String(n).padStart(2, "0");
const thisMonth = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
};
const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};
const lastMonth = () => {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() - 1);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
};
const cents = (c: number | null | undefined) => (c == null ? "" : (c / 100).toFixed(2));

/** Paying > Receipts (issue #45): photos / PDFs of receipts are read and SHOWN first; the user checks the fields and
 *  saves each as an expense (the file is kept with it), or keeps it with a payment a bank statement brought in.
 *  Below: the month's pack for the accountant - nothing is sent, the user passes it on. */
export default function ReceiptsTab(props: { token: string; t: Strings; business: boolean; onNote: (s: string) => void; onFile: (f: MadeFile) => void }) {
  const { token, t, onNote } = props;
  const [data, setData] = useState<ReceiptsOverview | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [reading, setReading] = useState(0);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [month, setMonth] = useState(thisMonth());
  const [pack, setPack] = useState<{ month: string; zip: boolean; docs: boolean | null }>({ month: lastMonth(), zip: true, docs: null });
  const picker = useRef<HTMLInputElement>(null);

  const seq = useRef(0); // only the newest answer is shown when the user pages through months quickly
  const load = useCallback(async () => {
    const n = ++seq.current;
    try {
      const r = await new VaelonApi(token).receipts(month);
      if (n !== seq.current) return;
      setData(r);
      setFailed(false);
    } catch {
      if (n === seq.current) setFailed(true);
    }
  }, [token, month]);

  useEffect(() => {
    void load();
  }, [load]);

  // each file: upload it, read it, show what was read - nothing is saved until the user presses Save
  const pick = async (files: FileList | null) => {
    if (!files || !files.length) return;
    const api = new VaelonApi(token);
    const list = Array.from(files).slice(0, 20);
    setReading(list.length);
    for (const f of list) {
      try {
        const up = await api.upload(f);
        const r = await api.receiptsAct({ action: "preview", path: up.path });
        if (r.ok && r.fields) {
          const p = r as ReceiptPreview;
          setDrafts((d) => [...d, { ...p, edit: { shop: p.fields.shop, amount: cents(p.fields.amount), currency: p.fields.currency || data?.currency || "EUR",
            date: p.fields.date, vat: cents(p.fields.vat), category: p.fields.category, number: p.fields.number } }]);
        } else onNote(`${f.name}: ${r.error || t.rcptReadFail}`);
      } catch (e) {
        onNote(`${f.name}: ${e instanceof Error ? e.message : t.rcptReadFail}`);
      }
      setReading((n) => n - 1);
    }
    if (picker.current) picker.current.value = "";
  };

  const change = (path: string, part: Partial<Draft["edit"]>) =>
    setDrafts((d) => d.map((x) => (x.path === path ? { ...x, edit: { ...x.edit, ...part } } : x)));
  const drop = (path: string) => setDrafts((x) => x.filter((d) => d.path !== path));

  const save = async (d: Draft, link = "") => {
    setBusy(true);
    try {
      // "Save anyway" only after the user saw why it may be a duplicate
      const r = await new VaelonApi(token).receiptsAct({ action: "save", path: d.path, link, fields: d.edit,
        force: !link && d.refused === JSON.stringify(d.edit) });
      if (r.ok) {
        onNote([link ? t.rcptLinked : t.rcptSaved, r.warning].filter(Boolean).join(" "));
        drop(d.path);
        await load();
      } else if (r.duplicates && r.duplicates.length) {
        setDrafts((x) => x.map((y) => (y.path === d.path ? { ...y, duplicates: r.duplicates!, refused: JSON.stringify(d.edit) } : y)));
        onNote(r.error || t.rcptSaveFail);
      } else onNote(r.error || t.rcptSaveFail);
    } catch {
      onNote(t.rcptSaveFail);
    }
    setBusy(false);
  };

  const skip = (d: Draft) => {
    drop(d.path);
    void new VaelonApi(token).receiptsAct({ action: "discard", path: d.path }).catch(() => undefined);
  };

  const makePack = async () => {
    setBusy(true);
    try {
      const docs = pack.docs ?? data?.documents_only ?? false;
      const r = await new VaelonApi(token).receiptsAct({ action: "pack", month: pack.month, zip: pack.zip, documents_only: docs });
      if (r.ok && r.text) {
        onNote(r.text);
        const path = r.workbook || "";  // the workbook opens in Excel; the folder and the .zip are next to it
        if (path) props.onFile({ path, name: path.split(/[\\/]/).pop() || path, kb: r.kb ?? 1 });
      } else onNote(r.error || t.rcptPackFail);
    } catch {
      onNote(t.rcptPackFail);
    }
    setBusy(false);
  };

  if (!data) return <p className="muted small" role="status">{failed ? t.rcptFail : t.loading}</p>;
  const why: Record<string, string> = { same_file: t.rcptDupFile, same_receipt: t.rcptDupSame, bank: t.rcptDupBank, paid_bill: t.rcptDupBill };

  return (
    <>
      <p className="muted small">{t.rcptIntro}</p>
      {data.vision !== "local" && <p className="small late">{t.rcptCloud.replace("{who}", data.vision)}</p>}
      {data.may_write && (
        <div className="calrow">
          <input ref={picker} type="file" multiple accept=".jpg,.jpeg,.png,.webp,.pdf,.docx,.txt" hidden
            onChange={(e) => void pick(e.target.files)} />
          <button type="button" className="btn" disabled={reading > 0} onClick={() => picker.current?.click()}>
            {reading > 0 ? t.rcptReading.replace("{n}", String(reading)) : t.rcptAdd}
          </button>
        </div>
      )}
      {drafts.map((d) => (
        <div key={d.path} className="remcard">
          <p className="remhead"><b>{d.name}</b>{d.fields.amount == null && <span className="late"> · {t.rcptNoAmount}</span>}
            {d.fields.refund && <span className="late"> · {t.rcptRefund}</span>}
            {d.partial && <span className="late"> · {t.rcptPartial.replace("{what}", d.partial)}</span>}</p>
          <div className="calform">
            <div className="calrow">
              <input aria-label={t.rcptShop} placeholder={t.rcptShop} maxLength={80} value={d.edit.shop} onChange={(e) => change(d.path, { shop: e.target.value })} />
              <input aria-label={t.rcptAmount} placeholder={t.rcptAmount} inputMode="decimal" className="narrow" value={d.edit.amount}
                onChange={(e) => change(d.path, { amount: e.target.value })} />
              <select aria-label={t.rcptCurrency} value={d.edit.currency} onChange={(e) => change(d.path, { currency: e.target.value })}>
                {data.currencies.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="calrow">
              <input type="date" aria-label={t.rcptDate} value={d.edit.date} max={today()}
                onChange={(e) => change(d.path, { date: e.target.value })} />
              <input aria-label={t.rcptVat} placeholder={t.rcptVat} inputMode="decimal" className="narrow" value={d.edit.vat}
                onChange={(e) => change(d.path, { vat: e.target.value })} />
              <select aria-label={t.rcptCategory} value={d.edit.category} onChange={(e) => change(d.path, { category: e.target.value })}>
                {data.categories.map((c) => <option key={c} value={c}>{catName(t, c)}</option>)}
              </select>
            </div>
          </div>
          {d.duplicates.map((x) => (
            <p key={`${x.why}-${x.id}`} className="small late">
              {why[x.why]}: {x.date} · {money(x.amount, x.currency)} · {x.note}
              {x.link && (
                <button type="button" className="btn ghost" disabled={busy || !d.edit.amount} onClick={() => void save(d, x.id)}>{t.rcptKeepWith}</button>
              )}
            </p>
          ))}
          <div className="billacts remacts">
            <button type="button" className="btn" disabled={busy || !d.edit.amount || !d.edit.date} onClick={() => void save(d)}>
              {d.refused === JSON.stringify(d.edit) ? t.rcptSaveAnyway : t.rcptSave}
            </button>
            <button type="button" className="btn ghost" onClick={() => skip(d)}>{t.rcptSkip}</button>
          </div>
        </div>
      ))}
      <div className="calnav">
        <span className="small">{t.rcptKept}</span>
        <input type="month" aria-label={t.rcptMonth} value={month} max={thisMonth()} onChange={(e) => e.target.value && setMonth(e.target.value)} />
      </div>
      {data.receipts.length === 0 ? <p className="muted">{t.rcptNone.replace("{m}", monthName(data.month))}</p> : data.receipts.map((r) => (
        <div key={r.id} className="billrow">
          <span className="billwho"><b>{r.shop}</b> <em>· {catName(t, r.category)}</em></span>
          <span className="billsum">{money(r.amount, r.currency)}</span>
          <span className="billwhen">{r.date}{r.vat != null && <span className="muted"> · {t.rcptVat} {money(r.vat, r.currency)}</span>}</span>
          <span className="billacts">
            <button type="button" className="btn ghost" onClick={() => void new VaelonApi(token).open(r.file).catch(() => onNote(t.fileOpenFail))}>{t.rcptOpen}</button>
          </span>
        </div>
      ))}
      {data.may_export && props.business && (
        <>
          <h4 className="remsub">{t.rcptPackTitle}</h4>
          <p className="muted small">{t.rcptPackIntro}</p>
          <div className="calrow rcptpack">
            <input type="month" aria-label={t.rcptMonth} value={pack.month} max={thisMonth()}
              onChange={(e) => e.target.value && setPack({ ...pack, month: e.target.value })} />
            <label className="small">
              <input type="checkbox" checked={pack.zip} onChange={(e) => setPack({ ...pack, zip: e.target.checked })} /> {t.rcptZip}
            </label>
            <label className="small" title={t.rcptDocsHint}>
              <input type="checkbox" checked={pack.docs ?? data.documents_only}
                onChange={(e) => setPack({ ...pack, docs: e.target.checked })} /> {t.rcptDocs}
            </label>
            <button type="button" className="btn" disabled={busy} onClick={() => void makePack()}>{t.rcptMakePack}</button>
          </div>
        </>
      )}
    </>
  );
}
