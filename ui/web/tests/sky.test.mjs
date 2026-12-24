// The rules of the Home look "Sky" (lib/sky.ts): what stands where. Run with: npm test (Node 22.18 or newer reads the
// TypeScript file as it is).
import assert from "node:assert/strict";
import { test } from "node:test";
import { arcPoint, geometry, labelRect, place, riverPoint, skyAt, widths } from "../lib/sky.ts";

const ROOMS = [
  { left: 0, top: 64, width: 1440, height: 796, say: 120, ask: 150 },
  { left: 220, top: 64, width: 1060, height: 656, say: 150, ask: 150 },
  { left: 0, top: 64, width: 375, height: 678, say: 170, ask: 140 },
  { left: 0, top: 64, width: 320, height: 420, say: 260, ask: 140 }, // too small: the page scrolls
];
const measure = () => ({ w: 110, h: 34 });
const thing = (key, on, at, rank, more = {}) => ({ key, on, at, rank, label: { head: "", name: "" }, ...more });
const busyOf = (g, r) => [{ x: g.cx - 150, y: g.sayTop, w: 300, h: r.say }, { x: g.left, y: g.h - r.ask, w: r.width, h: r.ask }];
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

test("the parts of the page never lie on each other", () => {
  for (const r of ROOMS) for (const two of [false, true]) {
    const g = geometry(r, two);
    assert.ok(g.h >= r.top + r.height);
    assert.ok(g.cy - g.ry >= r.top, "the arc stays under the top bar");
    assert.ok(g.flock.y + g.flock.s <= g.sayTop, "the flock stays above the greeting");
    assert.ok(g.sayTop + r.say <= g.capY && g.capY < g.riverY && g.riverY + g.amp < g.h - r.ask);
    assert.equal(g.rivers.length, two ? 2 : 1);
    for (const river of g.rivers) for (const d of [0, 1]) {
      const [x] = riverPoint(g, river, d);
      assert.ok(x >= g.left && x <= g.w);
    }
  }
});

test("the arc begins on the left and ends on the right", () => {
  const g = geometry(ROOMS[0], false);
  assert.ok(Math.abs(arcPoint(g, 0)[0] - (g.cx - g.rx)) < 0.01);
  assert.ok(Math.abs(arcPoint(g, 1)[0] - (g.cx + g.rx)) < 0.01);
  assert.ok(Math.abs(arcPoint(g, 0.5)[1] - (g.cy - g.ry)) < 0.01);
});

test("a lot of things: nothing is lost, no star or label covers another", () => {
  for (const r of ROOMS) for (const two of [false, true]) {
    const g = geometry(r, two), busy = busyOf(g, r), sun = arcPoint(g, 0.3);
    const things = [
      ...Array.from({ length: 40 }, (_, i) => thing(`d${i}`, "arc", i / 40, 10 + i)),
      ...Array.from({ length: 60 }, (_, i) => thing(`r${i}`, 1, (i % 31) / 30, 20 + (i % 31), { up: i % 2 === 0 })),
      ...Array.from({ length: 20 }, (_, i) => thing(`l${i}`, -1, i / 20, 20 + i)),
    ];
    const { stars, hidden } = place(things, g, sun, busy, measure);
    assert.equal(stars.length + hidden.length, things.length);
    assert.equal(new Set([...stars.map((s) => s.thing.key), ...hidden.map((s) => s.key)]).size, things.length);
    if (!two) assert.ok(things.filter((t) => t.on === -1).every((t) => hidden.includes(t)), "no second river: counted as hidden");
    const labels = stars.filter((s) => s.side).map((s) => labelRect(s.x, s.y, s.side, 110, 34));
    stars.forEach((a, i) => stars.slice(i + 1).forEach((b) => assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= 28)));
    labels.forEach((a, i) => {
      assert.ok(a.x >= g.left && a.x + a.w <= g.w && a.y >= 0);
      labels.slice(i + 1).forEach((b) => assert.ok(!meets(a, b)));
      busy.forEach((b) => assert.ok(!meets(a, b)));
    });
  }
});

test("what is important gets its place and its label first", () => {
  const g = geometry(ROOMS[0], false);
  const crowd = Array.from({ length: 30 }, (_, i) => thing(`x${i}`, 1, 0.01 * (i % 5), 20 + i));
  const { stars } = place([...crowd, thing("late", 1, 0, 2)], g, arcPoint(g, 0.5), [], measure);
  const late = stars.find((s) => s.thing.key === "late");
  assert.ok(late?.side);
  assert.deepEqual([late.x, late.y], riverPoint(g, g.rivers[0], 0), "on its own day, in the river");
});

test("a river is wider where the sum is bigger, each currency by itself", () => {
  const w = new Map(widths([{ at: 0.1, amount: 10000, currency: "EUR" }, { at: 0.2, amount: 2500, currency: "EUR" },
    { at: 0.3, amount: 5, currency: "USD" }, { at: 0.4, amount: 0, currency: "EUR" }]));
  assert.equal(w.get(0.1), 1);
  assert.equal(w.get(0.2), 0.5);
  assert.equal(w.get(0.3), 1);
  assert.ok(!w.has(0.4));
  assert.equal(widths(Array.from({ length: 50 }, (_, i) => ({ at: i / 50, amount: i + 1, currency: "EUR" }))).length, 10);
});

test("the sky follows the hour without a jump, also over midnight", () => {
  assert.equal(skyAt(13).night, 0);
  assert.equal(skyAt(23).night, 1);
  assert.equal(skyAt(2).night, 1);
  for (let h = 0; h < 24; h += 0.05) {
    const a = skyAt(h), b = skyAt((h + 0.05) % 24);
    [...a.top, ...a.low, a.night].forEach((v, i) => assert.ok(Math.abs(v - [...b.top, ...b.low, b.night][i]) < 0.04, `at ${h}`));
  }
});
