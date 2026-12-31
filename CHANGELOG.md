# Changelog

## Unreleased
### Added
- **Reminders can repeat** (#170): every day, week, month or year ("remind me every day at 9 to take my pill").
  A computer that was off gets one notice, not one per missed day; cancelling it stops the whole series.
- **A new Home look: Sky** (#135), in Settings > Look and sound. The day is an arc: every appointment is a star at its
  hour, the sun stands at this minute, and the sky takes the colour of the hour. Under it a river carries the next 30
  days: birthdays, trips, deadlines and, when money is shown, household bills. With the business part on there are two
  rivers, money coming in and money going out, wider where the sums are bigger. Every star is a real button with a name,
  for the mouse, the keyboard and a screen reader, and opens a small card. It uses only what Home already reads; nothing
  new leaves the computer. "Reduce motion" gives a still picture, nothing is drawn while the window is hidden, a slow
  computer draws a softer picture, and without WebGL the look "Assistant and today" is shown. The default look and the
  look you chose do not change.
- **Personal by default, business when you want it** (#134): a new installation shows Home, Chat and Calendar. Household
  money (bills, paid, receipts, budget) appears once there is any, or with a switch. **Settings > You > I also use Vaelon
  for a business** brings back invoices, quotes, recurring invoices, payment reminders, cash flow, deals and company
  mode - in the menu, the phone bar, the + sheet, Home, the examples, the lists of tools and commands and Help. The
  switch only shows and hides: nothing is deleted, the chat does everything either way, and it is not a security control.
  An installation that already has invoices, quotes, deals, business details or company mode starts with it on after the
  update. While company mode is on, the business part is always shown.
### Changed
- **The Home look "Assistant and today" is refreshed** (#140): the same layout with a livelier flock, and one sentence
  under the greeting that says what is left today and what is next. The Today card has a thin line of the day with your
  appointments on it; what is over is dimmed, what is going on or next stands out. A new "Coming up" card shows the next
  30 days, apart from money. A late bill says "late" in words. A first day shows no empty boxes, only how to start. The
  flock is drawn without WebGL, rests while it is off the screen and stands still with "reduce motion". The look you
  chose in Settings > Look and sound stays as it is, and the other three looks did not change.
- **A new website** (#146): the same look, now alive. Glowing embers form the VAELON wordmark, move aside for the
  mouse, and travel down the page to form a letter, a house, a laptop, a shield and the dotted V. The page is less than
  half as long to read, shows two large real screens with made-up demo data, and keeps the requirements, the
  first-launch note and the honest security wording. The embers can be paused, stand still when the system asks for
  reduced motion, and become plain pictures without WebGL or scripts, or on a computer that is too slow. No cookies, tracking, libraries or outside requests.
- **Local model: a shorter prompt** (#133): the special tools a request needs (money, files, documents ...) now come
  as a short list after the everyday ones, and only the few that match the request are described in full. Every tool
  stays reachable, and a call with wrong arguments is answered with the right ones. The start of the prompt is the same
  for every request, so Ollama can reuse more of its cache.
- **CI now builds the web interface** (#96): the `web` job ran only `tsc --noEmit`, so an error that shows up only in
  the static export (`npm run build`, the files the app serves) was found first by the release workflow. The job now
  runs the build after the type check, so a pull request that breaks the export fails its checks.
- The download buttons on the website and in the README point at Vaelon 0.20.0.
- **The website shows the app as it is now** (#73): the picture at the top is the real Home screen, a new "The app"
  section shows Paying, Getting paid, the calendar, the sliding menu and a narrow-window view (all from a throw-away
  core with made-up demo data), and the feature texts name the four money pages and the calendar views.
- **Honest security wording on the website** (#60): it now says the code reviews and attack rounds were done by AI
  agents, that most of what they found was fixed and is kept closed by automated tests, and that this is not an independent audit.
### Fixed
- **Dates, times and repeats are saved as they were said** (#170). "Tomorrow 3 pm" or "15:00" without "at" is no
  longer 09:00; "3 in the afternoon" is 15:00 and "tonight at 8" is 20:00; "in 3 days at 10" keeps the hour; a time that
  has already passed is not saved as a reminder. "Every Monday" makes a weekly event instead of one. A repeat Vaelon
  does not have ("every other day") is no longer saved as once. Money spent, received or paid on a day without a year
  is dated to the last such day - before, "28.12" said in January was written a year ahead - "on Friday" is that day,
  and for "last week" Vaelon asks. A date to come is refused, and confirmations show the date when it is not today.
  "In 3 days" with no hour is now 9:00 (an appointment: the whole day), not the minute it was said.
  When it is not clear - a number that may be part of the task ("read John 3:16"), "next week at 9", a repeat with an
  end ("every day until 15 January") - nothing is saved by guess and the model takes over or asks.
  Records saved before are not changed.
- **Tables in Word and PowerPoint files are read** (#153): they were skipped without a word, so an answer about a price
  or a sum in such a file could be wrong. Now every table stands in its place, one line per row; a merged cell is
  written once and the columns stay aligned, and a table inside a cell is read too. Text in grouped shapes on a slide is
  also read. Word and PowerPoint files in your folders are read once more at the next update. When a document is longer
  than the 12,000 characters the model gets, Vaelon now tells it so.
- **German interface: German answers are read by a German voice** (#98). The voice used to be chosen by the letters
  only (Cyrillic -> Bulgarian, everything else -> English), so a German answer was read with an English accent. Now,
  when the interface is German, text that is not clearly English is read by a local German voice: a German Windows
  voice, or the new optional Piper voice (Thorsten, about 60 MB, CC0) that `vaelon voice-setup --german` downloads -
  nothing is downloaded by itself. English and Bulgarian answers keep their own voices, short or unclear text follows
  the interface, and without a German voice the English voice reads as before. Browser voices still have to be local;
  no text is sent anywhere.
- **The next sentence is no longer silent after you talk over the voice** (#132): when a streamed sentence had
  finished, you started talking and the next sentence arrived as a whole clip while you were still talking, Vaelon
  stopped the shared audio engine and never started it again, so that sentence stayed silent after you stopped. The
  engine is now woken when you stop talking and whenever a clip starts to play, with either kind of voice. It is still
  not started while you are talking, and a clip that already ended is still not replayed.
- **Saved chats keep the whole message** (#157): every message was cut at 4,000 characters when it was saved, so a long
  answer or pasted text had lost its end when the chat was opened again, and nothing said so. Messages are now saved
  whole, up to 100,000 characters; a longer one keeps its beginning and ends with a line that says so. The lines that
  name attached files are kept too, so deleting a conversation finds its files and leaves the ones another
  conversation uses. The model gets no more of the old conversation than before. Text that was already cut cannot be
  brought back.
- **A model that gets stuck repeating itself is stopped** (#142): the default local model can write the same words or
  the same list item until its limit, and since #133 such an answer was even carried on. Vaelon now notices it while the
  text is being written, stops the model at once and never carries that answer on. The repeated part does not reach the
  screen, the voice or the saved conversation; the good beginning stays, with one line that says why it ends there. The
  same goes for deep research reports and translations. Code, tables, rows of numbers, forms and a repetition, song or
  poem you asked for are not touched, and a tool call is never changed. Local models also get a light
  `repeat_penalty` (1.05), so that this happens less often.
- **"Done" means that it was done** (#149): the default local model often answered "I have created the file" without
  calling the tool. Three causes: Ollama writes the keys of the forced reply in alphabetical order, so the model had to
  write its answer before it could choose a tool; a hint after every request pushed it to answer; and for German requests
  the right tool was often not offered at all. Now the choice comes first, the hint says what to do with an order and
  with a question, and German words for files, bills, appointments and mail lead to the right tools. When an order still
  gets only a claim, the model is asked once more, for the tool call alone; approvals are the same, and a refusal stays
  a refusal. A check that does not depend on the model compares what an answer claims with the tools that really ran: a
  claim with nothing behind it is not shown or spoken, and Vaelon says that nothing was done. It works in English,
  Bulgarian and German, for local and cloud models, from word lists, so an unusual wording can still get past it.
  `scripts/measure_tool_calls.py` repeats the measurement; nothing is executed by it. A mail with a given address and
  text now goes straight to the approval card instead of a draft first.
- **A saved record holds what you said, not what the model made up** (#168): the default local model filled in details
  nobody gave: a date in 2023 for an expense without a date, a due date and a monthly repeat for a bill, even an amount.
  Before a money or calendar tool runs, Vaelon now compares its details with your request, the conversation, what it
  remembers and what it read for you. "Yesterday" or "in two weeks" is worked out by code. A due date, repeat, bill
  number, place or note that nothing in your words speaks for is left out, and an expense without a date is today's.
  Without an amount, or without a time for an appointment, nothing is saved and Vaelon asks. The approval card shows the
  final values. It works from word lists in English, Bulgarian and German, so an unusual wording can still get past it.
- **"2027-03-03 at 15:00" is 15:00** (#168): appointments and reminders with a date written like this and the time after
  it were saved for 09:00, with or without the model.
- **Smaller fixes around saved records** (#168): a bill added "with due date 2027-02-22" (and the same in Bulgarian) no
  longer keeps those words in its name, and lists show the year when it is not this one. A long answer that opens with
  "Added ..." although nothing was saved now gets the second try too, and the false text does not stay. "A reminder will
  be sent" after a saved bill is no longer treated as a false claim.
- **A scheduled task is no longer lost while another one runs** (#139): a task added in the meantime disappeared and a
  removed one came back, because the list from before the run was saved again. Every change now reads, changes and saves
  the list under one lock, which also covers `vaelon schedule add` while the app is open. Two schedulers never run the
  same task twice.
- **A new daily task waits for its hour** (#139): added at 10:00 for 08:00 it ran at once; now it starts tomorrow. A run
  missed because the computer was off still happens when Vaelon is back that day. The answer after adding a task says when it
  runs first ("every N minutes" tasks still start right away).
- **Settings and long chats survive a stop in the middle of saving** (#165): `config.json` was emptied before it was
  written, and a chat over 300 messages was shortened in place, so a power cut at that moment could lose the settings or
  the chat. Both are now written to a second file that takes the place of the old one in one step; when that fails, the
  old file stays. The app and `vaelon config` no longer undo each other's changes: a save writes only what was changed
  in that part of Vaelon, and at the first start after an update an older copy no longer replaces newer settings. The
  warning about security settings changed outside Vaelon no longer appears because the settings were read in the middle
  of a save; the check itself is as strict as before.
- **Excel and PDF files are read past sheet 5, row 400 and page 60** (#162): the rest was left out without a word, so a
  sum or a "not in there" could be wrong, and a bill could be saved with an amount from another line. Reading now stops
  only at the character limit of each reader or after 20 seconds for one file, and Vaelon says what is missing and where
  it stopped: in the chat, in "Ask your folder" and its list in Settings, on a bill read from a file and on the card of a
  receipt. Formulas without a saved result and scanned pages without text are said too. An Excel file made to fill the
  memory is refused. Excel and PDF files in your folders are read once more at the next update.
- **Long answers of the local model no longer arrive as raw JSON** (#133). Vaelon now reads why the model stopped
  (Ollama, OpenAI-compatible servers, Anthropic). An answer that reached the length limit is carried on up to two times
  and, if it is still not finished, ends with a line that says it was cut. The same goes for deep research reports.
- **A tool call that was cut off never runs** (#133): the model gets one more try with more room; after that Vaelon says
  that the step was not run. Before, a cloud call with broken arguments ran with empty ones. `code_task` no longer
  saves half a file.
- **Money and document requests work with the local model again** (#133): "add a bill of 50 EUR" made a prompt of 4634
  tokens for a window of 4096; Ollama refused it and Vaelon answered "I could not reach any language model". Now every
  prompt fits (2443 tokens for the same request): the old conversation goes first, then the middle of long tool results.
  The system prompt with the safety rules stays whole, and outside content stays inside its data fence when shortened.
- **Talking over the voice no longer replays an old sentence** (#126): when you started and stopped talking (or the
  microphone heard noise) while another voice was speaking and an earlier clip had already ended, the voice
  "resumed" that finished clip and said it again from the start - audible with plain playback and the Voice Designer
  preview. Only a clip paused in the middle (or one that arrived while you were talking) is resumed now.
- **Voice clips no longer pile up in the audio graph** (#100): every spoken clip was wired into the voice effects
  (`routeAudio`) and never unwired, so a long conversation kept growing the graph. The wire is now cut when the clip
  ends or fails (and, as a safety net, when the next clip starts); the effects work for each clip as before.
- **The desktop build finishes without the optional local voice** (#97): `scripts/build_app.py` cleaned the piper
  folder at the end even when piper is not installed and stopped with "espeak data incomplete". The piper part now runs
  only when piper is installed (the same test that adds it to the package); with piper the check is as strict as before.
- Hands-free talk no longer starts two listening loops (#99): a second press of the button, or `/talk`, while the
  microphone is still starting is ignored, so exactly one loop runs and one more press ends it.
- **Company mode: a colleague can still open the files their own tasks made after Vaelon restarts** (#103). Which
  files a person's tasks made is now kept encrypted (`company_made.enc`), per person and per company, at most the
  newest 500 each; before, it was kept only while the app ran, so after a restart those files were refused. Each entry
  holds the file's path, its file id and its last-change time, so a new file at the same path (a deleted file's name
  used again by another task, another tool or by hand) is not theirs; a file changed afterwards (by anyone, also by
  saving it in another program) is no longer shown to them through Vaelon either - the file itself stays. Another
  colleague still cannot open them; a removed person's list is deleted; a damaged list is moved aside
  (`company_made.bad`) and a new one starts. When company mode is on and nobody is signed in (or the company data cannot be read), no file in Vaelon's
  output folder is shown.
### Security
- Re-test of the December audit fixes (#105). Three gaps closed: a network share written in Windows' own form
  (`\??\UNC\server\share`) is now refused like `\\server\share` before anything resolves it (resolving it logs in
  to that server); reading Vaelon's own source (`self_read`) and the approval card of `self_modify` refuse network
  shares too (before, they resolved `\\server\share`); and only the result links of a web search are free under the
  link budget - links written inside a result's title or snippet count like any other outside address, and a result
  whose link is not one plain web address is dropped. The other fixed areas (mail TLS, colleague file
  access, Live requests with the screen shared, undo in company mode) held, and new tests try to get around them.

## 0.20.0 - 2026-12-10
### Added
- **Attached files can be seen and deleted** (issue #58): Settings > Memory and folders > Attached files lists the
  copies of every file attached in the app (personal, each company's, colleagues'), opens them and deletes one, all or
  those older than N days; an optional automatic cleanup deletes them after 7, 30, 90 or 365 days (off by default;
  turning it on says how many files go now and asks first; then it runs at start and hourly, never while a task
  runs). Deleting a conversation offers to delete the files attached in it (those no other conversation names);
  `vaelon memory wipe` names them and asks. Only regular files inside Vaelon's own Attachments folders are ever
  deleted - never links, junctions, folders, network paths or anything else. A folder counts as Vaelon's in the
  default `Documents/Vaelon` (a company's only if that company exists) or, for another output folder, once Vaelon has
  saved an attachment into it while it was new or empty (it leaves a `.vaelon-attachments` note) or the owner said so
  in Settings; a link or junction in its place is refused. A file that a bill, an expense, an invoice or a quote uses
  (e.g. a bill added from an attached PDF) is kept, and nothing is deleted when those records cannot be read.
  Colleagues in company mode cannot list or delete them.
- **Interface in English, Bulgarian or German** (Settings > Look and sound > Interface language). The menus, the Help
  page, the examples menu, the notifications, the error messages of the forms, the longer texts of the screens (bank
  import preview, accountant's pack, recurring invoices, skipped library files) and amounts on screen follow it.
  Invoices, exports and what the model reads keep one fixed format. Vaelon still answers in the language you write in.
- **AI-made files are marked** (EU AI Act, article 50): documents, sheets, slides, audio and research reports carry
  machine-readable properties (Office custom properties `AIGenerated` / `DigitalSourceType` / `Generator`, PDF info +
  XMP, WAV INFO) and one short visible line, "Created with Vaelon, an AI assistant." Invoices, quotes and exports are
  not marked. The home screen says plainly that Vaelon is an AI assistant.
- **Crisis messages get a safe answer**: when someone writes that they want to die or to hurt themselves (English,
  Bulgarian, German), Vaelon answers at once, without the model: caring words, the emergency number (112 / 911), 988
  in the USA and Canada, findahelpline.com, and someone they trust. Nothing is learned; everyday phrases and negations
  are left alone; the model and the Live voice have the same rule for what the patterns miss.
- **Not a doctor, a lawyer or a financial adviser**: health, legal and money questions get general information and a
  short note that it is not professional advice, with a professional suggested when it matters; a possible medical
  emergency gets the emergency number first.
- **Receipts**: Money > Receipts (or `/receipts`, or "add this receipt" with a photo / PDF attached) reads the shop,
  amount, date and VAT of receipts, shows them for a check and saves each as a budget expense with the file kept.
  Duplicates are pointed out - the same file or receipt again, or a payment a bank statement already brought in (the
  receipt can be kept with it) - and a statement imported later recognises an expense saved from a receipt.
- **Pack for the accountant**: one folder per month with an Excel (summary, income, expenses with VAT, invoices,
  bills paid, bills due but unpaid) and every invoice PDF, receipt and bill file of the month, optionally as a .zip.
  Void invoices are listed and never counted; in the personal space only expenses with a document go in. Nothing is
  sent.
- **Recurring invoices**: Money > Recurring (or `/recurring`) sets up invoices that repeat every month, quarter or
  year on a day. On that day Vaelon issues the invoice in the normal unbroken numbering, makes its PDF and tells you -
  it never sends it. Each period is invoiced once, also after a crash or two runs at the same moment; missed days are
  caught up (at most three periods at once); pausing, deleting or undoing a plan never takes back an invoice.
- **Payment reminders**: an overdue invoice gets a polite reminder draft in Money > Reminders (or `/overdue`) - first
  friendly, then firmer - made only from your own invoice and business details. Nothing is sent by itself: you check it,
  then send it (asked every time) or copy it. A paid invoice, also from a bank CSV import, closes its reminder. In company
  mode sending has its own right (`mail.send`: owner and accountant).
- **Quotes**: Money > Quotes (or `/quotes`) makes quotes for clients as PDFs with their own numbers (Q-000001 ...)
  that never touch the invoice numbering. Draft, sent, declined and expired states, a reminder before a quote expires,
  and **Accepted** turns a quote into an invoice with the same lines in one step (asked first); a linked deal moves to
  won and keeps both numbers. "Make a quote for Acme: 10 hours of design at 60 EUR" and "what quotes do I have?" work
  by voice or text. In company mode quotes have their own rights: owner, accountant and sales make them, viewers see
  them, and accepting needs the right to issue invoices too.
- **Cash flow**: Money > Cash flow (or `/cashflow`) shows the next 30, 60 or 90 days week by week - unpaid invoices
  and bills by due date, the next bills of repeating ones and the usual income and spending of the last three months
  (estimates) - with the balance you type in, the lowest point and a warning when money may run short. Open deals are
  shown apart and never counted. "How does my cash flow look?" and "can I afford 2000 EUR next month?" are answered
  without the model. Read only: nothing is paid and no bank is connected.
- **Ask your folder**: Settings > Memory and folders > Your folders (or `vaelon library add <folder>`) indexes the PDF, Word, Excel,
  PowerPoint, text and Markdown files of a folder into an encrypted index on this computer; Vaelon then answers
  questions from the best passages and names the file. Keyword search, no model download. Document text is outside
  content (fenced, the task is tainted); hidden, linked-out and sensitive files are skipped; owner only.
- **Signed releases**: once the project's release key is published (`release-key.pub`), every download carries a
  `.minisig` signature made with an offline, password-protected key (never in GitHub): `minisign -H -Vm FILE -P KEY`.
### Security
- **Release builds install exact, hash-checked packages** (issue #95): every Python package of the Windows and Mac
  builds comes from a lock file with its exact version and the SHA-256 of each file (`requirements/`). A package
  whose file does not match stops the build, so a changed or swapped package cannot get into an installer, and two
  builds of the same version use the same packages. A new check installs the locks on Windows and macOS and makes
  sure a wrong hash is refused; Dependabot proposes updates of the locks. The local voice (piper-tts) is locked at
  1.8.0: 1.9.0 keeps its language data elsewhere, and the build's own check stopped the Windows installer rather than
  ship a voice that cannot speak.

A full audit (2026-12-03/04: three senior reviews of every module, a red team and a white-hat) - fixed:
- Network-share paths in every spelling (also "\/host/share") are refused before Windows touches them; the page
  route of the local app (which needs no key) could otherwise make Windows send the login hash to another computer.
- Mail checks the server's certificate and name (it accepted any certificate before), sends to exactly one address,
  and the mail servers are guarded settings like the model address (an update keeps your current values).
- Company mode: a colleague sees only their own uploads and files and what their role covers - no longer the kept
  receipts, the accountant's workbook or invoice PDFs through the preview or the receipt tools.
- Facts from memory and the profile in the prompt put planted links under the same budget as private files; a
  prefix of an address you wrote no longer counts as given; insights learned from GitHub count as outside content.
- Ask your folder finds secret file names in any spelling (other languages, look-alike letters, glued words) and
  blanks labelled values ("password: ...", "PIN = ...", "login: ...") before indexing; a short private value
  is recognised in any spelling before it goes to a search service.
- With the Live voice and screen sharing on, the requests Live passes to Vaelon are treated as outside text (no
  quick writing answers; changes ask first). File names in folder listings are fenced as data.
- An unreadable contacts file is never replaced by an almost empty one.
- A second review of these fixes (2026-12-09) closed what they missed: a Live request with screen sharing on no
  longer teaches the profile (a name or a city on the screen went in without asking); a page read from the 5-minute
  cache counts as a read page for the link budget, like a fresh one; the bank statement upload in the app follows
  the role's file rules like the import tool; the Polish word for password ("hasło") marks a secret file name.
### Changed
- **PRIVACY.md matches the code again** (issue #59): with a cloud model, the profile summary, matching memories and
  skills, the focus and attached files (with their path) travel with the message; learned skills, Vaelon's trash,
  quarantine, voices, usage counter, demo backups and the app window's storage are listed; how keys are sealed on each
  system is stated (on Linux only by file permissions); new outside contacts are named (payment reminders to clients
  with your payment details, Telegram messages, reading mail, Piper voices from Hugging Face, the model download,
  `vaelon doctor` to OSV.dev, the lookup sources); the link budget, the crisis answer, the not-advice note and the AI
  marks are explained.
- **New home page and navigation**: a calm home screen with today's calendar and money at a glance, big section
  buttons and a menu that stays out of the way until needed. Money sections (Paying, Getting paid, Planning, Business), the
  calendar (month, week and list views) and Settings (in sections) open as full pages with a Back button; forms hide
  behind "+ New". The cash flow shows cards that open their lists, and Business explains what the business details
  are for and guides the first steps of company mode. All of it works at phone width.
- After Vaelon has read outside content (a web page, a mail, a document), every change to money data - an invoice,
  a quote, a deal, a recurring plan, a payment mark, a contact - asks first, also in the answer that follows. Changing
  the bank details or the next invoice number always asks and shows the old and the new value. Deals, quotes and plans
  written after outside content keep that mark, so listing them later counts as outside content too.
- Approval cards treat every kind of line break and wide or no-break space as one, so padding cannot push a line out
  of view.
### Fixed
- A payment reminder is never sent twice (#102): it is saved as being sent before the mail goes and as sent after,
  so a failed save or a crash in between can no longer leave it a draft that could be sent again. A reminder
  Vaelon could not confirm (the connection was cut while handing it over, or the save after sending failed even
  after three tries) is listed under Sent as "not confirmed"; only a user who is sure it did not go out can put it
  back into the drafts (Getting paid > Reminders, never the model; refused while the invoice has another draft). An undo never makes such a reminder a draft again. A mail whose server already
  accepted it no longer counts as failed when only closing the connection fails (also for send_email).
- Crisis messages in the Live voice: when the person talks over an answer, what they say next is checked again
  (an interruption now ends the turn for the check, and a late end-of-turn from Google no longer splits their next
  sentence), and text sent into a Live session gets the same check before it reaches the model - a crisis message
  is replaced by the safe answer instead of being passed on (#104).
- The next invoice number can no longer jump ahead once an invoice was issued (#101): a jump (to continue the
  numbering of the program used before) is allowed only before the first invoice, so the numbering stays unbroken.
  Afterwards the next number can only be the one after the last invoice; setting it back to that number closes a gap
  an older version let through. Undo no longer moves the next number ahead once an invoice exists, so taking back
  such a change cannot reopen a gap. Demo invoices are outside the series and do not count.
- Scheduled tasks no longer write their prompt and answer into the open conversation, no longer teach the profile
  from the prompt and no longer send the open conversation to the model: the result goes to the inbox and a
  notification only (#94).
- Health, legal and money notes are no longer added to coding and everyday sentences ("the SVG path has stroke",
  "illegal instruction", "investment in unit tests").
- Crisis messages: an answer about someone else no longer makes the person's own message a "repeat"; the Live
  voice now runs the same check on what was said and gives the same safe answer.
- A document is kept when its AI-made metadata cannot be written (a scanner holding the file); Markdown front
  matter with Windows line ends keeps its place.
- A double click on Invoice for a deal can no longer issue two invoices.
- Undo no longer throws away a change made after it by a colleague, another task or the bank import - it says so
  and leaves the data as it is. This now covers invoices too: undoing "invoice 1 paid" keeps the payment of invoice 2
  recorded after it, and refuses when the same invoice was changed since.
- "Can you make the stroke thicker" and other design sentences with "stroke" no longer get the emergency note; a
  person having a stroke still does.
- Crisis messages: in the Live voice the short "I'm still here" comes only right after a safe answer, as in the chat;
  the Bulgarian and German answers name the 988 line like the English ones; `vaelon run --agent` gives the same
  safe answer first.
- A bank statement no longer counts a bill you had marked paid by hand a second time.
- Repeating bills on the 29th-31st, the next bill of a demo series, very long nested error texts, a month like
  2026-13, and long tool results that pushed your question out of the model's view.
- Deleting two files with the same name in the same second keeps both in the trash.
- The money tabs show only the newest answer when you page through months quickly; a locked app shows the sign-in
  from every form; microphone and Live errors and "Describe this" follow the interface language.
- Self-modification and the tests no longer write Windows line ends into the source; a test no longer shows a real
  notification.
- Check boxes line up with the other fields in form rows, and placeholders are no longer cut off.
- When the graphics cannot be used (very little free memory, a graphics driver reset) the window shows a calm glow
  instead of an empty space where the swarm should be, says why in the console, and brings the swarm back by itself
  as soon as it can; Help > "When something does not work" explains what to try.

## 0.19.0 - 2026-11-23
### Changed
- English answers and the Deals tab write "no." before a bill or invoice number instead of the numero sign
  (Bulgarian answers and the Bulgarian invoice keep it).
- The README shows a short demo of the app instead of a still picture.
### Added
- **Update check (off by default)**: Settings > Updates can check once a day whether a newer Vaelon is
  available, or once with **Check now** (`vaelon update` from a source install). It asks GitHub only for the
  newest version number - nothing about the user is sent - and never downloads, installs or runs anything: it
  shows the version and a link to the official download page, built by Vaelon itself. The release text is never
  shown or given to the model. The update address comes from the code only (the old `update_repo` setting is gone).
- **Download the model from the app**: when Ollama runs but the local model is missing, the first-run setup and
  Settings have a **Download the model** button with a progress bar - no terminal needed. Vaelon asks the
  user's own Ollama to download the model it is set to use, or one from Vaelon's list, one download at a time.
- **Choose the local model**: Settings and the first-run setup list a few models (light, balanced, with pictures,
  stronger, most capable) with what each is good for, its size and memory need, whether it fits this computer and
  how fast it will feel - Vaelon reads the memory, processor and graphics of the computer (never sent anywhere)
  and recommends one. Download and switch in place; only models from that list can be downloaded.
### Fixed
- The update check tries a lost connection once more and says network problems in plain words.
- Running from source (`vaelon app`) showed the interface of the last exe build instead of the fresh
  `npm run build`: the checkout's own build now goes first; the installed app serves only its packaged copy.
- Quick answers (bills, calendar, budget, bank import) show their lines as a real list; a calendar day
  heading no longer glues onto the previous day's last event.

## 0.18.0 - 2026-11-18
### Changed
- **A new interface.** A navigation rail with line icons (conversations, money, calendar, voice, examples, help,
  settings), a slim top bar with the status, a welcome screen with things to try, message bubbles, a new composer,
  calmer panels, sentence-case text and one warm accent colour. The swarm and its animations stay. The previous
  interface (0.17.0) is kept in `versions/0.17.0-classic`.
- **Smaller app: 130 MB instead of 197 MB** (a 41 MB installer). Only parts the app never uses were left out (Hebrew /
  Arabic voice models, unused speech dictionaries, a native C library, web-server and training code); checked with
  the senior reviewer and the white-hat tester, and the voice output was compared phoneme by phoneme with the old
  bundle (identical).
- Examples, hints, help, demo data and documents are neutral (no country-specific numbers, providers or currencies).
### Added
- **macOS.** Vaelon runs on a Mac (macOS 14 or later, Apple silicon). `scripts/build_mac.py` (run on a Mac) builds `Vaelon.app` and a
  drag-to-Applications disk image. No paid Apple account is used: the app is signed ad hoc and not notarised, so the
  first time macOS asks once (System Settings > Privacy & Security > "Open Anyway"). On a Mac the vault's master key
  is sealed with a key kept in the macOS Keychain, notifications use Notification Center, the built-in `say` voice
  stands in when Piper has no voice for a language, and Mac private places (Keychains, cookies, mail, messages, browser
  data, shell history) and auto-start places (LaunchAgents, login shell files, crontab) are protected like their
  Windows counterparts. The release workflow builds both systems.
- **Settings > Look and sound**: switch off the visual glitches, the voice glitches, or the orange dot before
  Vaelon's messages.
- **Get Ollama**: the first-run setup and Settings have a button that opens Ollama's official download page when
  the local model server is not answering; the setup checks again by itself every few seconds.
- **Install and start** on Windows and macOS is explained step by step in the README, Getting Started and Help
  (SmartScreen / Open Anyway, the microphone permission, where the data lives, how to uninstall, the system voice).
- **Installer** (`installer/vaelon.iss`, Inno Setup): installs into Program Files (one administrator prompt, so no other
  program can change Vaelon's files), replaces the whole program folder on update, waits for a running Vaelon, starts
  Vaelon as the normal user, and never touches your data (`~/.vaelon`, `Documents\Vaelon`) on install, update or
  uninstall.
### Security
- The installed app ignores `VAELON_UI_DIR` (another program could otherwise point it at a foreign page that would get
  the access key), refuses to import modules that were left out of the bundle (a file planted under such a name never
  runs), and refuses to run as administrator. `check_secrets.py` refuses certificate and key files.
- **A red-team attack, a white-hat analysis and a senior review (2026-11-18).** What changed:
  - Settings files and folders that run code by themselves now always need your approval before Vaelon writes them:
    any dot-file or dot-folder (`.gitconfig`, `.git/config`, `.zlogin`, `.config/fish`, `.vimrc` ...), app settings
    areas (`AppData`, `~/Library`, except iCloud / cloud-drive folders and Temp) and many more program and shortcut
    types (`.pth`, `.docm`, `.library-ms`, `.terminal` ...). A name ending in a dot or a space is refused on Windows
    (Windows silently drops them: `run.bat.` became `run.bat`).
  - Outside content can no longer be "washed" through the conversation: an answer written after a web page, a file or
    an import is marked, and later turns keep the extra care (addresses nobody gave, your data going out, remembering,
    handing work to a specialist, self-learning). Imported calendar events, bills read from files and bank lines keep
    their origin, so showing them later counts as outside content too. Links that a page or a search really returned
    still open without a card.
  - After Vaelon read your own data (contacts, files, bills ...), sending it to an address nobody gave needs your yes.
  - A scheduled task always needs your approval (it runs later with nobody watching). The approval card for writing a
    file shows what will be written; the card for code shows the task.
  - Downloads and attachments get the "from the internet" mark (Windows Mark of the Web, macOS quarantine), so Office
    opens them in Protected View and Windows / macOS check programs before they run.
  - Commands that touch Vaelon's Keychain item are refused; commands that make something start by itself get a
    warning on the card. The release workflow builds with read-only rights and a fixed Inno Setup version.
### Fixed
- **macOS needs version 14** (the bundled numpy / onnxruntime are built for it) and Apple silicon: the app now says
  so itself (`LSMinimumSystemVersion` 14.0) and every page says the same. After ElevenLabs (cap reached or not
  answering) a Mac falls back to its own voice, like Windows. Feedback notes name the real system.
- Texts no longer send users of the installed app to terminal commands only a source install has.
- **The animation could disappear.** A minimised window (zero size) with two or more tasks running turned every
  particle into an invalid number and the swarm stayed empty until a restart; a lost graphics context (after a driver
  or GPU reset) was never rebuilt; if graphics could not start at all, the whole window went blank. Now a zero size is
  ignored, invalid numbers are repaired, a lost context is rebuilt after 3 seconds and a failed start is retried while
  the rest of the app keeps working. The motion is damped per second instead of per frame, so on a busy computer a
  glitch no longer throws the particles out of view, and the companion's orb stays visible under "Click to start".

## 0.17.0 - 2026-11-16
### Added
- **Profiles (optional)**: Business, Learning, Coding, Creator, Everyday life - pick none, one or several in the
  first-run setup or Settings > Profiles. A profile keeps a few of its tools always ready, tells Vaelon in one line how
  you like to be helped and puts its examples first in the menu. Nothing is switched off and no right is granted.
- **Help page** (the ? button, `/help`): everything explained in one place, with search; the screens keep only short
  hints and a small "?" that opens the right section. `/menu` opens the examples menu.
- **Feedback** (Help > Feedback, `/feedback`): an idea, a problem, a question - saved as a text file you can read
  before sharing (your text, the Vaelon / Windows version and local-or-cloud; no name, keys, files or chats). Nothing
  is sent by itself.
### Security (a full review of every file by five reviewers, then an attack on the running app)
- Another program could take over Vaelon's port on Windows (a second program may bind a port in use) and receive the
  app's key and everything typed. The port is now held exclusively, the app checks that the core proves it knows the
  key before it hands anything over, and the Live voice bridge does the same both ways - the key never crosses it.
- After outside content (a web page, an e-mail, a file) entered a task: opening an address the model made up (a way to
  send your data out), remembering, forgetting, undoing and handing work to a specialist now need your approval; a
  specialist inherits and returns that state; facts learned from the web mark the task the same way.
- Writing a program, script or shortcut, or into a place where files start by themselves (Startup folder, shell
  profile, git hooks), always needs approval. The approval card shows the whole action (nothing blanked but your real
  stored keys) and the folder of a command. "Allow" answers only the card you see (a stale card or a double click
  cannot approve the next action).
- Files: searches can no longer leave the allowed folders or see Vaelon's data; network shares, devices and hidden
  streams are refused before anything touches them; more credential files are protected (git, npm, Docker, browsers,
  PowerShell history ...); big files and pages are read only up to a limit and with a deadline.
- Company mode fails closed (an unreadable company file keeps Vaelon locked), a person can never be left without a
  company (they would have landed in the owner's space), locking or signing in ends Live voice and clears the screen,
  scheduled tasks run as the owner, re-enabling company mode takes the new PIN.
- The audit log can no longer be stopped by a broken line, keeps its chain under parallel tasks and stores what you
  wrote encrypted; scheduled tasks and their results are encrypted too.
### Security (white-hat penetration test, 2026-11-18: three testers + the lead, fixes agreed with the senior reviewer)
- After outside content, a search or lookup that would send YOUR data (memory, profile, a file, mail, money) to an
  outside service asks first - ordinary searches stay silent.
- Approval cards show the action as it is: hidden characters (right-to-left tricks, zero-width, control codes) are
  removed and said so, the end of a long text is always visible, and Vaelon's own remark is shown apart.
- Encrypted files never accept plain text (a forged company file keeps Vaelon locked); planted memory rows are dropped.
- Security settings in config.json (model server, allowed folders, auto-approve ...) changed by anything other than
  Vaelon are not used - the last trusted values are, and Settings shows a red warning (`vaelon config confirm` accepts).
- A code change outside approved updates shows a red warning in the app and a Windows notification; deleting the
  signed list of files no longer resets the trust.
- Some actions (commands, deleting for ever, sending mail / SMS, calls, downloads, extensions, self-changes) can never be
  set to skip the approval card.
- Idle connections are closed after 20 s and at most 64 are served at once; a colleague's attachments are previewed in
  the app, never opened in the owner's Office; attachments get the Mark of the Web (Protected View); CSP tightened;
  the window bridge exposes nothing the page could misuse; saves retry when Windows briefly locks a file.
### Fixed
- Undo never takes an issued invoice back (the numbering stays unbroken); "45,20 lv." is 45.20; bare dates such as
  "20.11 at 15:00" are read; impossible dates ("31.11") are refused; an unreadable reminders or profile file is never
  overwritten; invoice rows never split across pages; phone numbers and IDs stay text in Excel; control characters
  no longer break exports; .ics import converts time zones, skips duplicates and marks repeat rules it cannot follow.
- "What time is my meeting?" is no longer answered with the clock; a JSON example in an answer is no longer run as a
  tool; the ElevenLabs monthly cap holds when many sentences are voiced at once; the companion can no longer open two
  microphones; the newest phrase always wins in hands-free.

## 0.16.0 - 2026-11-15
### Added
- **Company mode** (Money > Company, `/company`, `vaelon company enable`). Off by default - then nothing changes.
  - **Companies**, each with its OWN bills, invoices, business details, budget, deals and journal
    (`~/.vaelon/workspaces/<id>/`); the personal workspace keeps today's files and is the owner's alone.
  - **People with roles and a PIN** (4-8 digits, PBKDF2; five wrong tries lock that person out for a minute):
    owner (everything), accountant (bills, invoices, budget, bank import, export, journal; reads deals), sales (deals;
    reads invoices), member (records expenses and income; reads bills), viewer (reads only).
  - **Lock** button; a locked Vaelon answers nothing but the sign-in. On the owner's PC the owner is signed in at start
    unless "ask for a PIN when Vaelon starts" is ticked.
  - **Work mode** for everyone who is not the owner: their tasks never see the owner's memory, profile,
    conversations, calendar, files, mail or settings - only money and lookup tools, and their own conversation. They see
    only their own tasks; the calendar, conversations, settings and voice designer are hidden from them.
  - **Journal** of who changed what (bills, invoices, budget, deals, people, sign-ins, undo), encrypted and chained
    with an HMAC - a line changed, removed or inserted outside Vaelon is reported.
  - Reminders cover every company, not only the open one.
  - Connected tools (MCP) - e.g. accounting software - only for the owner and the accountant. `docs/ACCOUNTING.md`:
    Xero and QuickBooks Online have MCP servers; other programs export through Excel for now.
- Honest limit, said in the app: on ONE Windows account this protects against mistakes and casual misuse, not against
  someone who can use that Windows account directly. Separate Windows accounts give real separation.

## 0.15.0 - 2026-11-15
### Added
- **Bank statement import** (Money > Budget > Import bank CSV, or attach the CSV and say "import this bank statement"). Reads
  column names in several languages, `;` `,` or tab, UTF-8 or Windows-1251, decimal comma or point; Revolut's
  reverted / declined lines are skipped. A payment that matches an unpaid bill marks the bill paid; an incoming payment
  that matches an invoice marks the invoice paid; the rest becomes budget expenses / income with a guessed category.
  You see a preview first; nothing is imported twice; one Undo takes a whole import back.
- **Exams**: "I have a maths exam in 3-4 days" puts the exam in the calendar (reminder the day before; a range
  takes the earlier day) and offers a study plan; "topics: ...; 1 hour a day" spreads the topics over the days left,
  the last day a mock exam, every session in the calendar. New skill `exam-prep`, tool `study_plan`.
- **Birthdays, name days, anniversaries**: "Mum's birthday is on 12 March" - yearly, reminded the day before at
  09:00. "I forgot Peter's birthday, it was yesterday" - saved for next year, with an offer to write an apology.
- **Excel files look like real templates**: a title, an Excel table with filters, money / % / dates formatted, a totals
  row with SUM formulas, a chart when the data suits one (horizontal bars for long names), print settings.
- **PowerPoint files are designed**: a dark cover, an agenda for longer decks, big-number slides ("90% - ..."), two
  columns for many short points, text that grows when there is little of it, a footer with the page number.
- **Demo data**: `vaelon demo load` / "load demo data" adds made-up bills, a budget, deals, invoices (numbered
  DEMO-..., outside the real series) and calendar entries; "remove the demo data" removes only those.
- Skill `code-mentor`: explains code to someone learning, line by line, with exercises.
### Changed
- **Money is in euro** by default; amounts said in a former national currency of the euro area are converted at its
  fixed rate.
- The companion: the orb always fills from the centre (the far-away entrances left the small orb empty for
  seconds), and the five buttons fit the window (the last one was cut off).
- More spellings of the name are corrected: Waelon, Welon, Walon, Vealon.
### Security
- Text that looks like a formula (`=`, `+`, `-`, `@`) stays text in every Excel file Vaelon writes - a bank
  statement line or a client name can never run as a formula.

## 0.14.0 - 2026-11-15
### Added
- **Deals** (Money > Deals, `/deals`): the sales you are working on - client, what it is about, value, stage
  (lead 10 %, contacted 20 %, proposal 50 %, negotiation 75 %, won, lost), expected close date, a next step with a
  date and a log of notes. The pipeline shows the open value and the expected (weighted) value, late next steps,
  deals with no movement for two weeks, and won / lost / win rate this year.
- Vaelon reminds you on the day of a next step and once when an expected close date passes with the deal still open.
- A won deal becomes an invoice in one click (or "make the invoice for the Acme deal").
- Say it: "new deal with Acme: website 5000 EUR", "new deal with Globex for a mobile app 12000 EUR", "Acme is at
  the proposal stage", "move Globex to negotiation", "follow up with Globex on Friday about the contract", "follow up with Acme
  tomorrow: send the proposal", "we won the Acme deal", "Initech said no", "how are my deals going?" - answered at once. A question
  ("did we win Acme?") changes nothing, and a stage word only acts when a deal's client is named.
- The Excel export has a "Deals" sheet. Stored encrypted (`deals.enc`).

## 0.13.0 - 2026-11-15
### Added
- **Budget** (the ¤ button now opens "Money": Budget, Bills to pay, Paid, Invoices, My business; also `/budget`).
  Income and expenses, a monthly limit per category and an overall one, a bar per category (green, amber from 80 %,
  red over the limit). Paid bills count as spending by themselves, so nothing is typed twice.
- Say it: "spent 30 EUR on groceries", "spent 12 EUR on coffee yesterday", "got paid 2000 EUR salary", "set a budget
  of 400 EUR for groceries", "set a budget of 100 EUR for eating out", "how is my budget?", "how much is left for
  eating out?", "how much did I spend this month" - answered at once; an expense that takes a category past 80 % or past
  its limit says so in the same answer.
- Everyday categories guessed from words (groceries, eating out, transport, car, shopping, health, entertainment,
  education, gifts, travel, home, kids, pets, personal care) next to the bill categories.
- One budget currency (EUR by default); other currencies are listed apart.
- The Excel export has a third sheet, "Budget". Stored encrypted (`budget.enc`).
### Fixed
- "1 invoices waiting" now reads "1 invoice is waiting".

## 0.12.0 - 2026-11-15
### Added
- **Bills and invoices** (the ¤ button, `/bills`). Vaelon never pays anything: it keeps the list, reminds and
  writes documents; paying is always done by you, in your bank.
  - Bills to pay: who, how much, by when, a category (guessed: electricity, water, rent ...), a number, notes and a
    repeat (monthly, every 3 months, yearly). Paying a repeating bill adds the next one with the same amount as an
    estimate (`~`) until the real bill arrives. Reminders a few days before the due date (default 3), on the day,
    and once when it is overdue (only between 08:00 and 22:00).
  - Say it: "add a bill: electricity 45.20 EUR due 25.11", "add a bill: internet 25 EUR due 30.11", "I paid the electricity bill",
    "what bills do I have to pay?", "how much did I pay for electricity this year?", "who owes me?" - answered at once,
    without the model.
  - Read a bill from a PDF, Word file or photo: attach it and say "add this bill" (vendor, amount, due date and
    number are read from it; what could not be read is said).
  - Invoices you issue: one unbroken 10-digit series, your business details, items, VAT (with the legal note when
    no VAT is charged), a due date, a PDF made on this computer. An issued invoice is never
    deleted - it can be voided and its number stays used.
  - Totals by category, an Excel export (bills + invoices) for an accountant.
  - Stored encrypted (`bills.enc`); amounts are kept in cents, never in floating point.

## 0.11.0 - 2026-11-15
### Added
- **Calendar** (the ▦ button, `/calendar`): appointments with a time, a length, a place and notes; all-day events;
  repeats (daily, weekly, monthly, yearly - a 31st falls back to the month's last day); skip one date of a
  repeating event; overlap warnings; a reminder before each appointment (Windows notification + a line in the app).
  Stored encrypted (`calendar.enc`).
- Say it: "add a dentist appointment on Friday at 10", "add a meeting with Ana on 20.11 at 15:00", "what do I
  have tomorrow?", "what's on my calendar" - answered at once, without the model. The model has tools to add, list, find,
  move and cancel events.
- **.ics both ways:** export the calendar for Google Calendar, Outlook or a phone; import an .ics file from them.
- Times in words: weekdays ("on Friday", "next Monday"), dates ("20.11", "on 3.2.2027") and months ("20 November",
  "November 20") - reminders understand them too.

## 0.10.0 - 2026-11-15
### Added
- **Phone and email in Settings:** pick your email provider (Gmail, Outlook, Yahoo ...), enter your address, the
  app password and the Twilio details - all encrypted. Port 465 providers work too.
- **Contacts Vaelon can save:** "save Mum's number +1 555 0100" - kept encrypted (an old `contacts.json` is moved in).
- **The swarm never starts the same way:** a fresh random seed every start, six entrances (scatter, big bang,
  rain, ring, stream, spiral), a different tint and light wave, and - now and then while idle - figures: a sphere,
  a torus, a double helix, a galaxy, a wave and the dotted V of the logo, at random moments, sizes and angles.
### Changed
- **The app opens on a new conversation;** earlier ones are one click away in the list (❏).
- **The companion opens fully visible** (top right of the screen) and remembers where you put it. At 125 % or
  150 % display scaling it used to open almost completely off the screen.
### Fixed
- **"Valon":** speech recognition wrote the name as "Valon" and the model believed it. Whisper now gets the name as
  a hint, common mishearings are corrected (Valon, Vallon ... -> Vaelon) and the model is told.
- The swarm's animation runs on its own clock, so on a slow PC an entrance or a figure never ends before the
  particles get there.

## 0.9.0 - 2026-11-13
### Faster
- **The cloud voice (ElevenLabs) now streams:** a sentence starts to sound about 0.15 s after its first audio
  arrives, instead of after ElevenLabs has finished all of it - on a 10-second sentence about 2 s sooner (measured
  with a stand-in that generates at 4x real time). The Voice Designer effects were rebuilt to work piece by piece
  with the same sound (same length; the loudness curve matches the whole-clip version to 99.6-100 %).
- Checked once against the real ElevenLabs (61 characters): the stream and its audio format work. Its first audio
  came after about 0.9 s of generation plus 0.55 s for a new connection (opened in advance during a conversation);
  a short sentence then arrives almost at once, so streaming helps most with long sentences.
- The streamed voice's tools are loaded in the background right after start (when ElevenLabs is your voice),
  instead of costing about 0.3 s on the first sentence.
- A sentence that was already spoken comes from the cache: no new request, no credits. If ElevenLabs refuses or
  cannot be reached before sending audio (nothing billed), the local voice answers - with no second cloud attempt.
- When you interrupt, the app stops reading the stream and the core closes the connection to ElevenLabs.
### Fixed
- **The voice could start the whole answer again from the beginning** when the finished answer differed from the
  streamed one only by a space at the end. Now it only starts over when the text really changed.

## 0.8.0 - 2026-11-13
### Faster
- **Spoken exchanges start about half a second sooner.** With a cloud speech-to-text engine, transcription begins at
  the first short pause instead of after the full 0.7 s of silence; if you go on talking, that attempt is dropped.
  The same audio goes to the same engine as before, only a moment earlier.
- **Connections are ready when you finish.** The moment you start talking or typing, the core opens the HTTPS
  connections your request will need (speech-to-text, model, cloud voice - only services you already chose). The
  request that does it is empty: no key, no text, no audio. One shared keep-alive pool serves all three calls.
- **The local voice is ready sooner and its first sentence is quicker:** both voices load side by side (about
  3.5 s instead of 5.5 s on the reference PC) and each runs once while warming up, so the first real sentence takes
  0.25 s instead of about 0.6 s.
- **The window appears about 0.6 s sooner:** the voices now load right after the window has opened, not
  during start-up.
- **Spoken "what is ..." questions to a cloud model skip the Wikipedia pre-fetch** (about half a second); the
  model can still look things up itself. Typed questions, questions about people and local models keep it.
### Added
- **`/speed`:** after every answer, a line shows how long each part took after you finished - your words as text,
  the first words of the answer, the first sound of the voice. Measured on your own PC with your own services.

## 0.7.0 - 2026-11-12
### Added
- **MCP connections:** Vaelon can use tools from outside programs and services that speak the Model Context
  Protocol (`vaelon mcp add ...`). Its own client, no SDK: local servers (stdio) and remote ones (Streamable
  HTTP), both the 2026-07-28 revision and the older handshake-based ones. You approve a server and its tools once;
  every call still asks you; a tool the server changes afterwards is blocked; results are treated as outside data.
- **Settings in the app** (the gear button, `/settings`): your name, the model provider and model, API keys,
  voice and speech-to-text engines, the ElevenLabs monthly limit, learning on/off; shows the data sources and the
  connected MCP servers. **Keys can be entered in the app:** they go straight into the encrypted vault, are never
  shown again and no part of the API can read them back.
- **First-run setup:** a brand-new installation is asked for a name and where to think (this PC, with a check that
  Ollama and the model are there, or a cloud provider with your own key). Every step can be skipped.
- **Several conversations:** a list of chats (the ❏ button, `/chats`, `/new`) - open, rename, delete. Each chat
  and the list of titles are encrypted; the earlier single history becomes the first chat. The window opens on the
  chat that was open last.
- **More reliable web search:** a chain of sources - Tavily and Brave Search with a free key (official APIs), the
  public engines without a key, Wikipedia as the last resort. Results are de-duplicated, spread over sites and
  ordered by match; questions about "today" or "news" ask for recent results. When no engine answers, Vaelon says
  so instead of pretending nothing exists.
- **Stock data from official sources:** with a free Twelve Data and/or Finnhub key Vaelon uses them before
  Yahoo Finance (which stays the keyless fallback); a failing source hands over to the next and every answer
  names where its numbers came from. Keys go in a request header and only to their own host.
- **App icon:** the dotted V on Vaelon.exe, both app windows, the installer and the browser tab
  (`scripts/make_icons.py` rebuilds it from `brand/logo-v.webp`).

## 0.6.0 - 2026-11-11
### Added
- **Live voice** in the companion (the bolt button): real-time conversation through Gemini Live - answers in
  about 1.5-2 s, can be interrupted, and sees the screen continuously when the eye is on. Opt-in; the microphone
  audio goes to Google while it is on. The key stays in the core (local bridge); everything real is still done by
  Vaelon's own agent with its approvals.
### Changed
- The Gemini provider preset uses a model that new keys can reach.

## 0.5.0 - 2026-11-10
### Changed
- **The project is now called Vaelon.** Package, command (`vaelon`), app (`Vaelon.exe`), data folder (`~/.vaelon`)
  and created files (`Documents/Vaelon`) carry the new name. Data written by earlier private builds is moved over
  automatically at the first start; keys, memory and history keep working unchanged.

## 0.4.0 - 2026-11-10
### Added
- **The companion:** hands-free now opens a small always-on-top window you can drag anywhere - a live orb, your
  words, the answer, and buttons for microphone, stop and back-to-full-window.
- **It can see your screen:** with the eye switched on, questions about what is on the screen are answered from a
  screenshot (no extra approval while the eye is on; never after outside content entered the task).
### Changed
- No more false warning for Google API keys that do not start with "AIza".

## 0.3.0 - 2026-11-09
### Added
- **Create files:** Word, PDF, Markdown and text documents, Excel spreadsheets, PowerPoint presentations, and spoken
  audio / two-voice podcasts (local voice). File cards in the chat: Open, Show in folder, Play.
- **Deep research:** `/research <topic>` - parallel searches and page reads, a report with real numbered sources,
  saved as a Word file.
- **Reminders** ("remind me in 20 minutes to ...") with Windows notifications and in-app notices; scheduled tasks
  can be set from the chat and report back the same way.
- **Attachments and vision:** attach pictures and documents (paperclip, paste, drop); cloud vision on Groq.
- Reading of .xlsx and .pptx documents.
### Changed
- Vaelon refuses to invent the content of a file, picture, order or account it was not shown.

## 0.2.0 - 2026-11-09
### Added
- **Several tasks at once.** Up to four requests run at the same time, each on its own agent. The swarm splits into
  one cluster per task (own colour, own shape); click a task's label to see every step it has taken, its answer as
  it is written, and to cancel it. Finished tasks burst and the matter flows back into one body.
- **Hands-free conversation** (`hands-free` button or `/talk`). The microphone stays open: speak, Vaelon answers
  aloud, speak over it to interrupt, say "stop" to cancel. Spoken answers are short by design.
- **Several lookups in one step.** When a cloud model asks for several read-only tools at once they run in parallel.
- **Lookup cache.** Repeated searches, pages, weather and prices are reused for a short time.
- `vaelon about`, an About tab, `vaelon update`, `/stop`, `POST /cancel`, `GET /jobs`.
- Project files for publishing: CONTRIBUTING, CODE_OF_CONDUCT, PRIVACY, release workflow, installer script.

### Changed
- **License: GPL-3.0-or-later** with an author-attribution term (see `NOTICE`). Earlier, unpublished versions were
  marked Apache-2.0.
- "Compare A and B" questions go to the model instead of a single live source.
- Keep-alive connections for the cloud voice and cloud speech-to-text.

## 0.1.0
First private version: local-first agent, tools, safety model, vault, voice designer, desktop app.
