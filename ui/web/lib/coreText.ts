// Texts the core sends in English (category names, model and key notes, profiles, sources) shown in the interface
// language (#69 phase 3). The core keeps its own names - they are also what it stores and understands - and the
// interface only looks them up; anything without a translation is shown as the core sent it.
import type { Strings } from "./i18n";
import type { Shown } from "./vaelonApi";

// own keys only: "constructor" or "toString" must never come back from a table as a function
const look = (table: object, key: string): string | undefined => {
  const v = Object.hasOwn(table, key) ? (table as Record<string, unknown>)[key] : undefined;
  return typeof v === "string" ? v : undefined;
};

/** A money category ("eating out", "rent" ...). */
export const catName = (t: Strings, name: string) => look(t.cats, name) ?? name;
/** The note under a model preset. */
export const presetNote = (t: Strings, name: string, core: string) => look(t.core.presets, name) ?? core;
/** What a key is for. */
export const keyNote = (t: Strings, name: string, core: string) => look(t.core.keys, name) ?? core;
/** What a key row is for: a model provider's key reads "<provider> - <its note>", as the core writes it. */
export function keyRowNote(t: Strings, row: { name: string; what: string; provider?: string | null }): string {
  const note = row.provider ? look(t.core.presets, row.provider) : undefined;
  return note ? `${row.provider} - ${note}` : keyNote(t, row.name, row.what);
}
/** A source of web search or prices ("public engines (no key)"); names of services stay as they are. */
export const sourceName = (t: Strings, name: string) => look(t.core.sources, name) ?? name;
/** A profile's title and line. */
export function profileText(t: Strings, name: string, title: string, blurb: string): [string, string] {
  const p = Object.hasOwn(t.core.profiles, name) ? (t.core.profiles as Record<string, string[] | undefined>)[name] : undefined;
  return p && p.length === 2 ? [p[0], p[1]] : [title, blurb];
}

/** The example questions under the message box; the one about the budget only when household money is shown. */
export function suggestionsFor(t: Strings, show: Shown): readonly string[] {
  return t.suggestions.filter((_, i) => i !== t.suggestionMoney || show.household);
}
