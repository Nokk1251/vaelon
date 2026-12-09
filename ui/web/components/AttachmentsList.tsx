"use client";

import { useCallback, useEffect, useState } from "react";
import { VaelonApi, type AttachedFiles } from "@/lib/vaelonApi";
import type { Strings } from "@/lib/i18n";
import { locale } from "@/lib/locale";

const DAYS = [7, 30, 90, 365]; // the same choices the core accepts (attachments.KEEP_DAYS without 0 = never)

/** Settings > Memory and folders > Attached files (issue #58): every file attached in the app is an ordinary copy in the
 *  output folder. See them, open them, delete them (one, all, or the old ones), and choose an automatic cleanup. The
 *  core deletes only files inside the Attachments folders, whatever this page sends. */
export default function AttachmentsList(props: { token: string; t: Strings; days: number; busy: boolean;
  onDays: (days: number) => void }) {
  const { token, t, days, busy, onDays } = props;
  const [data, setData] = useState<AttachedFiles | null>(null);
  const [working, setWorking] = useState(false);
  const [ask, setAsk] = useState<string | null>(null); // a path, "all" or "old": waiting for "Delete" / "Keep"
  const [turnOn, setTurnOn] = useState<number | null>(null); // the automatic cleanup chosen, waiting for "Turn on"
  const [old, setOld] = useState(30);
  const [note, setNote] = useState("");
  const [problem, setProblem] = useState("");

  const load = useCallback(async () => {
    try {
      setData(await new VaelonApi(token).attachments());
    } catch (e) {
      setProblem(e instanceof Error ? e.message : t.settingsFail);
    }
  }, [token, t.settingsFail]);

  useEffect(() => {
    void load();
  }, [load]);

  const act = async (body: { action: "delete"; paths: string[] } | { action: "clear"; days: number } | { action: "adopt"; path: string }) => {
    setWorking(true);
    setProblem("");
    setNote("");
    try {
      const r = await new VaelonApi(token).attachmentsAct(body);
      if (!r.ok) setProblem(r.error || t.settingsFail);
      else {
        if (r.files) setData({ files: r.files, count: r.count ?? 0, kb: r.kb ?? 0, folders: r.folders ?? [], days: r.days ?? 0,
          older: r.older ?? {}, records_unread: !!r.records_unread, unmarked: r.unmarked ?? [], kept: r.kept ?? 0 });
        if (body.action !== "adopt") setNote(t.attDeleted.replace("{n}", String(r.deleted ?? 0)));
      }
    } catch (e) {
      setProblem(e instanceof Error ? e.message : t.settingsFail);
    }
    setAsk(null);
    setWorking(false);
  };

  const open = async (path: string) => {
    setProblem("");
    try {
      await new VaelonApi(token).open(path);
    } catch (e) {
      setProblem(e instanceof Error ? e.message : t.settingsFail);
    }
  };

  const confirmRow = (yes: () => void) => (
    <span className="chatask">
      <button type="button" className="btn" disabled={working} onClick={yes}>{t.attDelete}</button>
      <button type="button" className="btn ghost" disabled={working} onClick={() => setAsk(null)}>{t.attKeep}</button>
    </span>
  );

  return (
    <>
      <p className="muted small">{t.attIntro}</p>
      {data === null && !problem && <p className="muted small" role="status">{t.loading}</p>}
      {data && (data.count ? (
        <>
          <p className="small">
            {t.attCounts.replace("{n}", String(data.count)).replace("{kb}", data.kb.toLocaleString(locale()))}
            {data.kept ? ` · ${t.attKeptNote.replace("{n}", String(data.kept))}` : ""}
            {data.files.length < data.count ? ` · ${t.attMore.replace("{shown}", String(data.files.length))}` : ""}
          </p>
          {data.files.map((f) => (
            <div key={f.path} className="row">
              <code className="url" title={f.path}>{f.name}</code>
              <p className="small muted">
                {f.where} · {f.kb.toLocaleString(locale())} KB · {new Date(f.modified * 1000).toLocaleDateString(locale())}
              </p>
              {f.in_use && <p className="small muted">{t.attInUse}</p>}
              {ask === f.path ? confirmRow(() => void act({ action: "delete", paths: [f.path] })) : (
                <span className="row-actions">
                  {f.openable && (
                    <button type="button" className="btn ghost" disabled={working} onClick={() => void open(f.path)}
                      aria-label={`${t.attOpen}: ${f.name}`}>{t.attOpen}</button>
                  )}
                  {!f.in_use && (
                    <button type="button" className="btn ghost" disabled={working} onClick={() => setAsk(f.path)}
                      aria-label={`${t.attDelete}: ${f.name}`}>{t.attDelete}</button>
                  )}
                </span>
              )}
            </div>
          ))}
          <div className="row-actions">
            {ask === "all" ? (
              <>
                <span className="small">{t.attAskAll.replace("{n}", String(data.count - data.kept))}</span>
                {confirmRow(() => void act({ action: "clear", days: 0 }))}
              </>
            ) : ask === "old" ? (
              <>
                <span className="small">{t.attAskOld.replace("{d}", String(old))}</span>
                {confirmRow(() => void act({ action: "clear", days: old }))}
              </>
            ) : (
              <>
                <button type="button" className="btn ghost" disabled={working} onClick={() => setAsk("all")}>{t.attDeleteAll}</button>
                <label className="field-line">
                  <span>{t.attDeleteOld}</span>
                  <select value={old} disabled={working} onChange={(e) => setOld(Number(e.target.value))}>
                    {DAYS.map((d) => <option key={d} value={d}>{t.attDays.replace("{d}", String(d))}</option>)}
                  </select>
                </label>
                <button type="button" className="btn ghost" disabled={working} onClick={() => setAsk("old")}>{t.attDelete}</button>
              </>
            )}
          </div>
        </>
      ) : (
        <p className="muted small">{t.attEmpty}</p>
      ))}
      {data?.records_unread && <p className="small bad">{t.attUnread}</p>}
      {data?.unmarked.map((u) => (
        <div key={u.path} className="row-actions">
          <span className="small">{t.attUnmarked.replace("{path}", u.path)}</span>
          {ask === "adopt:" + u.path ? (
            <>
              <span className="small">
                {t.attAdoptAsk.replace("{n}", String(u.count))}
                {u.auto ? ` ${t.attAdoptAuto.replace("{k}", String(u.auto))}` : ""}
              </span>
              <span className="chatask">
                <button type="button" className="btn" disabled={working} onClick={() => void act({ action: "adopt", path: u.path })}>
                  {t.attAdopt}
                </button>
                <button type="button" className="btn ghost" disabled={working} onClick={() => setAsk(null)}>{t.attKeep}</button>
              </span>
            </>
          ) : (
            <button type="button" className="btn ghost" disabled={working} onClick={() => setAsk("adopt:" + u.path)}>
              {t.attAdopt}
            </button>
          )}
        </div>
      ))}
      <label className="field-line">
        <span>{t.attAuto}</span>
        <select value={turnOn ?? days} disabled={busy || working} onChange={(e) => {
          const d = Number(e.target.value);
          // turning it on (or changing it) deletes at once: ask first, naming how many files go now
          if (d > 0 && d !== days) setTurnOn(d);
          else { setTurnOn(null); if (d !== days) onDays(d); }
        }}>
          <option value={0}>{t.attAutoNever}</option>
          {DAYS.map((d) => <option key={d} value={d}>{t.attAutoAfter.replace("{d}", String(d))}</option>)}
        </select>
      </label>
      {turnOn !== null && (
        <div className="row-actions">
          <span className="small">{t.attAutoAsk.replace("{d}", String(turnOn)).replace("{n}", data ? String(data.older?.[String(turnOn)] ?? 0) : "?")}</span>
          <span className="chatask">
            <button type="button" className="btn" disabled={busy} onClick={() => { onDays(turnOn); setTurnOn(null); window.setTimeout(() => void load(), 8000); }}>
              {t.attAutoYes}
            </button>
            <button type="button" className="btn ghost" onClick={() => setTurnOn(null)}>{t.attKeep}</button>
          </span>
        </div>
      )}
      <p className="muted small">{t.attAutoNote}</p>
      {problem && <p className="small bad" role="status">{problem}</p>}
      {note && !problem && <p className="small good" role="status">{note}</p>}
    </>
  );
}
