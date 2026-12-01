/** Line icons drawn for Vaelon (24 px grid, 1.7 px stroke, round caps). One component, no icon library. */
const PATHS: Record<string, string> = {
  voice: "M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2",
  calendar: "M7 3v3M17 3v3M4 8.5h16M5.5 5h13A1.5 1.5 0 0 1 20 6.5v12a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18.5v-12A1.5 1.5 0 0 1 5.5 5ZM8 12.5h2M14 12.5h2M8 16h2",
  money: "M4 7.5A2.5 2.5 0 0 1 6.5 5H18v3M4 7.5v10A2.5 2.5 0 0 0 6.5 20H20v-4M4 7.5A2.5 2.5 0 0 0 6.5 10H20v3M15.5 13h4.5v3h-4.5a1.5 1.5 0 0 1 0-3Z",
  chats: "M20 12.5a7.5 7.5 0 0 1-11.2 6.5L4 20l1-4.6A7.5 7.5 0 1 1 20 12.5ZM9 11h6M9 14h4",
  settings: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM19.4 13.5l1.6 1.2-2 3.5-1.9-.8a7 7 0 0 1-2.4 1.4L14.4 21h-4l-.3-2.2a7 7 0 0 1-2.4-1.4l-1.9.8-2-3.5 1.6-1.2a7 7 0 0 1 0-3L3.8 9.3l2-3.5 1.9.8a7 7 0 0 1 2.4-1.4L10.4 3h4l.3 2.2a7 7 0 0 1 2.4 1.4l1.9-.8 2 3.5-1.6 1.2a7 7 0 0 1 0 3Z",
  examples: "M12 3l1.8 4.2L18 9l-4.2 1.8L12 15l-1.8-4.2L6 9l4.2-1.8ZM18.5 14.5l.9 2.1 2.1.9-2.1.9-.9 2.1-.9-2.1-2.1-.9 2.1-.9ZM5.5 15l.7 1.5 1.5.7-1.5.7-.7 1.5-.7-1.5-1.5-.7 1.5-.7Z",
  help: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM9.5 9.3a2.6 2.6 0 0 1 5 1c0 1.7-2.5 2.3-2.5 3.7M12 17h.01",
  lock: "M7 11V8a5 5 0 0 1 10 0v3M6.5 11h11A1.5 1.5 0 0 1 19 12.5v6a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 18.5v-6A1.5 1.5 0 0 1 6.5 11Z",
  clip: "M20.5 11.5 12 20a5 5 0 0 1-7-7l8.5-8.5a3.5 3.5 0 0 1 5 5L10 18a2 2 0 0 1-3-3l8-8",
  mic: "M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3ZM18 11a6 6 0 0 1-12 0M12 17v4M8.5 21h7",
  send: "M12 19V5M5.5 11.5 12 5l6.5 6.5",
  speaker: "M4 9.5h3.5L12 5.5v13l-4.5-4H4ZM16 9a4 4 0 0 1 0 6M18.5 6.5a7.5 7.5 0 0 1 0 11",
  mute: "M4 9.5h3.5L12 5.5v13l-4.5-4H4ZM16.5 9.5l5 5M21.5 9.5l-5 5",
  wave: "M3 12h2l2-5 3 10 3-12 3 9 2-4h3",
  close: "M6 6l12 12M18 6 6 18",
  shield: "M12 3 5 6v5.5c0 4.3 2.9 8 7 9.5 4.1-1.5 7-5.2 7-9.5V6Z",
  book: "M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5ZM20 5.5A1.5 1.5 0 0 0 18.5 4H13v16h5.5a1.5 1.5 0 0 0 1.5-1.5ZM7 8h1.5M15.5 8H17",
  code: "M8.5 8 4 12l4.5 4M15.5 8 20 12l-4.5 4M13.5 5l-3 14",
  sun: "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 2.5V5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3 7 7M17 17l1.7 1.7M5.3 18.7 7 17M17 7l1.7-1.7",
  // sections and navigation
  home: "M4 10.5 12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1Z",
  out: "M7 17 17 7M9 7h8v8",
  in: "M17 7 7 17M15 17H7V9",
  chart: "M4 19.5h16M5.5 15.5l4-5 3.5 3 5.5-7",
  briefcase: "M4.5 8h15A1.5 1.5 0 0 1 21 9.5V18a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18V9.5A1.5 1.5 0 0 1 4.5 8ZM9 8V6a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 6v2M3 13h18",
  plus: "M12 5v14M5 12h14",
  back: "M15 18l-6-6 6-6",
  next: "M9 18l6-6-6-6",
  pin: "M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11ZM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  bell: "M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15ZM10 20.5a2 2 0 0 0 4 0",
  menu: "M4 7h16M4 12h16M4 17h10",
  grid: "M5 4h4a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM15 4h4a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1ZM5 14h4a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1ZM15 14h4a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1v-4a1 1 0 0 1 1-1Z",
  // categories (lib/categories.ts)
  doc: "M7 3h7l4 4v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1ZM14 3v4h4M9 12h6M9 16h6",
  receipt: "M6 3h12v18l-3-2-3 2-3-2-3 2ZM9 8h6M9 12h6M9 16h3",
  cart: "M3 4h2l2.4 11h10.2L20 8H6.3M10 19a1 1 0 1 1-2 0 1 1 0 0 1 2 0ZM18 19a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z",
  cup: "M5 8h12v5a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5ZM17 10h1.5a2.5 2.5 0 0 1 0 5H17M9 3v2M13 3v2",
  bus: "M6 4h12a1 1 0 0 1 1 1v12H5V5a1 1 0 0 1 1-1ZM5 11h14M8 17v2M16 17v2M8 14h.01M16 14h.01",
  car: "M5 16v-4.5L7 6.5h10l2 5V16M3.5 16h17v2.5h-17ZM5 11.5h14",
  bag: "M5 8h14l-1 12H6ZM9 8V6.5a3 3 0 0 1 6 0V8",
  heart: "M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10Z",
  film: "M4 5h16v14H4ZM8 5v14M16 5v14M4 9.5h4M4 14.5h4M16 9.5h4M16 14.5h4",
  gift: "M3.5 8h17v4.5h-17ZM5 12.5V20h14v-7.5M12 8v12M12 8S10.5 3.5 8 4.5 9 8 12 8ZM12 8s1.5-4.5 4-3.5S15 8 12 8Z",
  plane: "M2.5 12.5 21 4.5l-5.5 15-3.5-6.5ZM12 13 21 4.5",
  smile: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM8.5 14a4.5 4.5 0 0 0 7 0M9 9.5h.01M15 9.5h.01",
  paw: "M12 13c-2.5 0-5 2.6-5 5 0 1.4 1.3 2 2.5 2 1 0 1.6-.6 2.5-.6s1.5.6 2.5.6c1.2 0 2.5-.6 2.5-2 0-2.4-2.5-5-5-5ZM7.5 11a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0ZM19.5 11a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0ZM11 6.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0ZM16 6.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z",
  bolt: "M13 2.5 4.5 14H11l-1 7.5L18.5 10H12Z",
  drop: "M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11Z",
  flame: "M12 21a6 6 0 0 0 6-6c0-4-3-6-4-10-2 2-3 4-3 6-1-1-1.5-2-1.5-3C7 10 6 12.5 6 15a6 6 0 0 0 6 6Z",
  wifi: "M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.5 16a5 5 0 0 1 7 0M12 19.5h.01",
  bank: "M3 9.5 12 4l9 5.5M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3.5 20h17",
  box: "M3.5 7.5 12 3.5l8.5 4v9L12 20.5l-8.5-4ZM3.5 7.5 12 11.5l8.5-4M12 11.5v9",
  repeat: "M17 2.5l3 3-3 3M4 11.5v-2a4 4 0 0 1 4-4h12M7 21.5l-3-3 3-3M20 12.5v2a4 4 0 0 1-4 4H4",
  tag: "M3.5 12.5v-8h8l9 9-8 8ZM8 8.5h.01",
};

export default function Icon({ name, size = 18, className }: { name: string; size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" className={className} fill="none"
      stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d={PATHS[name] ?? ""} />
    </svg>
  );
}

/** The Vaelon mark: a V of five dots that grow toward the point - the swarm, gathered. */
export function Mark({ size = 28 }: { size?: number }) {
  const dots: [number, number, number][] = [[5, 6, 1.6], [8, 11, 1.9], [12, 18.5, 2.6], [16, 11, 1.9], [19, 6, 1.6]];
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true">
      <defs>
        <linearGradient id="vaelon-mark" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffb064" />
          <stop offset="1" stopColor="#ff5a1c" />
        </linearGradient>
      </defs>
      {dots.map(([x, y, r]) => <circle key={`${x}-${y}`} cx={x} cy={y} r={r} fill="url(#vaelon-mark)" />)}
    </svg>
  );
}
