// The Help page: everything explained in one place, so the screens themselves can stay short.
// Markdown, rendered by components/Rich (no raw HTML). Keep it true to what the code does - in every language:
// a change here belongs in help.bg.ts and help.de.ts too (TypeScript makes sure no section is missing).
import type { Lang } from "./i18n";
import { HELP_BG } from "./help.bg";
import { HELP_DE } from "./help.de";

/** The sections, in the order of the Help page's list. The ids are what "?" links and /help <id> open. */
export const HELP_IDS = ["start", "profiles", "voice", "models", "files", "money", "calendar", "company", "comms", "mcp",
  "safety", "memory", "folders", "updates", "trouble"] as const;
export type HelpId = (typeof HELP_IDS)[number];
/** One language's Help: every section, no more, no less. */
export type HelpBook = Record<HelpId, { title: string; body: string; home?: string }>;
// `home`: the title in personal use. In a body, a line that starts with [b] is shown only with the business part
// (Settings > You), one that starts with [p] only without it.
export type HelpSection = { id: HelpId; title: string; body: string };

const HELP_EN: HelpBook = {
  start: {
    title: "Getting started",
    body: `Vaelon is an assistant that runs on **your** computer. Type what you want in the command box, or talk to it.

- **Home**: Vaelon opens on Home: ask anything in its message box, see your day, what is coming in the next 30 days and, when it is turned on, money. Settings > Look and sound picks its look (*Assistant and today*, *Sky*, *Assistant first*, *Vaelon briefs you* or *Money overview*) and can hide the example questions. In *Sky* your day is an arc with the sun at this minute, the next 30 days are a river under it, and every star is something real: click it, or reach it with Tab and press Enter, to see what it is. A computer without WebGL shows *Assistant and today* instead.
[b]- **The menu** (Home, Chat, Paying, Getting paid, Planning, Calendar, Business...) slides out when the mouse reaches the left edge of the window, or with the menu button at the top left. Settings > Look and sound can keep it always visible. On a phone it is the bar at the bottom.
[p]- **The menu** (Home, Chat, Calendar, and Paying for household money...) slides out when the mouse reaches the left edge of the window, or with the menu button at the top left. Settings > Look and sound can keep it always visible. On a phone it is the bar at the bottom.
- **Personal or business**: Vaelon starts as a personal assistant. If you also write invoices or quotes, or follow deals, turn on **Settings > You > I also use Vaelon for a business**: the menu then shows those pages too, and company mode. The switch only shows and hides - nothing is deleted, and in the chat everything works either way.
- **Examples**: example requests you can click, every tool, skill and command.
- **Slash commands**: type \`/help\`, \`/new\`, \`/chats\`, \`/calendar\`, \`/budget\`, \`/settings\`... in the command box.
- **Several tasks at once**: send a new request while one is running. Up to four run at the same time. Click a task's label to see its steps or stop it.
- **Undo**: say *"undo"* to take back the last change Vaelon made (a file, a bill, a contact...).
- Vaelon answers in the language you write in. The interface itself can be English, Bulgarian or German: Settings > Look and sound > Interface language. Simple questions (time, weather, prices, *"what bills do I have"*) are answered at once, without the model.

**Starting Vaelon**: Windows - Start menu > Vaelon. Mac - Applications > Vaelon (or Spotlight). The first time on a Mac, macOS asks you to allow it: System Settings > Privacy & Security > **Open Anyway**.

**A model is needed** for conversations, files and research: install the free Ollama app (Settings has a **Get Ollama (free)** button), then pick a model there - the list says what each one is good for, how much memory it needs and whether it fits this computer - and press **Download the model**, or add a cloud key in Settings. See *Where the thinking happens*.

**Not a doctor, a lawyer or a financial adviser.** For health, legal and money questions Vaelon gives general information and says so; for decisions, ask a professional. In an emergency call 112 (EU) or 911 (USA and Canada).`,
  },
  profiles: {
    title: "Profiles (optional)",
    body: `A profile tells Vaelon what you mostly use it for. Pick none, one or several in **Settings → You → Profiles**, and change them whenever you like.

| Profile | Good for |
|---|---|
[b]| Business | bills, invoices, budget, deals, meetings |
| Learning | lessons, exam plans, explanations, practice tests |
| Coding | writing and checking code, project files |
| Creator | reports, slides, spreadsheets, podcasts, research |
| Everyday life | reminders, calendar, birthdays, household budget |

A profile only does three things:
1. a few of its tools are always ready, so they work even when you do not use the usual words;
2. Vaelon gets one short line about how you like to be helped;
3. its examples come first in the menu.

Nothing is switched off: every other tool still works. A profile never gives extra rights.`,
  },
  voice: {
    title: "Voice: talking to Vaelon",
    body: `- **Microphone button**: say one request.
- **Hands-free** (\`/talk\`): a conversation. Talk, listen, interrupt it by speaking. Say *"stop"* to end.
- **Companion**: the small round window that stays on top of other programs. It can listen, talk and, if you turn on the eye, look at your screen.
- **Live voice (the bolt ⚡ in the companion)**: real-time conversation through Google Gemini Live. It needs a Gemini key, and your voice goes to Google while it is on. With the eye on (screen sharing), what Live passes to Vaelon counts as outside text, because the cloud model wrote it after seeing your screen: changes (remember, a bill paid ...) then ask in the small window first.
- **Eye**: lets Vaelon look at your screen when a question is about it. It works only while it is switched on.
- **Voice designer** (Voice in the side menu, or \`/voice\`): pitch, speed and effects of Vaelon's voice. The local voices are free and private. ElevenLabs voices are cloud and have a monthly cap (Settings → Voice).

The installed app speaks with your computer's own voice. If a language has no voice, add one: Windows Settings > Time & language > Speech; Mac: System Settings > Accessibility > Spoken Content > System voice > Manage voices. (With a source install, \`vaelon voice-setup\` adds the private neural voices.) With the interface in German, German text is read by a local German voice when there is one: add a German voice in Windows, or run \`vaelon voice-setup --german\` (an optional download of about 60 MB; nothing is downloaded unless you run it). Without one, the English voice reads it as before.`,
  },
  models: {
    title: "Where the thinking happens: models and keys",
    body: `- **Local** (Ollama): everything stays on this PC. It is slower on a weak computer.
- **Cloud** (Groq, Gemini, OpenRouter, Mistral...): much faster. **Your text is sent to that company.** It needs your own API key; most have a free tier.

Keys are entered **only** in Settings (or with \`vaelon key set NAME\` in a terminal), never in the chat. A key goes straight into the encrypted vault on this computer. It is never shown again and is only ever sent to its own service. Rotate a key after 90 days (Settings marks old keys).`,
  },
  files: {
    title: "Files, documents and attachments",
    body: `- *"Write a report about ... and save it as PDF"*, *"Make an Excel table ..."*, *"Create a 6-slide presentation ..."*: Vaelon makes the file and shows a card with **Open** and **Show in folder**.
- Created files go to **Documents/Vaelon** (in company mode: *Documents/Vaelon/Companies/<company>*). Nothing is ever overwritten.
- **Paperclip**: attach a document or a picture. *"What is in this picture?"*, *"Summarise this PDF"*, *"Add this bill"*.
- Each attached file is kept as an ordinary copy in *Documents/Vaelon/Attachments*. **Settings → Memory and folders → Attached files** shows them and deletes them (one, all, or older than N days), or deletes them automatically after 7, 30, 90 or 365 days. Deleting a conversation offers to delete the files attached in it. A file a bill or an expense uses is kept.
- Vaelon asks before it deletes, moves or overwrites anything outside its own folder.
[b]- Documents, sheets, slides, audio and research reports that Vaelon makes are **marked as AI-made**, following article 50 of the EU AI Act: in the file's properties (machine-readable) and with one short visible line, *"Created with Vaelon, an AI assistant."* Not marked: invoices, quotes and exports (plain code builds them from your own records), files written with the file and code tools, the chat answers and messages sent in your name.
[p]- Documents, sheets, slides, audio and research reports that Vaelon makes are **marked as AI-made**, following article 50 of the EU AI Act: in the file's properties (machine-readable) and with one short visible line, *"Created with Vaelon, an AI assistant."* Not marked: exports (plain code builds them from your own records), files written with the file and code tools, the chat answers and messages sent in your name.`,
  },
  money: {
    title: "Money: Paying, Getting paid, Planning, Business",
    home: "Household money",
    body: `[b]The **Home** page shows what needs you today and how the month looks. The money lives in four sections: **Paying** (bills, receipts, budget), **Getting paid** (invoices, quotes, recurring, reminders), **Planning** (cash flow, deals) and **Business** (your details, company mode). The **+** button adds anything. Open them from the menu or with \`/budget\`, \`/cashflow\`, \`/bills\`, \`/deals\`, \`/quotes\`, \`/recurring\`, \`/overdue\`, \`/receipts\`. **Vaelon never pays anything and never connects to a bank.** "Paid" only marks a bill.
[p]Household money lives in **Paying**: bills, what you have paid, receipts and your budget. It appears in the menu once you have any of it, or when you turn on **Settings > You > Show household money**. The **+** button adds a bill, an expense or a receipt; \`/bills\`, \`/budget\` and \`/receipts\` open the pages. **Vaelon never pays anything and never connects to a bank.** "Paid" only marks a bill.

- **Bills**: *"Add a bill: electricity 45.20 EUR due 25.11"*, *"I paid the electricity bill"*, *"What bills do I have to pay?"*. Vaelon reminds you a few days before, on the day, and when a bill is late (08:00-22:00 only).
[b]- **Invoices**: fill in **My business** first (name, ID, VAT, bank). Invoices get an unbroken 10-digit number. To continue the numbering of the program you used before, set the next number before your first invoice: once an invoice is issued, the number can no longer jump ahead, so no gap is left. They are never deleted: *void* keeps the number.
- **Budget**: *"Spent 30 EUR on groceries"*, *"Set a budget of 400 EUR for groceries"*, *"How is my budget?"*. A warning comes at 80 % of a limit. Paid bills count by themselves.
[b]- **Cash flow**: the next 30, 60 or 90 days, week by week: unpaid invoices and bills, the next bills of repeating ones, and your usual income and spending (estimates). Type the money you have now to see each week's balance and a warning when it may run short. *"How does my cash flow look?"*, *"Can I afford 2000 EUR next month?"*. Open deals are shown apart and never counted.
- **Bank statement**: download the CSV from your online banking and use **Import bank CSV** (you see a preview first). Lines already imported are skipped, and payments that match a bill mark it paid.
[b]- **Quotes**: *"Make a quote for Acme: 10 hours of design at 60 EUR"*, *"What quotes do I have?"*. Quotes have their own numbers (Q-000001) and never use an invoice number. Mark a quote sent; Vaelon reminds you before it expires. When the client says yes, **Accepted** makes the invoice with the same lines and moves a linked deal to won.
[b]- **Recurring invoices**: a retainer or rent - client, lines, every month / quarter / year, on a day. On that day Vaelon issues the invoice in your normal numbering, makes its PDF and tells you. **It never sends it.** If Vaelon was not running on the day, the invoice is made the next time it runs (dated that day, with the period printed on it). Pausing or deleting a plan never takes back an invoice it made.
[b]- **Payment reminders**: when an invoice is overdue (7 days by default, a firmer one at 21), Vaelon writes a polite reminder in **Getting paid > Reminders**, made only from your own data: the invoice number, date, amount, due date and the payment details of **My business**. **It is never sent by itself**: change it if you like, then **Send** (you are asked every time; email must be set up in Settings > Phone and email) or **Copy text**. A reminder is never sent twice. If one under **Sent** says **not confirmed**, Vaelon could not confirm that it went out, so it may have; only if you are sure it did not, press **Not in Sent - back to drafts** (some mail services do not keep mail sent by apps in the Sent folder). An invoice marked paid, also by a bank CSV import, closes its reminder. In company mode the owner and the accountant may send them; they go out from the email account set up in Settings > Phone and email.
- **Receipts**: Paying > Receipts > **Add receipts…** (photos or PDFs, several at once), or attach one and say *"add this receipt"*. Vaelon reads the shop, amount, date and VAT and **shows them first**; you correct what is wrong and press **Save expense** - the file is kept with it in *Documents/Vaelon/Receipts*. A receipt already saved, or a payment a bank statement already brought in, is pointed out (the receipt can be kept with that payment instead of a second expense). A photo is read by your vision model: the local one, or your cloud model if you chose one.
[b]- **Pack for the accountant**: Paying > Receipts > **Make the pack** (or *"make the pack for my accountant for last month"*) puts one Excel - income, expenses with VAT, invoices, bills paid - and every invoice PDF, receipt and bill file of the month into one folder in *Documents/Vaelon/Accountant*, optionally as a .zip. Nothing is sent: you pass it on. Void invoices are listed but never counted. In your personal space only expenses with a receipt or a bill file go in, and no other income than paid invoices (untick to include everything).
[b]- After Vaelon has read a web page, a mail or a document, it asks before it changes any money data, and changing your bank details or the next invoice number always asks, showing the old and the new value.
[p]- After Vaelon has read a web page, a mail or a document, it asks before it changes any money data.
[b]- **Deals**: *"New deal with Acme: website 5000 EUR"*, *"Move Acme to proposal"*, *"We won the Acme deal"*, *"Make the invoice for the Acme deal"*.
[b]- **Excel**: *"Export my money to Excel"* gives one file with Bills, Invoices, Budget and Deals sheets.
- **Demo data**: *"Load demo data"* fills everything with made-up examples. *"Remove the demo data"* deletes only those.

Amounts are kept in euro by default; the budget can use another currency.`,
  },
  calendar: {
    title: "Calendar, reminders and life events",
    body: `- *"Add to my calendar: dentist on Friday at 10"*, *"What do I have tomorrow?"*, *"Remind me in 20 minutes to call mum"*, *"Every day at 08:00 give me a morning briefing"*.
- **Times and repeats:** *"tomorrow 3 pm"*, *"tonight at 8"*, *"in 3 days at 10"*. *"Remind me every day at 9 to take my pill"* repeats every day, week, month or year; ask to cancel it to stop all of them. A time that has passed is not saved, and money you spent is dated to the last such day, never to one to come.
- Vaelon thinks one step ahead:
  - *"I have a history exam in 4 days"* adds the exam and a reminder the day before;
  - *"Topics: WW1, WW2, the Cold War; 1 hour a day"* then spreads the topics over the days left, with a mock exam on the last day;
  - *"Mum's birthday is on 12 March"* repeats every year, with a reminder the day before;
  - *"I forgot Peter's birthday"* sets next year's reminder and offers to write an apology.
- **The Calendar page** (menu > Calendar, or + > Event): a month, a week with the hours, or a list of the next two weeks. Click a day to see it on the side, double-click a day or click an empty hour to add an event there, the arrow keys move between days. Cancel one date of a repeating event or all of them; export to .ics (Google / Outlook can import it).
- Reminders arrive as system notifications (Windows or Mac) while Vaelon is running (the companion counts too).`,
  },
  company: {
    title: "Company mode: people, roles, journal",
    body: `Off by default. It is for working with colleagues on this computer, or for keeping the books of more than one company.

**Step by step** (Business > Company shows the same steps and ticks them off):
1. **Turn it on**: your name and a 4-8 digit PIN. You become the owner.
2. **Add a company**: each one gets its own bills, invoices, budget, deals, journal and folder.
3. **Add people**: a name, a role, their own PIN, and the companies they work in.
4. **A colleague signs in**: press **Lock** at the top right, next to the company name; Vaelon asks who is there; they pick their name and type their PIN. Lock again when they are done.


- **Companies**: each one has its own bills, invoices, budget, deals, journal and file folder. Your personal space stays yours.
- **People and roles**:

| Role | May |
|---|---|
| Owner | everything |
| Accountant | bills, invoices, quotes, recurring invoices, payment reminders (and sending them), budget, bank import, Excel, journal; sees deals |
| Sales | deals and quotes; sees invoices (accepting a quote, which makes the invoice, is for the owner or accountant) |
| Member | records, changes and deletes expenses and income, adds receipts, sets the cash-flow balance; sees bills |
| Viewer | only looks (bills, invoices, quotes, budget, deals) |

- **Lock**: the button next to the company name. A locked Vaelon answers nothing until someone signs in with their PIN. Five wrong PINs lock sign-in for 1 minute, then 2, 4, 8... up to an hour.
- People who are not the owner never reach your memory, chats, calendar, files, mail, settings or keys. Their requests run in a work mode with only the money and lookup tools.
- **Journal**: who changed what and when. It is encrypted and chained, so a changed, deleted or older copy of it is detected.

Honest limit: on **one computer account** (Windows or Mac) this protects against mistakes and curious colleagues, not against someone who can use that account directly. For real separation give everyone their own account.`,
  },
  comms: {
    title: "Email and phone",
    body: `Set them up in **Settings → Phone and email**. Vaelon **asks you before every email, SMS or call**.

- **Email**: choose your provider and enter your address and an **app password**. Gmail and Outlook need 2-step verification. Then create an app password in your account's security settings. Never use your normal password.
- **Phone / SMS** go through Twilio, which gives you the number Vaelon calls from. It is paid per message or minute. A trial account reaches only numbers you verified there.
- **Contacts**: *"Save Mum's number +1 555 0100"*. They are kept encrypted. Then *"Call Mum"* or *"Email Mum that I'll be late"*.`,
  },
  mcp: {
    title: "Connected tools (MCP) and accounting programs",
    body: `MCP servers are outside programs that give Vaelon new tools, for example a filesystem, GitHub, or accounting. They run with your user rights, so they are added **only in a terminal**, where you see exactly what will run:

\`vaelon mcp add NAME -- command ...\` (also \`vaelon mcp list | allow | refresh | remove\`)

Every tool of a server is fingerprinted. If the server later changes a tool, Vaelon blocks it. Results from MCP tools are treated as outside content.

**Accounting**: Xero and QuickBooks Online have official MCP servers (see *docs/ACCOUNTING.md*). For other programs, use the Excel export.`,
  },
  safety: {
    title: "Safety and privacy",
    body: `- **Approval cards**: anything that changes or sends something (deleting files, running commands, mail, calls) waits for your **Allow**. The model cannot approve for you.
- **Outside content**: after Vaelon reads a web page, an email or a file from elsewhere, the task is marked and every action needs your approval, even ones you normally allow.
- **Encrypted on this PC**: keys, memory, chats, contacts, calendar, money, company data (AES-256; the master key is sealed by Windows DPAPI or the macOS Keychain).
- **What leaves the PC**: only what you chose. That is a cloud model, cloud voice, web searches, the update check if you turn it on, and mail or phone when you send. With the local model and local voice, nothing about you leaves the computer.
- Vaelon's own source files carry an integrity signature (the installers themselves are not code-signed). From a source install, \`vaelon doctor\` checks the setup and \`vaelon integrity verify\` checks the code.
- On a Mac, macOS may ask once after an update whether Vaelon may use its Keychain item: choose **Always Allow**. If you deny it, nothing is lost - Vaelon just cannot open its vault until you allow it.`,
  },
  memory: {
    title: "Memory and learning",
    body: `- *"Remember that my birthday is on 13 July"*, *"What do you know about me?"*, *"Forget ..."*.
- Vaelon notices your name, city, work and likes when you mention them (Menu → Memory shows it).
- **Self-learning** (Settings → Memory and folders): after longer tasks Vaelon saves reusable skills and lessons. It never does this from tasks that read outside content.
- *"Learn about electric cars"*: Vaelon researches a topic and keeps the facts (marked unverified).
- \`vaelon memory wipe\` erases memory and all chats, names the attached files and asks whether to delete them too.`,
  },
  folders: {
    title: "Ask your folder",
    body: `- Settings → **Memory and folders** → Your folders → add a folder (it must be inside the folders Vaelon may use). Vaelon reads the PDF, Word, Excel, PowerPoint, text and Markdown files in it.
- Then just ask: *"When does my lease end?"*, *"What do my course notes say about photosynthesis?"*, *"Which contract mentions a notice period?"*. The answer names the file it came from - and says so when the documents do not contain it.
- **Private:** the index is kept on this computer, encrypted. With the local model nothing leaves the computer. With a cloud model, the few passages that answer a question are sent to it together with the question.
- **Safe:** text inside a document is treated like a web page - it can inform an answer but never give Vaelon orders. Hidden files, links pointing elsewhere, files that are only in the cloud (OneDrive) and sensitive files (keys, passwords, recovery codes, wallets) are skipped; keys, card numbers and labelled values ("password: ...", "PIN = ...", "login: ...") inside a document are blanked, so Ask your folder does not tell passwords or PINs from your notes.
- **Your own links:** a link that appears only in your files or mail is opened only after you say yes - a planted document could use links to carry your data out.
- Changed files are read again in the background (at most every few minutes; the question being asked uses what was read before), or at once with **Read changes now**. **Remove** deletes the folder's index (not your files).
- Search is by words for now, so use words that appear in the documents.
- A very long file is read only in part: the answer says so, and **Why were some files skipped or read only in part?** names it.
- From a source install: \`vaelon library add <folder>\`, \`vaelon library ask "question"\`.`,
  },
  updates: {
    title: "Updates",
    body: `- **Off until you turn it on.** Settings → Updates → *Check once a day* (also across restarts). Or press **Check now** (at most once a minute).
- The check asks GitHub, where Vaelon is published, for the newest version number. Nothing about you is sent. GitHub sees your IP address, as any website does.
- Vaelon never downloads, installs or runs an update by itself. It shows the version and a link to the official download page.
- To update: download the installer there and run it over your version. Your data, keys, chats and settings stay. Compare the file's SHA-256 with the one listed on that page.
- From a source install: \`vaelon update\` checks once.`,
  },
  trouble: {
    title: "When something does not work",
    body: `- **Slow answers** with the local model: that is the computer's speed (the model runs on the CPU). A cloud model in Settings is much faster.
- **"Core offline"**: close Vaelon and start it again (from a source install: \`vaelon app\`).
- **Ollama is not answering**: install it with **Get Ollama (free)** in Settings and start it (on a Mac it shows a llama in the menu bar).
- **"I have not done this"**: the model said it did something, but no action was run, so nothing was saved or sent. Ask again with the exact name, date or address.
- **The local model is missing**: press **Download the model** in Settings (or run \`ollama pull <model>\` in a terminal).
- **The moving swarm is missing** (a still glow instead): the graphics could not be used just then - often very
  little free memory or a graphics driver reset. Vaelon tries again every few seconds by itself; closing other programs
  or restarting Vaelon helps, and updating the graphics driver if it keeps happening. Everything else works without it.
- **No voice**: add a system voice for that language (see *Voice*).
- **The microphone does not hear you**: Windows - Settings > Privacy & security > Microphone, allow desktop apps. Mac - System Settings > Privacy & Security > Microphone, switch Vaelon on. In the companion, click once to allow audio.
- **Web search finds nothing**: the free search engines limit how often they answer. Wait a minute, or add a Tavily or Brave key in Settings.
- From a source install, \`vaelon doctor\` checks everything and tells you what to fix.`,
  },
};

const BOOKS: Record<Lang, HelpBook> = { en: HELP_EN, bg: HELP_BG, de: HELP_DE };

/** The Help page in a language, in the usual order; without the business part its sections and lines are left out. */
export function helpFor(lang: Lang, business: boolean): HelpSection[] {
  const book = BOOKS[lang];
  const [keep, drop] = business ? ["[b]", "[p]"] : ["[p]", "[b]"];
  const text = (body: string) => body.split("\n").filter((l) => !l.startsWith(drop))
    .map((l) => (l.startsWith(keep) ? l.slice(3) : l)).join("\n");
  return HELP_IDS.filter((id) => business || id !== "company").map((id) => ({
    id, title: (!business && book[id].home) || book[id].title, body: text(book[id].body) }));
}
