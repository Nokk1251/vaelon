// The Help page in German (#69, phase 2) - a first version; it should be read by a native speaker before a release.
// Same sections as help.ts; TypeScript refuses a missing or an extra one. Button and section names follow i18n.de.ts.
import type { HelpBook } from "./help";

export const HELP_DE: HelpBook = {
  start: {
    title: "Erste Schritte",
    body: `Vaelon ist ein Assistent, der auf **deinem** Computer läuft. Schreib ins Befehlsfeld, was du willst, oder sprich mit ihm.

- **Start**: Vaelon öffnet sich auf der Startseite: frag alles im Nachrichtenfeld, sieh deinen Tag, was in den nächsten 30 Tagen ansteht und, wenn eingeschaltet, deine Finanzen. Einstellungen > Aussehen und Klang wählt ihr Aussehen (*Assistent und heute*, *Himmel*, *Assistent zuerst*, *Vaelon fasst zusammen* oder *Finanzübersicht*) und kann die Beispielfragen ausblenden. Im *Himmel* ist dein Tag ein Bogen, auf dem die Sonne die Uhrzeit zeigt, die nächsten 30 Tage sind ein Fluss darunter, und jeder Stern ist etwas Echtes: klick ihn an, oder geh mit Tab hin und drück Enter, um zu sehen, was es ist. Ein Computer ohne WebGL zeigt stattdessen *Assistent und heute*.
[b]- **Das Menü** (Start, Chat, Bezahlen, Forderungen, Planung, Kalender, Geschäft...) gleitet heraus, wenn die Maus den linken Fensterrand erreicht, oder mit der Menütaste oben links. Einstellungen > Aussehen und Klang kann es immer sichtbar lassen. Auf dem Telefon ist es die Leiste unten.
[p]- **Das Menü** (Start, Chat, Kalender und Bezahlen für die Haushaltsfinanzen...) gleitet heraus, wenn die Maus den linken Fensterrand erreicht, oder mit der Menütaste oben links. Einstellungen > Aussehen und Klang kann es immer sichtbar lassen. Auf dem Telefon ist es die Leiste unten.
- **Privat oder geschäftlich**: Vaelon beginnt als persönlicher Assistent. Wenn du auch Ausgangsrechnungen oder Angebote schreibst oder Deals verfolgst, schalte **Einstellungen > Du > Ich nutze Vaelon auch für ein Geschäft** ein: das Menü zeigt dann auch diese Seiten und den Firmenmodus. Der Schalter blendet nur ein und aus - nichts wird gelöscht, und im Chat funktioniert in beiden Fällen alles.
- **Beispiele**: Beispielanfragen zum Anklicken, jedes Werkzeug, jede Fähigkeit und jeder Befehl.
- **Befehle mit Schrägstrich**: tipp \`/help\`, \`/new\`, \`/chats\`, \`/calendar\`, \`/budget\`, \`/settings\`... ins Befehlsfeld.
- **Mehrere Aufgaben gleichzeitig**: schick eine neue Anfrage, während eine läuft. Bis zu vier laufen gleichzeitig. Klick auf das Etikett einer Aufgabe, um ihre Schritte zu sehen oder sie zu stoppen.
- **Rückgängig**: sag *„rückgängig“*, um die letzte Änderung von Vaelon zurückzunehmen (eine Datei, eine Rechnung, ein Kontakt...).
- Vaelon antwortet in der Sprache, in der du schreibst. Die Oberfläche selbst kann Englisch, Bulgarisch oder Deutsch sein: Einstellungen > Aussehen und Klang > Sprache der Oberfläche. Einfache Fragen auf Englisch oder Bulgarisch (Uhrzeit, Wetter, Kurse, *„what bills do I have“*) werden sofort beantwortet, ohne das Modell. Die schnellen Abkürzungen verstehen noch kein Deutsch: auf Deutsch erledigt das Modell dieselben Aufgaben, langsamer und je nach Modell.

**Vaelon starten**: Windows - Startmenü > Vaelon. Mac - Programme > Vaelon (oder Spotlight). Beim ersten Mal auf dem Mac fragt macOS um Erlaubnis: Systemeinstellungen > Datenschutz & Sicherheit > **Dennoch öffnen**.

**Ein Modell ist nötig** für Gespräche, Dateien und Recherche: installiere die kostenlose App Ollama (in den Einstellungen gibt es die Taste **Ollama holen (kostenlos)**), wähl dort ein Modell - die Liste sagt, wofür jedes gut ist, wie viel Speicher es braucht und ob es auf diesen Computer passt - und drück **Modell herunterladen**, oder füge in den Einstellungen einen Cloud-Schlüssel hinzu. Siehe *Wo gedacht wird*.

**Kein Arzt, Anwalt oder Finanzberater.** Bei Fragen zu Gesundheit, Recht und Geld gibt Vaelon allgemeine Informationen und sagt das auch; für Entscheidungen frag eine Fachperson. Im Notfall ruf die 112 (EU) oder die 911 (USA und Kanada) an.`,
  },
  profiles: {
    title: "Profile (optional)",
    body: `Ein Profil sagt Vaelon, wofür du es meistens nutzt. Wähl keins, eins oder mehrere unter **Einstellungen → Du → Profile** und ändere sie, wann du willst.

| Profil | Gut für |
|---|---|
[b]| Geschäft | Rechnungen, Ausgangsrechnungen, Budget, Deals, Termine |
| Lernen | Lektionen, Prüfungspläne, Erklärungen, Übungstests |
| Programmieren | Code schreiben und prüfen, Projektdateien |
| Kreativ | Berichte, Folien, Tabellen, Podcasts, Recherche |
| Alltag | Erinnerungen, Kalender, Geburtstage, Haushaltsbudget |

Ein Profil tut nur drei Dinge:
1. einige seiner Werkzeuge sind immer bereit, sodass sie auch ohne die üblichen Wörter funktionieren;
2. Vaelon bekommt eine kurze Zeile dazu, wie du gern unterstützt wirst;
3. seine Beispiele stehen im Menü zuerst.

Nichts wird abgeschaltet: jedes andere Werkzeug funktioniert weiter. Ein Profil gibt nie zusätzliche Rechte.`,
  },
  voice: {
    title: "Stimme: mit Vaelon sprechen",
    body: `- **Mikrofontaste**: sprich eine Anfrage.
- **Freihändig** (\`/talk\`): ein Gespräch. Sprich, hör zu, unterbrich durch Reden. Sag *„stopp“* zum Beenden.
- **Begleiter**: das kleine runde Fenster, das über anderen Programmen bleibt. Es kann zuhören, sprechen und, wenn du das Auge einschaltest, deinen Bildschirm ansehen.
- **Live-Stimme (der Blitz ⚡ im Begleiter)**: Gespräch in Echtzeit über Google Gemini Live. Sie braucht einen Gemini-Schlüssel, und deine Stimme geht an Google, solange sie an ist. Mit dem Auge (Bildschirm teilen) gilt, was Live an Vaelon weitergibt, als fremder Text, weil das Cloud-Modell es nach dem Blick auf deinen Bildschirm geschrieben hat: Änderungen („merk dir“, eine bezahlte Rechnung ...) fragen dann zuerst im kleinen Fenster.
- **Auge**: lässt Vaelon auf deinen Bildschirm schauen, wenn eine Frage ihn betrifft. Es funktioniert nur, solange es eingeschaltet ist.
- **Stimmdesigner** („Stimme“ im Seitenmenü oder \`/voice\`): Tonhöhe, Tempo und Effekte von Vaelons Stimme. Die lokalen Stimmen sind kostenlos und privat. ElevenLabs-Stimmen laufen in der Cloud und haben ein Monatslimit (Einstellungen → Stimme).

Die installierte App spricht mit der eigenen Stimme deines Computers. Fehlt für eine Sprache eine Stimme, füge eine hinzu: Windows-Einstellungen > Zeit und Sprache > Spracherkennung; Mac: Systemeinstellungen > Bedienungshilfen > Gesprochene Inhalte > Systemstimme > Stimmen verwalten. (Bei einer Installation aus dem Quellcode fügt \`vaelon voice-setup\` die privaten neuronalen Stimmen hinzu.) Ist die Oberfläche auf Deutsch, liest eine lokale deutsche Stimme deutschen Text vor, wenn es eine gibt: füge in Windows eine deutsche Stimme hinzu oder führe \`vaelon voice-setup --german\` aus (optionaler Download von etwa 60 MB; ohne den Befehl wird nichts heruntergeladen). Ohne deutsche Stimme liest die englische wie bisher.`,
  },
  models: {
    title: "Wo gedacht wird: Modelle und Schlüssel",
    body: `- **Lokal** (Ollama): alles bleibt auf diesem PC. Auf einem schwachen Computer ist es langsamer.
- **Cloud** (Groq, Gemini, OpenRouter, Mistral...): viel schneller. **Dein Text wird an diese Firma gesendet.** Es braucht deinen eigenen API-Schlüssel; die meisten haben einen kostenlosen Tarif.

Schlüssel werden **nur** in den Einstellungen eingegeben (oder mit \`vaelon key set NAME\` im Terminal), nie im Chat. Ein Schlüssel geht direkt in den verschlüsselten Tresor auf diesem Computer. Er wird nie wieder angezeigt und nur an seinen eigenen Dienst gesendet. Tausche einen Schlüssel nach 90 Tagen aus (die Einstellungen markieren alte Schlüssel).`,
  },
  files: {
    title: "Dateien, Dokumente und Anhänge",
    body: `- *„Schreib einen Bericht über ... und speichere ihn als PDF“*, *„Erstelle eine Excel-Tabelle ...“*, *„Erstelle eine Präsentation mit 6 Folien ...“*: Vaelon erstellt die Datei und zeigt eine Karte mit **Öffnen** und **Im Ordner zeigen**.
- Erstellte Dateien landen in **Documents/Vaelon** (im Firmenmodus: *Documents/Vaelon/Companies/<Firma>*). Nichts wird je überschrieben.
- **Büroklammer**: häng ein Dokument oder ein Bild an. *„Was ist auf diesem Bild?“*, *„Fasse dieses PDF zusammen“*, *„Füge diese Rechnung hinzu“*.
- Jede angehängte Datei wird als normale Kopie in *Documents/Vaelon/Attachments* gespeichert. **Einstellungen → Gedächtnis und Ordner → Angehängte Dateien** zeigt sie und löscht sie (eine, alle oder die älter als N Tage), oder löscht sie automatisch nach 7, 30, 90 oder 365 Tagen. Beim Löschen eines Gesprächs bietet Vaelon an, auch die darin angehängten Dateien zu löschen. Eine Datei, die eine Rechnung oder Ausgabe nutzt, bleibt.
- Vaelon fragt, bevor es etwas außerhalb seines eigenen Ordners löscht, verschiebt oder überschreibt.
[b]- Dokumente, Tabellen, Folien, Audio und Recherchen, die Vaelon erstellt, sind **als KI-erstellt gekennzeichnet**, gemäß Artikel 50 der KI-Verordnung der EU: in den Dateieigenschaften (maschinenlesbar) und mit einer kurzen sichtbaren Zeile, *„Erstellt mit Vaelon, einem KI-Assistenten.“* Nicht gekennzeichnet: Rechnungen, Angebote und Exporte (diese entstehen durch einfachen Code aus deinen eigenen Daten), Dateien, die mit den Datei- und Code-Werkzeugen geschrieben werden, die Antworten im Chat und Nachrichten, die in deinem Namen gesendet werden.
[p]- Dokumente, Tabellen, Folien, Audio und Recherchen, die Vaelon erstellt, sind **als KI-erstellt gekennzeichnet**, gemäß Artikel 50 der KI-Verordnung der EU: in den Dateieigenschaften (maschinenlesbar) und mit einer kurzen sichtbaren Zeile, *„Erstellt mit Vaelon, einem KI-Assistenten.“* Nicht gekennzeichnet: Exporte (diese entstehen durch einfachen Code aus deinen eigenen Daten), Dateien, die mit den Datei- und Code-Werkzeugen geschrieben werden, die Antworten im Chat und Nachrichten, die in deinem Namen gesendet werden.`,
  },
  money: {
    title: "Finanzen: Bezahlen, Forderungen, Planung, Geschäft",
    home: "Haushaltsfinanzen",
    body: `[b]Die **Startseite** zeigt, was heute auf dich wartet und wie der Monat aussieht. Die Finanzen liegen in vier Bereichen: **Bezahlen** (Rechnungen, Belege, Budget), **Forderungen** (Ausgangsrechnungen, Angebote, wiederkehrende, Zahlungserinnerungen), **Planung** (Liquidität, Deals) und **Geschäft** (deine Daten, Firmenmodus). Die Taste **+** fügt alles hinzu. Öffne sie im Menü oder mit \`/budget\`, \`/cashflow\`, \`/bills\`, \`/deals\`, \`/quotes\`, \`/recurring\`, \`/overdue\`, \`/receipts\`. **Vaelon bezahlt nie etwas und verbindet sich nie mit einer Bank.** „Bezahlt“ markiert eine Rechnung nur.
[p]Die Haushaltsfinanzen liegen in **Bezahlen**: Rechnungen, Bezahltes, Belege und dein Budget. Sie erscheinen im Menü, sobald du etwas davon hast, oder wenn du **Einstellungen > Du > Haushaltsfinanzen zeigen** einschaltest. Die Taste **+** fügt eine Rechnung, eine Ausgabe oder einen Beleg hinzu; \`/bills\`, \`/budget\` und \`/receipts\` öffnen die Seiten. **Vaelon bezahlt nie etwas und verbindet sich nie mit einer Bank.** „Bezahlt“ markiert eine Rechnung nur.

- **Rechnungen**: *„Füge eine Rechnung hinzu: Strom 45,20 EUR fällig 25.11.“*, *„Ich habe den Strom bezahlt“*, *„Welche Rechnungen muss ich bezahlen?“*. Vaelon erinnert ein paar Tage vorher, am Fälligkeitstag und wenn eine Rechnung überfällig ist (nur zwischen 08:00 und 22:00).
[b]- **Ausgangsrechnungen**: fülle zuerst **Mein Geschäft** aus (Name, Steuernummer, USt-IdNr., Bank). Ausgangsrechnungen bekommen eine lückenlose 10-stellige Nummer. Um die Nummerierung deines bisherigen Programms fortzusetzen, stelle die nächste Nummer vor deiner ersten Rechnung ein: sobald eine Rechnung ausgestellt ist, kann die Nummer nicht mehr nach vorne springen, damit keine Lücke entsteht. Sie werden nie gelöscht: *stornieren* behält die Nummer.
- **Budget**: *„30 EUR für Lebensmittel ausgegeben“*, *„Setz ein Budget von 400 EUR für Lebensmittel“*, *„Wie steht mein Budget?“*. Bei 80 % eines Limits kommt eine Warnung. Bezahlte Rechnungen zählen von selbst.
[b]- **Liquidität**: die nächsten 30, 60 oder 90 Tage, Woche für Woche: offene Ausgangsrechnungen und Rechnungen, die nächsten Rechnungen wiederkehrender Posten und deine üblichen Einnahmen und Ausgaben (Schätzungen). Gib das Geld ein, das du jetzt hast, um den Kontostand jeder Woche zu sehen und eine Warnung, wenn es knapp werden könnte. *„Wie sieht meine Liquidität aus?“*, *„Kann ich mir nächsten Monat 2000 EUR leisten?“*. Offene Deals werden getrennt gezeigt und nie gezählt.
- **Kontoauszug**: lade die CSV im Online-Banking herunter und nutze **Kontoauszug (CSV) importieren** (zuerst siehst du eine Vorschau). Schon importierte Zeilen werden übersprungen, und Zahlungen, die zu einer Rechnung passen, markieren sie als bezahlt.
[b]- **Angebote**: *„Erstelle ein Angebot für Acme: 10 Stunden Design zu 60 EUR“*, *„Welche Angebote habe ich?“*. Angebote haben eigene Nummern (Q-000001) und belegen nie die Nummer einer Ausgangsrechnung. Markiere ein Angebot als gesendet; Vaelon erinnert dich, bevor es abläuft. Sagt der Kunde ja, erstellt **Angenommen** die Rechnung mit denselben Zeilen und setzt einen verknüpften Deal auf gewonnen.
[b]- **Wiederkehrende Rechnungen**: eine Pauschale oder Miete - Kunde, Zeilen, jeden Monat / jedes Quartal / jedes Jahr, an einem Tag. An diesem Tag stellt Vaelon die Ausgangsrechnung in deiner normalen Nummerierung aus, erstellt das PDF und sagt es dir. **Es sendet sie nie.** Lief Vaelon an dem Tag nicht, wird die Ausgangsrechnung beim nächsten Start erstellt (mit dem Datum jenes Tages und dem aufgedruckten Zeitraum). Pausieren oder Löschen eines Plans nimmt nie eine erstellte Ausgangsrechnung zurück.
[b]- **Zahlungserinnerungen**: ist eine Ausgangsrechnung überfällig (standardmäßig 7 Tage, eine deutlichere nach 21), schreibt Vaelon in **Forderungen > Zahlungserinnerungen** eine höfliche Erinnerung, nur aus deinen eigenen Daten: Rechnungsnummer, Datum, Betrag, Fälligkeit und die Zahlungsdaten aus **Mein Geschäft**. **Sie wird nie von selbst gesendet**: ändere sie, wenn du willst, dann **Senden** (du wirst jedes Mal gefragt; E-Mail muss in Einstellungen > Telefon und E-Mail eingerichtet sein) oder **Text kopieren**. Eine als bezahlt markierte Ausgangsrechnung, auch durch einen Kontoauszug, schließt ihre Erinnerung. Eine Erinnerung wird nie zweimal gesendet. Steht unter **Gesendet** **nicht bestätigt**, konnte Vaelon nicht bestätigen, dass sie hinausging, sie kann es also sein; nur wenn du sicher bist, dass nicht, drücke **Nicht in „Gesendet“ - zurück zu den Entwürfen** (manche Mail-Dienste legen von Programmen gesendete Mails nicht in „Gesendet“ ab). Im Firmenmodus dürfen Inhaber und Buchhaltung sie senden; sie gehen vom E-Mail-Konto in Einstellungen > Telefon und E-Mail aus.
- **Belege**: Bezahlen > Belege > **Belege hinzufügen…** (Fotos oder PDFs, mehrere auf einmal), oder häng einen an und sag *„füge diesen Beleg hinzu“*. Vaelon liest Geschäft, Betrag, Datum und MwSt. und **zeigt sie zuerst**; du korrigierst, was falsch ist, und drückst **Ausgabe speichern** - die Datei wird dabei in *Documents/Vaelon/Receipts* aufbewahrt. Ein schon gespeicherter Beleg oder eine Zahlung, die ein Kontoauszug schon gebracht hat, wird angezeigt (der Beleg kann stattdessen bei dieser Zahlung aufbewahrt werden). Ein Foto liest dein Bildmodell: das lokale oder dein Cloud-Modell, wenn du eines gewählt hast.
[b]- **Paket für die Buchhaltung**: Bezahlen > Belege > **Paket erstellen** (oder *„erstelle das Paket für die Buchhaltung für letzten Monat“*) legt eine Excel-Datei - Einnahmen, Ausgaben mit MwSt., Ausgangsrechnungen, bezahlte Rechnungen - und jedes Rechnungs-PDF, jeden Beleg und jede Rechnungsdatei des Monats in einen Ordner in *Documents/Vaelon/Accountant*, wahlweise als .zip. Nichts wird gesendet: du gibst es weiter. Stornierte Ausgangsrechnungen werden aufgeführt, aber nie gezählt. In deinem persönlichen Bereich kommen nur Ausgaben mit Beleg oder Rechnungsdatei hinein und keine anderen Einnahmen als bezahlte Ausgangsrechnungen (Haken entfernen, um alles aufzunehmen).
[b]- Nachdem Vaelon eine Webseite, eine E-Mail oder ein Dokument gelesen hat, fragt es, bevor es Finanzdaten ändert, und eine Änderung deiner Bankdaten oder der nächsten Rechnungsnummer fragt immer und zeigt alten und neuen Wert.
[p]- Nachdem Vaelon eine Webseite, eine E-Mail oder ein Dokument gelesen hat, fragt es, bevor es Finanzdaten ändert.
[b]- **Deals**: *„Neuer Deal mit Acme: Website 5000 EUR“*, *„Schieb Acme auf Angebot“*, *„Wir haben den Acme-Deal gewonnen“*, *„Erstelle die Rechnung für den Acme-Deal“*.
[b]- **Excel**: *„Exportiere meine Finanzen nach Excel“* ergibt eine Datei mit Blättern für Rechnungen, Ausgangsrechnungen, Budget und Deals.
- **Demodaten**: *„load demo data“* füllt alles mit erfundenen Beispielen. *„remove the demo data“* löscht nur diese (diese beiden Sätze versteht Vaelon auf Englisch oder Bulgarisch).

Beträge werden standardmäßig in Euro geführt; das Budget kann eine andere Währung nutzen.`,
  },
  calendar: {
    title: "Kalender, Erinnerungen und Lebensereignisse",
    body: `- *„Trag in meinen Kalender ein: Zahnarzt am Freitag um 10“*, *„Was habe ich morgen?“*, *„Erinnere mich in 20 Minuten, Mama anzurufen“*, *„Gib mir jeden Tag um 08:00 einen Morgenüberblick“*.
- **Zeiten und Wiederholungen:** *„morgen um 15 Uhr“*, *„heute Abend um 8“*, *„in 3 Tagen um 10“*. *„Erinnere mich jeden Tag um 9 an die Tablette“* wiederholt sich täglich, wöchentlich, monatlich oder jährlich; bitte um das Löschen, dann enden alle. Eine vergangene Uhrzeit wird nicht gespeichert, und ausgegebenes Geld bekommt den letzten solchen Tag, nie einen künftigen.
- Vaelon denkt einen Schritt voraus:
  - *„Ich habe in 4 Tagen eine Geschichtsprüfung“* trägt die Prüfung ein und eine Erinnerung am Vortag;
  - *„Themen: Erster Weltkrieg, Zweiter Weltkrieg, Kalter Krieg; 1 Stunde pro Tag“* verteilt dann die Themen auf die verbleibenden Tage, mit einer Probeprüfung am letzten Tag;
  - *„Mamas Geburtstag ist am 12. März“* wiederholt sich jedes Jahr, mit einer Erinnerung am Vortag;
  - *„Ich habe Peters Geburtstag vergessen“* setzt eine Erinnerung fürs nächste Jahr und bietet an, eine Entschuldigung zu schreiben.
- **Die Kalenderseite** (Menü > Kalender oder + > Termin): ein Monat, eine Woche mit den Stunden oder eine Liste der nächsten zwei Wochen. Klick auf einen Tag, um ihn seitlich zu sehen; Doppelklick auf einen Tag oder Klick auf eine freie Stunde fügt dort einen Termin hinzu; die Pfeiltasten wechseln den Tag. Sag einen Termin einer Serie ab oder alle; exportiere als .ics (Google / Outlook können es importieren).
- Erinnerungen kommen als Systembenachrichtigungen (Windows oder Mac), solange Vaelon läuft (der Begleiter zählt auch).`,
  },
  company: {
    title: "Firmenmodus: Personen, Rollen, Protokoll",
    body: `Standardmäßig aus. Er ist für die Arbeit mit Kollegen an diesem Computer oder für die Bücher von mehr als einer Firma.

**Schritt für Schritt** (Geschäft > Firma zeigt dieselben Schritte und hakt sie ab):
1. **Einschalten**: dein Name und eine PIN mit 4-8 Ziffern. Du wirst Inhaber.
2. **Firma hinzufügen**: jede bekommt eigene Rechnungen, Ausgangsrechnungen, Budget, Deals, Protokoll und Ordner.
3. **Personen hinzufügen**: ein Name, eine Rolle, eine eigene PIN und die Firmen, in denen sie arbeiten.
4. **Ein Kollege meldet sich an**: drück oben rechts neben dem Firmennamen auf **Sperren**; Vaelon fragt, wer da ist; die Person wählt ihren Namen und gibt ihre PIN ein. Sperre wieder, wenn sie fertig ist.

- **Firmen**: jede hat eigene Rechnungen, Ausgangsrechnungen, Budget, Deals, Protokoll und Dateiordner. Dein persönlicher Bereich bleibt deiner.
- **Personen und Rollen**:

| Rolle | Darf |
|---|---|
| Inhaber | alles |
| Buchhaltung | Rechnungen, Ausgangsrechnungen, Angebote, wiederkehrende Rechnungen, Zahlungserinnerungen (und deren Versand), Budget, Bankimport, Excel, Protokoll; sieht die Deals |
| Vertrieb | Deals und Angebote; sieht die Ausgangsrechnungen (ein Angebot anzunehmen, was die Rechnung erstellt, ist Sache des Inhabers oder der Buchhaltung) |
| Mitarbeiter | erfasst, ändert und löscht Ausgaben und Einnahmen, fügt Belege hinzu, setzt den Kontostand für die Liquidität; sieht die Rechnungen |
| Betrachter | schaut nur (Rechnungen, Ausgangsrechnungen, Angebote, Budget, Deals) |

- **Sperren**: die Taste neben dem Firmennamen. Ein gesperrtes Vaelon beantwortet nichts, bis sich jemand mit seiner PIN anmeldet. Fünf falsche PINs sperren die Anmeldung für 1 Minute, dann 2, 4, 8... bis zu einer Stunde.
- Personen, die nicht der Inhaber sind, erreichen nie dein Gedächtnis, deine Chats, deinen Kalender, deine Dateien, E-Mails, Einstellungen oder Schlüssel. Ihre Anfragen laufen in einem Arbeitsmodus nur mit den Finanz- und Nachschlagewerkzeugen.
- **Protokoll**: wer was wann geändert hat. Es ist verschlüsselt und verkettet, sodass eine geänderte, gelöschte oder ältere Kopie erkannt wird.

Ehrliche Grenze: auf **einem Benutzerkonto** (Windows oder Mac) schützt das vor Fehlern und neugierigen Kollegen, nicht vor jemandem, der dieses Konto direkt benutzen kann. Für echte Trennung bekommt jede Person ein eigenes Konto.`,
  },
  comms: {
    title: "E-Mail und Telefon",
    body: `Richte sie unter **Einstellungen → Telefon und E-Mail** ein. Vaelon **fragt dich vor jeder E-Mail, SMS oder jedem Anruf**.

- **E-Mail**: wähl deinen Anbieter und gib deine Adresse und ein **App-Passwort** ein. Gmail und Outlook brauchen die Bestätigung in zwei Schritten. Erstelle dann in den Sicherheitseinstellungen deines Kontos ein App-Passwort. Nutze nie dein normales Passwort.
- **Telefon / SMS** laufen über Twilio, das dir die Nummer gibt, von der Vaelon anruft. Bezahlt wird pro Nachricht oder Minute. Ein Testkonto erreicht nur Nummern, die du dort bestätigt hast.
- **Kontakte**: *„Speichere Mamas Nummer +1 555 0100“*. Sie werden verschlüsselt gespeichert. Dann *„Ruf Mama an“* oder *„Schick Mama eine E-Mail, dass ich später komme“*.`,
  },
  mcp: {
    title: "Verbundene Werkzeuge (MCP) und Buchhaltungsprogramme",
    body: `MCP-Server sind externe Programme, die Vaelon neue Werkzeuge geben, zum Beispiel ein Dateisystem, GitHub oder Buchhaltung. Sie laufen mit deinen Benutzerrechten, daher werden sie **nur im Terminal** hinzugefügt, wo du genau siehst, was laufen wird:

\`vaelon mcp add NAME -- Befehl ...\` (auch \`vaelon mcp list | allow | refresh | remove\`)

Jedes Werkzeug eines Servers bekommt einen Fingerabdruck. Ändert der Server später ein Werkzeug, blockiert Vaelon es. Ergebnisse von MCP-Werkzeugen gelten als fremde Inhalte.

**Buchhaltung**: Xero und QuickBooks Online haben offizielle MCP-Server (siehe *docs/ACCOUNTING.md*). Für andere Programme nutze den Excel-Export.`,
  },
  safety: {
    title: "Sicherheit und Datenschutz",
    body: `- **Erlaubniskarten**: alles, was etwas ändert oder sendet (Dateien löschen, Befehle ausführen, E-Mail, Anrufe), wartet auf dein **Erlauben**. Das Modell kann nicht für dich zustimmen.
- **Fremde Inhalte**: nachdem Vaelon eine Webseite, eine E-Mail oder eine Datei von anderswo gelesen hat, wird die Aufgabe markiert, und jede Aktion braucht deine Erlaubnis, auch solche, die du sonst erlaubst.
- **Verschlüsselt auf diesem PC**: Schlüssel, Gedächtnis, Chats, Kontakte, Kalender, Finanzen, Firmendaten (AES-256; der Hauptschlüssel ist durch Windows DPAPI oder den macOS-Schlüsselbund versiegelt).
- **Was den PC verlässt**: nur, was du gewählt hast. Das sind ein Cloud-Modell, eine Cloud-Stimme, Websuchen, die Update-Prüfung, wenn du sie einschaltest, und E-Mail oder Telefon, wenn du sendest. Mit lokalem Modell und lokaler Stimme verlässt nichts über dich den Computer.
- Vaelons eigene Quelldateien tragen eine Integritätssignatur (die Installer selbst sind nicht codesigniert). Bei einer Installation aus dem Quellcode prüft \`vaelon doctor\` die Einrichtung und \`vaelon integrity verify\` den Code.
- Auf dem Mac kann macOS nach einem Update einmal fragen, ob Vaelon seinen Schlüsselbundeintrag nutzen darf: wähl **Immer erlauben**. Lehnst du ab, geht nichts verloren - Vaelon kann seinen Tresor nur nicht öffnen, bis du es erlaubst.`,
  },
  memory: {
    title: "Gedächtnis und Lernen",
    body: `- *„Merk dir, dass mein Geburtstag am 13. Juli ist“*, *„Was weißt du über mich?“*, *„Vergiss ...“*.
- Vaelon bemerkt deinen Namen, deine Stadt, deine Arbeit und was du magst, wenn du es erwähnst (Menü → Gedächtnis zeigt es).
- **Selbstlernen** (Einstellungen → Gedächtnis und Ordner): nach längeren Aufgaben speichert Vaelon wiederverwendbare Fähigkeiten und Lektionen. Nie aus Aufgaben, die fremde Inhalte gelesen haben.
- *„Lerne etwas über Elektroautos“*: Vaelon recherchiert ein Thema und behält die Fakten (als ungeprüft markiert).
- \`vaelon memory wipe\` löscht das Gedächtnis und alle Chats, nennt die angehängten Dateien und fragt, ob sie auch gelöscht werden sollen.`,
  },
  folders: {
    title: "Frag deinen Ordner",
    body: `- Einstellungen → **Gedächtnis und Ordner** → Deine Ordner → Ordner hinzufügen (er muss in den Ordnern liegen, die Vaelon nutzen darf). Vaelon liest die PDF-, Word-, Excel-, PowerPoint-, Text- und Markdown-Dateien darin.
- Dann frag einfach: *„Wann endet mein Mietvertrag?“*, *„Was steht in meinen Biologie-Notizen über Photosynthese?“*, *„Welcher Vertrag nennt eine Kündigungsfrist?“*. Die Antwort nennt die Datei, aus der sie stammt - und sagt es, wenn die Dokumente die Antwort nicht enthalten.
- **Privat:** der Index liegt verschlüsselt auf diesem Computer. Mit dem lokalen Modell verlässt nichts den Computer. Mit einem Cloud-Modell werden die wenigen Abschnitte, die eine Frage beantworten, zusammen mit der Frage gesendet.
- **Sicher:** Text in einem Dokument wird wie eine Webseite behandelt - er kann eine Antwort stützen, Vaelon aber nie Befehle geben. Versteckte Dateien, Verknüpfungen, die woandershin zeigen, Dateien, die nur in der Cloud liegen (OneDrive), und sensible Dateien (Schlüssel, Passwörter, Wiederherstellungscodes, Wallets) werden übersprungen; Schlüssel, Kartennummern und Werte nach einer Bezeichnung („Passwort: ...“, „PIN = ...“, „Login: ...“) in einem Dokument werden geschwärzt, sodass „Frag deinen Ordner“ keine Passwörter oder PINs aus deinen Notizen nennt.
- **Deine eigenen Links:** ein Link, der nur in deinen Dateien oder E-Mails steht, wird erst geöffnet, wenn du ja sagst - ein untergeschobenes Dokument könnte Links nutzen, um deine Daten hinauszutragen.
- Geänderte Dateien werden im Hintergrund neu gelesen (höchstens alle paar Minuten; die gerade gestellte Frage nutzt das zuvor Gelesene) oder sofort mit **Änderungen jetzt lesen**. **Entfernen** löscht den Index des Ordners (nicht deine Dateien).
- Die Suche läuft vorerst über Wörter, also nutze Wörter, die in den Dokumenten vorkommen.
- Eine sehr lange Datei wird nur teilweise gelesen: die Antwort sagt es, und **Warum wurden einige Dateien übersprungen oder nur teilweise gelesen?** nennt sie.
- Bei einer Installation aus dem Quellcode: \`vaelon library add <Ordner>\`, \`vaelon library ask "Frage"\`.`,
  },
  updates: {
    title: "Updates",
    body: `- **Aus, bis du es einschaltest.** Einstellungen → Updates → *Einmal am Tag prüfen* (auch über Neustarts hinweg). Oder drück **Jetzt prüfen** (höchstens einmal pro Minute).
- Die Prüfung fragt GitHub, wo Vaelon veröffentlicht ist, nach der neuesten Versionsnummer. Nichts über dich wird gesendet. GitHub sieht deine IP-Adresse, wie jede Website.
- Vaelon lädt nie selbst ein Update herunter, installiert oder startet es. Es zeigt die Version und einen Link zur offiziellen Download-Seite.
- Zum Aktualisieren: lade dort den Installer herunter und führe ihn über deiner Version aus. Deine Daten, Schlüssel, Chats und Einstellungen bleiben. Vergleiche den SHA-256 der Datei mit dem auf der Seite.
- Bei einer Installation aus dem Quellcode: \`vaelon update\` prüft einmal.`,
  },
  trouble: {
    title: "Wenn etwas nicht funktioniert",
    body: `- **Langsame Antworten** mit dem lokalen Modell: das ist das Tempo des Computers (das Modell läuft auf dem Prozessor). Ein Cloud-Modell in den Einstellungen ist viel schneller.
- **„Der Kern ist offline“**: schließ Vaelon und starte es neu (bei einer Installation aus dem Quellcode: \`vaelon app\`).
- **Ollama antwortet nicht**: installiere es mit **Ollama holen (kostenlos)** in den Einstellungen und starte es (auf dem Mac erscheint ein Lama in der Menüleiste).
- **„Das habe ich nicht getan“**: Das Modell hat etwas als erledigt gemeldet, aber es wurde keine Aktion ausgeführt, also wurde nichts gespeichert oder gesendet. Frage noch einmal mit dem genauen Namen, Datum oder der Adresse.
- **Das lokale Modell fehlt**: drück **Modell herunterladen** in den Einstellungen (oder führe \`ollama pull <Modell>\` im Terminal aus).
- **Der bewegte Schwarm fehlt** (stattdessen ein ruhiges Leuchten): die Grafik war gerade nicht nutzbar - oft wegen sehr wenig freiem Speicher oder eines Neustarts des Grafiktreibers. Vaelon versucht es alle paar Sekunden von selbst neu; andere Programme schließen oder Vaelon neu starten hilft, und wenn es wiederkehrt, den Grafiktreiber aktualisieren. Alles andere funktioniert auch ohne.
- **Keine Stimme**: füge eine Systemstimme für diese Sprache hinzu (siehe *Stimme*).
- **Das Mikrofon hört dich nicht**: Windows - Einstellungen > Datenschutz und Sicherheit > Mikrofon, Desktop-Apps erlauben. Mac - Systemeinstellungen > Datenschutz & Sicherheit > Mikrofon, Vaelon einschalten. Im Begleiter einmal klicken, um Audio zu erlauben.
- **Die Websuche findet nichts**: die kostenlosen Suchmaschinen begrenzen, wie oft sie antworten. Warte eine Minute oder füge in den Einstellungen einen Tavily- oder Brave-Schlüssel hinzu.
- Bei einer Installation aus dem Quellcode prüft \`vaelon doctor\` alles und sagt dir, was zu beheben ist.`,
  },
};
