"use client";

import { useEffect, useState } from "react";
import { VaelonApi, type ChatMessage, type ChatRow } from "@/lib/vaelonApi";
import { STRINGS, type Lang } from "@/lib/i18n";
import { locale } from "@/lib/locale";

function when(ts: number, t: (typeof STRINGS)["en"]): string {
  const min = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
  if (min < 1) return t.chatNow;
  if (min < 60) return t.chatMin.replace("{n}", String(min));
  if (min < 60 * 24) return t.chatHours.replace("{n}", String(Math.round(min / 60)));
  return new Date(ts * 1000).toLocaleDateString(locale(), { day: "numeric", month: "short" });
}

/** Your conversations: start a new one, go back to an old one, rename or delete. Stored encrypted on this PC. */
export default function ChatsPanel(props: { token: string; lang: Lang; onClose: () => void; onNote: (s: string) => void;
  onShow: (messages: ChatMessage[], fresh: boolean) => void }) {
  const { token, lang, onClose, onNote, onShow } = props;
  const t = STRINGS[lang];
  const [rows, setRows] = useState<ChatRow[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [confirm, setConfirm] = useState<string | null>(null);
  const [files, setFiles] = useState<{ id: string; names: string[] } | null>(null); // the chat's own attached files (#58)
  const [withFiles, setWithFiles] = useState(false); // "also delete them": off until the user ticks it

  useEffect(() => {
    new VaelonApi(token)
      .chats()
      .then(setRows)
      .catch(() => onNote(t.chatsFail));
  }, [token, onNote, t.chatsFail]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const act = async (action: "new" | "open" | "delete" | "rename", id?: string, title?: string) => {
    setBusy(true);
    try {
      const was = rows?.find((r) => r.current)?.id;
      const r = await new VaelonApi(token).chatAction(action, id, title, action === "delete" && withFiles && files?.id === id);
      if (!r.ok) onNote((r.error_en ?? r.error) === "wait for the running tasks to finish first" ? t.chatBusy : r.error || t.chatsFail);
      else {
        if (r.files_kept) onNote(t.chatFilesKept.replace("{n}", String(r.files_kept)));
        setRows(r.chats);
        if (r.current !== was || action === "new") {
          onShow(r.messages, action === "new");
          if (action !== "delete") onClose();
        }
      }
    } catch {
      onNote(t.chatsFail);
    }
    setEditing(null);
    setConfirm(null);
    setFiles(null);
    setWithFiles(false);
    setBusy(false);
  };

  /** "Delete?" for one chat: also ask the core which attached files only this chat names. */
  const askDelete = (id: string) => {
    setConfirm(id);
    setFiles(null);
    setWithFiles(false);
    new VaelonApi(token)
      .chatFiles(id)
      .then((r) => setFiles({ id, names: (r.files ?? []).map((f) => f.name) }))
      .catch(() => undefined); // no answer: the chat can still be deleted, its files stay
  };

  return (
    <div className="panel-wrap" onClick={onClose}>
      <aside className="panel chats" role="dialog" aria-label={t.chats} onClick={(e) => e.stopPropagation()}>
        <div className="panel-head">
          <span className="panel-title">{t.chats}</span>
          <span className="panel-sub">{rows ? `${rows.length}` : ""}</span>
          <button className="x" onClick={onClose} aria-label={t.close}>
            ✕
          </button>
        </div>
        <div className="panel-body">
          <button type="button" className="btn wide" disabled={busy} onClick={() => void act("new")}>
            + {t.chatNew}
          </button>
          {!rows && <p className="muted scan">{t.loading}</p>}
          {rows?.map((c) => (
            <div key={c.id} className={`chatrow ${c.current ? "on" : ""}`}>
              {editing === c.id ? (
                <form
                  className="keyform"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (draft.trim()) void act("rename", c.id, draft);
                  }}
                >
                  <input autoFocus maxLength={60} aria-label={t.chatRename} value={draft} onChange={(e) => setDraft(e.target.value)} />
                  <button type="submit" className="btn" disabled={busy || !draft.trim()}>
                    {t.save}
                  </button>
                </form>
              ) : (
                <button type="button" className="chatopen" disabled={busy} onClick={() => (c.current ? onClose() : void act("open", c.id))}>
                  <b>{c.title || t.chatUntitled}</b>
                  <em>
                    {c.current ? `${t.chatOpen} · ` : ""}
                    {c.count} {t.chatMsgs} · {when(c.updated, t)}
                  </em>
                </button>
              )}
              {confirm === c.id ? (
                <span className={`chatask ${files?.id === c.id && files.names.length > 0 ? "wide" : ""}`}>
                  {files?.id === c.id && files.names.length > 0 && (
                    <label className="check small" title={files.names.join("\n")}>
                      <input type="checkbox" checked={withFiles} onChange={(e) => setWithFiles(e.target.checked)} />
                      <span>
                        {t.chatDeleteFiles.replace("{n}", String(files.names.length))}: {files.names.slice(0, 3).join(", ")}
                        {files.names.length > 3 ? ", …" : ""}
                      </span>
                    </label>
                  )}
                  <button type="button" className="btn" disabled={busy} onClick={() => void act("delete", c.id)}>
                    {t.chatDelete}
                  </button>
                  <button type="button" className="btn ghost" onClick={() => { setConfirm(null); setFiles(null); setWithFiles(false); }}>
                    {t.chatKeep}
                  </button>
                </span>
              ) : (
                editing !== c.id && (
                  <span className="chattools">
                    <button type="button" className="x" title={t.chatRename} aria-label={`${t.chatRename}: ${c.title || t.chatUntitled}`}
                      onClick={() => {
                        setDraft(c.title);
                        setEditing(c.id);
                      }}
                    >
                      ✎
                    </button>
                    <button type="button" className="x" title={t.chatDelete} aria-label={`${t.chatDelete}: ${c.title || t.chatUntitled}`}
                      onClick={() => askDelete(c.id)}>
                      🗑
                    </button>
                  </span>
                )
              )}
            </div>
          ))}
          <p className="muted small">{t.chatsNote}</p>
        </div>
      </aside>
    </div>
  );
}
