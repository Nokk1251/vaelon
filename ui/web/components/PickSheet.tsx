"use client";

import { useEffect } from "react";
import Icon from "./Icon";
import { CatIcon } from "./HomePage";

export type PickItem = { key: string; label: string; cat?: string; icon?: string; onPick: () => void };

/** A sheet that slides up from the bottom with a few big choices (the + button, "More" on the phone).
 *  Esc or a click outside closes it. */
export default function PickSheet(props: { title: string; items: PickItem[]; note?: string; noteAction?: { label: string; run: () => void };
  closeLabel: string; onClose: () => void }) {
  const { onClose } = props;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="bsheet-wrap" onClick={onClose}>
      <div className="bsheet" role="dialog" aria-label={props.title} onClick={(e) => e.stopPropagation()}>
        <span className="grab" aria-hidden />
        <div className="bsheet-head">
          <h3>{props.title}</h3>
          <button type="button" className="x" onClick={onClose} aria-label={props.closeLabel}>
            <Icon name="close" size={16} />
          </button>
        </div>
        <div className="opts">
          {props.items.map((it) => (
            <button type="button" key={it.key} className="opt" onClick={it.onPick}>
              {it.cat ? <CatIcon name={it.cat} /> : <span className="cat-ic plain"><Icon name={it.icon ?? "tag"} size={20} /></span>}
              {it.label}
            </button>
          ))}
        </div>
        {props.note && (
          <p className="bsheet-note">
            {props.note}
            {props.noteAction && (
              <button type="button" className="btn ghost" onClick={props.noteAction.run}>{props.noteAction.label}</button>
            )}
          </p>
        )}
      </div>
    </div>
  );
}
