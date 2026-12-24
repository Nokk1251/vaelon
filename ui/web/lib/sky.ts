// Where everything stands in the Home look "Sky": the day is an arc from morning to midnight (dayLine in lib/day.ts),
// the next 30 days are a river under it. Pure rules, no drawing: the buttons (components/SkyHome.tsx) and the picture
// (lib/skyGl.ts) both take their places from here, so a star is always exactly where its button is. All lengths are CSS pixels.

export type Rect = { x: number; y: number; w: number; h: number };
/** What the window offers, beside the menu (`left`) and under the top bar (`top`), and the measured heights of the
 *  greeting (`say`) and of the message box (`ask`). */
export type Room = { left: number; top: number; width: number; height: number; say: number; ask: number };
/** One river. `dir` 1 flows to the right, -1 to the left; `x`: where "now" is; `len`: how far 30 days reach. */
export type River = { dir: 1 | -1; x: number; len: number };
export type Geo = {
  // the whole page, the parts under the menu and the top bar included; h may be more than the window: then it scrolls
  phone: boolean; w: number; h: number; left: number;
  cx: number; cy: number; rx: number; ry: number; // the arc
  flock: { x: number; y: number; s: number };
  sayTop: number; capY: number; riverY: number; amp: number; rivers: River[];
};

/** The places for a window of this size. `two`: money in and money out instead of one river. */
export function geometry(r: Room, two: boolean): Geo {
  const { left, width } = r, phone = width <= 620, mid = left + width / 2;
  const amp = phone ? 7 : 13, above = phone ? (two ? 98 : 76) : 84, below = phone ? 74 : 84;
  const arcTop = r.top + (phone ? 40 : 30), arcMin = phone ? 150 : 130;
  const h = Math.max(r.top + r.height, arcTop + arcMin + r.say + 10 + above + below + r.ask);
  const riverY = h - r.ask - below;
  const capY = riverY - above, sayTop = capY - r.say - 10;
  const cy = width < 860 ? sayTop - 14 : Math.min(capY - 40, sayTop + r.say * 0.55);
  const space = sayTop - arcTop;
  const edge = phone ? 28 : 74;
  const rivers: River[] = two
    ? [-1, 1].map((d) => ({ dir: d as 1 | -1, x: mid + d * (phone ? 24 : 58), len: width / 2 - (phone ? 24 : 58) - edge }))
    : [{ dir: 1, x: left + edge, len: width - edge * 2 }];
  return {
    phone, w: left + width, h, left, cx: mid, cy, rx: Math.min(width / 2 - (phone ? 26 : 60), 780), ry: cy - arcTop,
    flock: { x: mid, y: arcTop + space * 0.55, s: Math.min(width * (phone ? 0.13 : 0.098), space * 0.27) },
    sayTop, capY, riverY, amp, rivers,
  };
}

/** A point of the arc: `k` 0 = its start (left), 1 = midnight (right). `inner`: pixels towards the middle. */
export function arcPoint(g: Geo, k: number, inner = 0): [number, number] {
  const a = Math.PI * (1 - Math.min(1, Math.max(0, k)));
  return [g.cx + Math.cos(a) * (g.rx - inner), g.cy - Math.sin(a) * (g.ry - inner)];
}

/** A point of a river: `d` 0 = now, 1 = 30 days from now. The vertex shader of the river bends in the same way. */
export function riverPoint(g: Geo, r: River, d: number): [number, number] {
  return [r.x + r.dir * d * r.len, g.riverY + Math.sin(d * 5 + (r.dir > 0 ? 2.2 : 0.4)) * g.amp];
}

// ---------- stars ----------
/** Something real that gets a star. `at`: its place on the arc or the river, 0..1. `rank`: the smaller, the more
 *  important: it gets its place and its label first. `up`: beside the river rather than in it. */
export type Thing = { key: string; on: "arc" | 1 | -1; at: number; rank: number; up?: boolean; label: { head: string; name: string } };
export type Side = "top" | "bottom" | "left" | "right";
/** `side` null: no room for the label; it shows when the star is pointed at or focused, on the side `spare`. */
export type Placed<T extends Thing> = { thing: T; x: number; y: number; side: Side | null; spare: Side };

const LANE = 30; // how far apart stars of the same hour or day stand
const LOUD = 10; // things with a rank under this one always keep room for their label
const MOST = { arc: 22, river: 24, phoneArc: 11, phoneRiver: 9 }; // more stars than this are noise, not a sky
const meets = (a: Rect, b: Rect) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const around = (x: number, y: number, r: number): Rect => ({ x: x - r, y: y - r, w: r * 2, h: r * 2 });

/** Where a label of this size stands beside its star. */
export function labelRect(x: number, y: number, side: Side, w: number, h: number): Rect {
  const gap = 13;
  return side === "top" ? { x: x - w / 2, y: y - gap - h, w, h } : side === "bottom" ? { x: x - w / 2, y: y + gap, w, h }
    : side === "left" ? { x: x - gap - w, y: y - h / 2, w, h } : { x: x + gap, y: y - h / 2, w, h };
}

/** Give every thing a place. Its hour or day is never moved: stars that would cover each other step aside, towards the
 *  middle of the arc or to the banks of the river. What finds no place is counted in `hidden`, never dropped silently.
 *  `measure`: the size of a label; `busy`: places that already hold text; `sun`: the star of "now". */
export function place<T extends Thing>(things: T[], g: Geo, sun: [number, number], busy: Rect[], measure: (t: T) => { w: number; h: number }): { stars: Placed<T>[]; hidden: T[] } {
  const gap = g.phone ? 32 : 28;
  const stars: Placed<T>[] = [], hidden: T[] = [];
  const taken: Rect[] = [...busy, around(sun[0], sun[1], 14)];
  const count = new Map<Thing["on"], number>();
  const inside = (r: Rect) => r.x >= g.left + 6 && r.x + r.w <= g.w - 6 && r.y >= 2;
  /** Give the star a label where it covers no other label, star or text. */
  const name = (s: Placed<T>) => {
    const { w, h } = measure(s.thing), k = s.thing.at;
    const order: Side[] = s.thing.on !== "arc" ? (s.y < g.riverY - LANE / 2 ? ["top", "right", "left", "bottom"] : ["bottom", "top", "right", "left"])
      : k < 0.3 ? ["right", "top", "bottom", "left"] : k > 0.7 ? ["left", "top", "bottom", "right"] : ["top", "bottom", "right", "left"];
    const at = (o: Side) => labelRect(s.x, s.y, o, w, h);
    s.spare = order.find((o) => inside(at(o))) ?? order[0];
    s.side = order.find((o) => inside(at(o)) && !taken.some((r) => meets(r, at(o))) && !stars.some((l) => l !== s && meets(around(l.x, l.y, 9), at(o)))) ?? null;
    if (s.side) taken.push(at(s.side));
  };
  const free = (x: number, y: number) => stars.every((s) => Math.hypot(s.x - x, s.y - y) >= gap) && Math.hypot(sun[0] - x, sun[1] - y) >= 20
    && !taken.some((r, i) => i !== busy.length && meets(r, around(x, y, 8))); // the sun itself is the line above
  for (const thing of [...things].sort((a, b) => a.rank - b.rank)) {
    const river = thing.on === "arc" ? null : g.rivers.find((r) => r.dir === thing.on);
    const most = g.phone ? (river ? MOST.phoneRiver : MOST.phoneArc) : river ? MOST.river : MOST.arc, so = count.get(thing.on) ?? 0;
    if ((thing.on !== "arc" && !river) || so >= most) {
      hidden.push(thing);
      continue;
    }
    const spots: [number, number][] = river
      ? (thing.up ? [-1, 1, 0] : [0, -1, 1]).map((lane) => {
        const [x, y] = riverPoint(g, river, thing.at);
        return [x, y + lane * LANE];
      })
      : [0, 1, 2].map((lane) => arcPoint(g, thing.at, lane * LANE));
    const spot = spots.find(([x, y]) => free(x, y));
    if (!spot) {
      hidden.push(thing);
      continue;
    }
    count.set(thing.on, so + 1);
    stars.push({ thing, x: spot[0], y: spot[1], side: null, spare: "top" });
    if (thing.rank < LOUD) name(stars[stars.length - 1]);
  }
  for (const s of stars) if (s.thing.rank >= LOUD) name(s); // the other labels, still the most important first
  return { stars, hidden };
}

// ---------- the width of a river ----------
export type Flow = { at: number; amount: number; currency: string };
/** Where a river is wider and by how much (0..1): the bigger the sum, the wider. Sums in different currencies are not
 *  compared: each is measured against the biggest one of its own currency. At most `KNOTS` places, the biggest. */
export const KNOTS = 10;
export function widths(flows: Flow[]): [number, number][] {
  const biggest: Record<string, number> = {};
  for (const f of flows) biggest[f.currency] = Math.max(biggest[f.currency] ?? 0, f.amount);
  return flows
    .filter((f) => f.amount > 0)
    .map((f): [number, number] => [f.at, Math.sqrt(f.amount / biggest[f.currency])])
    .sort((a, b) => b[1] - a[1])
    .slice(0, KNOTS);
}

// ---------- the colour of the sky ----------
export type Rgb = [number, number, number];
const hex = (s: string) => [1, 3, 5].map((i) => (parseInt(s.slice(i, i + 2), 16) / 255) ** 1.6) as Rgb;
const SKY: [number, Rgb, Rgb][] = ([
  [0, "#090a16", "#1d1418"], [4.5, "#0b0d1c", "#241a20"], [6, "#1c2346", "#c0684a"], [8.5, "#1f3355", "#8d7f7c"],
  [12.5, "#235383", "#6fa6bd"], [15, "#283f7c", "#b98596"], [17, "#2a2f66", "#d07c4c"], [19, "#171a38", "#a8452a"],
  [21, "#0e1024", "#45201c"], [24, "#090a16", "#1d1418"],
] as [number, string, string][]).map(([h, a, b]) => [h, hex(a), hex(b)]);

/** The colours of the sky at this hour (0..24): high up and at the horizon; `night` 0 = day, 1 = night. */
export function skyAt(hour: number): { top: Rgb; low: Rgb; night: number } {
  let i = 0;
  while (i < SKY.length - 2 && hour > SKY[i + 1][0]) i++;
  const [h0, a0, b0] = SKY[i], [h1, a1, b1] = SKY[i + 1], k = Math.min(1, Math.max(0, (hour - h0) / (h1 - h0)));
  const mix = (a: Rgb, b: Rgb) => a.map((v, j) => v + (b[j] - v) * k) as Rgb;
  const clamp = (v: number) => Math.min(1, Math.max(0, v));
  return { top: mix(a0, a1), low: mix(b0, b1), night: Math.max(clamp((hour - 17) / 4), clamp((7.5 - hour) / 3)) };
}
