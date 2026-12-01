// The locale of dates and numbers for the language shown (#69). The shell sets it whenever the language changes, before
// its children draw, so helpers without access to the strings (money(), date formatters) follow the chosen language.
let current = "en-GB";

export function setLocale(locale: string): void {
  current = locale;
}

export function locale(): string {
  return current;
}

/** "YYYY-MM" as a month and year in the chosen language. */
export function monthName(ym: string): string {
  return new Date(`${ym}-01T12:00`).toLocaleDateString(current, { month: "long", year: "numeric" });
}
