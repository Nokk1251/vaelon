// One colour and one icon per money category, so a bill or an expense is recognised at a glance.
// The names are the core's categories (budget.EVERYDAY and bills.CATEGORIES); anything else gets a steady colour of its own.

const KNOWN: Record<string, [icon: string, colour: string]> = {
  groceries: ["cart", "#4ade80"],
  "eating out": ["cup", "#f472b6"],
  transport: ["bus", "#60a5fa"],
  car: ["car", "#38bdf8"],
  shopping: ["bag", "#e879f9"],
  health: ["heart", "#fb7185"],
  entertainment: ["film", "#c084fc"],
  education: ["book", "#818cf8"],
  gifts: ["gift", "#f87171"],
  travel: ["plane", "#22d3ee"],
  home: ["home", "#a3e635"],
  kids: ["smile", "#fbbf24"],
  pets: ["paw", "#d6a36a"],
  "personal care": ["examples", "#f9a8d4"],
  electricity: ["bolt", "#f5b83d"],
  water: ["drop", "#4aa8ff"],
  heating: ["flame", "#fb923c"],
  "internet & phone": ["wifi", "#38bdf8"],
  rent: ["home", "#a78bfa"],
  insurance: ["shield", "#2dd4bf"],
  "taxes & fees": ["receipt", "#94a3b8"],
  subscriptions: ["repeat", "#c084fc"],
  loan: ["bank", "#a8a29e"],
  supplier: ["box", "#d6a36a"],
  // not categories of the core, but shown the same way
  income: ["in", "#4ade80"],
  invoice: ["doc", "#ff7a1f"],
  event: ["calendar", "#38bdf8"],
};
const SPARE = ["#4ade80", "#60a5fa", "#f472b6", "#f5b83d", "#a78bfa", "#2dd4bf", "#fb923c", "#38bdf8"];

/** The icon name (components/Icon) and the colour of a category. Unknown names get the tag icon and a colour that
 *  is always the same for the same name. */
export function category(name: string): { icon: string; colour: string } {
  const key = name.trim().toLowerCase();
  const hit = KNOWN[key];
  if (hit) return { icon: hit[0], colour: hit[1] };
  let h = 0;
  for (const ch of key) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return { icon: "tag", colour: SPARE[h % SPARE.length] };
}
