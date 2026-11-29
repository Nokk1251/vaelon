"""Receipts into expenses and the monthly pack for the accountant (issue #45): the fields read from made-up receipts
(text, PDF, a photo through a stand-in vision model), nothing saved before the user's check, the file kept with the
expense, duplicates (the same file, the same receipt, a payment from a bank statement - both orders), the pack's
workbook and files, roles, the tools and the app's API. Offline; every name, amount and date is made up."""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

os.environ["VAELON_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from vaelon import bankcsv, bills as B, budget as BU, company, config, intents, journal, receipts as RX, reminders, server  # noqa: E402
from vaelon.config import Config  # noqa: E402
from vaelon.security import undo  # noqa: E402
from vaelon.tools import perception, registry  # noqa: E402

registry.load_builtin()
reminders.notify = lambda *a, **k: {}
reminders.watch = lambda *a, **k: None  # the API test starts a server: no reminder thread beside the tests
opened = []
_real_open = server.open_created
server.open_created = lambda cfg, path, reveal=False, launch=None: _real_open(  # every check, never a window
    cfg, path, reveal, launch=lambda p, r: opened.append(str(p)))
OUT = Path(tempfile.mkdtemp())
CFG = Config(allowed_roots=[str(OUT)], output_dir=str(OUT))
TODAY = date.today()
D1 = TODAY - timedelta(days=2)


def fresh():
    for name in (B.FILE, BU.FILE, company.FILE, journal.FILE):
        (config.HOME / name).unlink(missing_ok=True)
    shutil.rmtree(config.HOME / "workspaces", ignore_errors=True)
    for sub in ("Receipts", "Accountant", "Attachments", "in"):
        shutil.rmtree(OUT / sub, ignore_errors=True)
    company._session.update({"user": None, "workspace": company.PERSONAL})
    company._fails.clear()
    company.system(False)
    undo._stack.clear()


def receipt_txt(name="shop.txt", shop="FRESH MARKET TEST LTD", total="3.40", on=None, vat="0.57") -> Path:
    on = on or D1
    p = OUT / "in" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((f"{shop}\nMain Street 5, Testville\nReceipt No. 004512\n{on:%d.%m.%Y} 14:32\nBread 1.20\n"
                   f"Milk 2 x 1.10 2.20\nSUBTOTAL {total}\nVAT 20% {vat}\nTOTAL EUR {total}\nCard {total}\nThank you\n").encode())
    return p


def receipt_pdf(name="hardware.pdf") -> Path:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    for line in ("Hardware Test Shop", f"Date: {D1.isoformat()}", "1,250.00 EUR Drill", "Grand total 1,250.00 EUR",
                 "VAT 208.33 EUR"):
        pdf.cell(0, 8, line, new_x="LMARGIN", new_y="NEXT")
    p = OUT / "in" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(p))
    return p


def ctx(approve=True, said=None):
    c = registry.Ctx(CFG, approver=lambda r: (said.append(r.summary) if said is not None else None) or approve)
    c.extra["lang"] = "en"
    return c


class Reading(unittest.TestCase):
    def test_the_fields_of_made_up_receipts(self):
        f = RX.scan(receipt_txt().read_text(), TODAY)
        self.assertEqual((f["shop"], f["amount"], f["currency"], f["date"], f["vat"], f["number"]),
                         ("FRESH MARKET TEST LTD", 340, "EUR", D1, 57, "004512"))
        f = RX.scan("ТЕСТ МАРКЕТ ЕООД\nОБЩА СУМА 12.50 лв.\nДДС Б = 20.00% 2.08\n" + f"{D1:%d.%m.%Y} 18:05:11", TODAY)
        self.assertEqual((f["amount"], f["currency"], f["vat"], f["date"]), (639, "EUR", 106, D1))  # leva -> euro, VAT too
        f = RX.scan("Hardware Test Shop\n1,250.00 EUR Drill\nGrand total 1,250.00 EUR\nVAT 208.33 EUR", TODAY)
        self.assertEqual((f["amount"], f["vat"]), (125000, 20833))  # "1,250.00" is one amount; the VAT is never the total
        f = RX.scan("Bistro Test\nPasta 12,50 EUR\nVAT 2,08 EUR", TODAY)
        self.assertEqual(f["amount"], 1250)  # no total label: the largest amount, never the VAT line
        f = RX.scan(f"Shop Test\nTOTAL 5.00 EUR\n{TODAY + timedelta(days=30):%d.%m.%Y}", TODAY)
        self.assertIsNone(f["date"])  # a date in the future is not the purchase date
        f = RX.scan("A photo of a cat", TODAY)
        self.assertIsNone(f["amount"])

    def test_a_pdf_and_a_photo(self):
        fresh()
        r = RX.preview(ctx(), receipt_pdf())
        self.assertEqual((r["fields"]["amount"], r["fields"]["vat"], r["fields"]["date"]), (125000, 20833, D1.isoformat()))
        photo = OUT / "in" / "photo.png"
        from PIL import Image

        Image.new("RGB", (40, 40), "white").save(photo)
        real = perception._vision
        perception._vision = lambda c, png, q: "Coffee Corner Test\nDate: " + D1.isoformat() + "\nTotal: 4.30 EUR\nincl. VAT 0.72"
        try:
            r = RX.preview(ctx(), photo)
        finally:
            perception._vision = real
        self.assertEqual((r["fields"]["shop"], r["fields"]["amount"], r["fields"]["vat"]), ("Coffee Corner Test", 430, 72))
        self.assertEqual(BU.load()["entries"], [])  # reading saves nothing
        bad = OUT / "in" / "x.exe"
        bad.write_bytes(b"MZ")
        with self.assertRaisesRegex(ValueError, "photo"):
            RX.preview(ctx(), bad)


class Saving(unittest.TestCase):
    def setUp(self):
        fresh()

    def test_saved_after_the_check_with_the_file_kept(self):
        src = receipt_txt()
        e = RX.save(CFG, src, {"amount": "3.40", "currency": "EUR", "date": D1.isoformat(), "shop": "Fresh Market Test",
                               "vat": "0.57", "category": "groceries"})
        self.assertEqual((e["amount"], e["vat"], e["category"], e["date"], e["shop"]), (340, 57, "groceries", D1.isoformat(),
                                                                                       "Fresh Market Test"))
        kept = Path(e["file"])
        self.assertTrue(kept.is_file() and kept.parent.name == f"{D1:%Y-%m}" and kept.parent.parent.name == "Receipts")
        self.assertTrue(src.exists())  # a file outside the app's attachments is copied, never moved
        with self.assertRaisesRegex(ValueError, "already saved"):
            RX.save(CFG, src, {"amount": "3.40", "date": D1.isoformat()})
        r = RX.preview(ctx(), src)
        self.assertEqual([d["why"] for d in r["duplicates"]], ["same_file"])
        again = receipt_txt("photo-of-same.txt")
        (OUT / "in" / "photo-of-same.txt").write_bytes(again.read_bytes() + b" ")  # the same receipt, another file
        r = RX.preview(ctx(), OUT / "in" / "photo-of-same.txt")
        self.assertEqual([d["why"] for d in r["duplicates"]], ["same_receipt"])

    def test_an_attached_copy_is_moved_not_kept_twice(self):
        up = server.save_upload(CFG, "receipt.txt", receipt_txt().read_bytes())
        e = RX.save(CFG, Path(up["path"]), {"amount": "3.40", "date": D1.isoformat()})
        self.assertFalse(Path(up["path"]).exists())
        self.assertTrue(Path(e["file"]).is_file())

    def test_what_is_checked_before_saving(self):
        src = receipt_txt()
        for fields, msg in (({"amount": "0"}, "above zero"), ({"amount": "5", "vat": "5"}, "VAT"),
                            ({"amount": "5", "date": (TODAY + timedelta(days=5)).isoformat()}, "future"),
                            ({"amount": "5", "currency": "XYZ"}, "currency")):
            with self.assertRaisesRegex(ValueError, msg):
                RX.save(CFG, src, fields)
        e = RX.save(CFG, src, {"amount": "19.56", "currency": "BGN", "vat": "3.26", "date": D1.isoformat()})
        self.assertEqual((e["amount"], e["currency"], e["vat"]), (1000, "EUR", 167))  # leva -> euro
        self.assertEqual(list((OUT / "Receipts").rglob("*.txt")).__len__(), 1)  # the failed tries left no file

    def test_a_payment_from_the_bank_both_ways(self):
        csv = ("Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance\n"
               f"CARD_PAYMENT,Current,{D1} 10:00:00,{D1} 10:01:00,FRESH MARKET,-3.40,0.00,EUR,COMPLETED,100.00\n")
        stmt = OUT / "bank.csv"
        stmt.write_bytes(csv.encode())
        bankcsv.import_file(stmt, apply=True, bg=False)
        r = RX.preview(ctx(), receipt_txt())
        bank = [d for d in r["duplicates"] if d["why"] == "bank"]
        self.assertEqual(len(bank), 1)
        self.assertTrue(bank[0]["link"])
        e = RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat(), "vat": "0.57"}, link=bank[0]["id"])
        self.assertEqual(len(BU.load()["entries"]), 1)  # kept with the bank's expense, not a second one
        self.assertTrue(e["file"] and e["ref"] and e["vat"] == 57)
        fresh()  # the other order: the receipt first, the statement later
        RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test"})
        s, text = bankcsv.import_file(stmt, apply=True, bg=False)
        self.assertEqual((s["added"], len(s["receipts"])), (0, 1))
        self.assertIn("already saved from a receipt", text)
        entries = BU.load()["entries"]
        self.assertEqual(len(entries), 1)
        self.assertTrue(entries[0]["ref"] and entries[0]["file"])
        self.assertEqual(bankcsv.import_file(stmt, apply=True, bg=False)[0]["skipped"], 1)  # the same statement again


class Tools(unittest.TestCase):
    def setUp(self):
        fresh()

    def test_read_shows_then_add_asks_with_what_will_be_saved(self):
        src = receipt_txt()
        c = ctx(approve=False, said=(said := []))
        out = registry.execute(c, "receipt_read", {"path": str(src)})
        self.assertIn("3.40 EUR", out)
        self.assertIn("Nothing was saved", out)
        self.assertTrue(c.tainted)  # a receipt is outside content
        self.assertEqual(BU.load()["entries"], [])
        out = registry.execute(c, "receipt_add", {"path": str(src), "amount": "3.40", "date": D1.isoformat(),
                                                  "shop": "Fresh Market Test", "vat": "0.57"})
        self.assertIn("DENIED", out)  # after outside content saving asks, and the card says exactly what
        self.assertIn("amount: 3.40", said[0])
        self.assertIn("shop: Fresh Market Test", said[0])
        self.assertEqual(BU.load()["entries"], [])
        c.approver = lambda r: True
        self.assertIn("saved:", registry.execute(c, "receipt_add", {"path": str(src), "amount": "3.40", "date": D1.isoformat()}))
        undo.undo()
        self.assertEqual(BU.load()["entries"], [])

    def test_a_folder_and_the_words(self):
        receipt_txt("a.txt")
        receipt_txt("b.txt", shop="Corner Bakery Test", total="2.10", vat="0.35")
        out = registry.execute(ctx(), "receipts_from_folder", {"folder": str(OUT / "in")})
        self.assertIn("Corner Bakery Test", out)
        self.assertIn("2.10 EUR", out)
        self.assertEqual(BU.load()["entries"], [])
        for words in ("add this receipt", "save the receipt", "запиши тази касова бележка"):
            self.assertTrue(intents.RECEIPT_RX.search(words), words)


class Pack(unittest.TestCase):
    def setUp(self):
        fresh()
        B.set_profile(name="Test Studio Ltd", vat_id="XX123", vat_rate="20")

    def month_data(self):
        first = D1.replace(day=1)
        inv = B.new_invoice({"name": "Acme Test", "vat_id": "XX999"}, [{"desc": "Design", "qty": "1", "price": 100000}],
                            lang="en", issued=D1)
        pdf = OUT / "inv.pdf"
        B.invoice_pdf(inv, pdf)
        B.update_invoice(inv["id"], file=str(pdf), status="paid", paid_on=D1.isoformat())
        RX.save(CFG, receipt_txt(), {"amount": "3.40", "vat": "0.57", "date": D1.isoformat(), "shop": "=HYPERLINK(\"x\")"})
        BU.add("income", 5000, "EUR", note="Workshop fee", on=D1)
        bill_file = OUT / "in" / "electricity.pdf"
        shutil.copyfile(receipt_pdf("tmp.pdf"), bill_file)
        b = B.add_bill("Power Test Co", 4520, "EUR", D1, "electricity", file=str(bill_file))
        B.mark_paid(b["id"], D1)
        gone = B.add_bill("Water Test Co", 1000, "EUR", D1, "water", file=str(OUT / "in" / "missing.pdf"))
        B.mark_paid(gone["id"], D1)
        return first

    def test_one_folder_with_the_workbook_and_every_file(self):
        import openpyxl

        first = self.month_data()
        out = RX.pack(CFG, first, make_zip=True, documents_only=False)
        folder = Path(out["folder"])
        self.assertEqual(folder.parent.name, "Accountant")
        self.assertIn(f"{first:%Y-%m} Test Studio Ltd - for the accountant", folder.name)
        files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
        self.assertTrue(any(f.startswith("Invoices/Invoice 0000000001 Acme Test") for f in files), files)
        self.assertTrue(any(f.startswith("Receipts/") for f in files), files)
        self.assertTrue(any(f.startswith("Bills/") and "Power Test Co" in f for f in files), files)
        self.assertIn("Missing files.txt", files)
        self.assertIn("Water Test Co", (folder / "Missing files.txt").read_text("utf-8"))
        wb = openpyxl.load_workbook(out["workbook"])
        self.assertEqual(wb.sheetnames, ["Summary", "Income", "Expenses", "Invoices", "Bills paid", "Bills unpaid"])
        inv_rows = list(wb["Invoices"].values)
        self.assertEqual(inv_rows[1][:2], ("0000000001", D1.isoformat()))
        self.assertEqual((inv_rows[1][4], inv_rows[1][5], inv_rows[1][7], inv_rows[1][8]), ("XX999", 1000.0, 200.0, 1200.0))
        exp = list(wb["Expenses"].values)[1]
        self.assertEqual((exp[3], exp[4]), (3.4, 0.57))
        self.assertEqual(wb["Expenses"].cell(2, 2).data_type, "s")  # a shop name never becomes a formula
        income = [r[2] for r in list(wb["Income"].values)[1:]]
        self.assertEqual(income, ["invoice no. 0000000001", "Workshop fee"])
        with zipfile.ZipFile(out["zip"]) as z:
            self.assertEqual(len([n for n in z.namelist() if not n.endswith("/")]), len(files))
        self.assertIn("Nothing was sent", RX.pack_text(out))

    def test_an_empty_month_and_files_outside_the_folders(self):
        with self.assertRaisesRegex(ValueError, "nothing for"):
            RX.pack(CFG, date(2001, 1, 1))
        secret = Path(tempfile.mkdtemp()) / "private.pdf"
        secret.write_bytes(b"%PDF-1.4 private")
        b = B.add_bill("Elsewhere Test", 1000, "EUR", D1, file=str(secret))
        B.mark_paid(b["id"], D1)
        out = RX.pack(CFG, D1.replace(day=1))
        self.assertFalse(list(Path(out["folder"]).rglob("private.pdf")))  # never copied from outside Vaelon's folders
        self.assertTrue(any("outside" in m for m in out["missing"]))

    def test_the_tool(self):
        self.month_data()
        out = registry.execute(ctx(), "accountant_pack", {"month": f"{D1:%Y-%m}", "zip": "yes"})
        self.assertIn("is ready", out)
        self.assertIn(".zip", out)


class Review(unittest.TestCase):
    """The senior review of the first version: what the reader, the saving and the pack got wrong stays right."""

    def setUp(self):
        fresh()

    def test_totals_vat_dates_and_currency_on_ordinary_receipts(self):
        T = date(2026, 11, 29)
        for text, want in (
                ("ОБЩО С ДДС 12.00 EUR\nДДС 2.00 EUR", (1200, 200)),  # "total incl. VAT" is the total, never the VAT
                ("Total incl. VAT 12.00\nVAT 2.00", (1200, 200)),
                ("the total is 4.30 EUR, with VAT of 0.72 EUR", (430, 72)),
                ("ОБЩА СУМА 12.50 / 24.45 лв.\n15.03.2026", (1250, None)),  # a dual-price receipt: the euro total
                ("ДДС Б 20% 2.00\nДДС Г 9% 0.83\nОБЩО 20.00", (2000, 283)),  # two VAT groups add up
                ("Total VAT 3.84\nVAT A 3.19\nVAT B 0.65\nTotal 30.00 EUR", (3000, 384)),
                ("Total discount 5.00\nTotal 45.00 EUR", (4500, None)),
                ("Total items: 3\nTotal 9.99 EUR", (999, None)),
                ("Total 30.00\nTip 5.00\nTotal paid 35.00 EUR", (3500, None)),
                ("Brot 2,00 EUR\nGegeben BAR 20,00\nRückgeld 18,00", (200, None)),  # cash given is not the total
                ("ОБЩА СУМА 12.50 лв.\nДДС Б = 20.00% 2.08\n27.11.2025 18:05:11", (639, 106))):  # leva -> euro, VAT too
            f = RX.scan(text, T)
            self.assertEqual((f["amount"], f["vat"]), want, text)
        self.assertEqual(RX.scan("Shop\n11/27/2026\nTotal $5.00", T)["date"], date(2026, 11, 27))  # US: month first
        self.assertIsNone(RX.scan("Shop\n11/05/2026\nTotal $5.00", T)["date"])  # could be either: left for the user
        self.assertEqual(RX.scan("**Shop:** Coffee Corner Test\nTotal 4.30 EUR", T)["shop"], "Coffee Corner Test")
        f = RX.scan("АПТЕКА ТЕСТ\nКурс 1 EUR = 1.95583 лв.\nОБЩО 5.00", T)
        self.assertEqual((f["category"], f["currency"], f["amount"]), ("health", "EUR", 500))  # never "education"
        self.assertTrue(RX.scan("REFUND\nTotal 12.30 EUR", T)["refund"])

    def test_a_failed_save_keeps_the_upload(self):
        up = server.save_upload(CFG, "receipt.txt", receipt_txt().read_bytes())
        real = BU.add
        BU.add = lambda *a, **k: (_ for _ in ()).throw(OSError("sharing violation"))
        try:
            with self.assertRaises(OSError):
                RX.save(CFG, Path(up["path"]), {"amount": "3.40", "date": D1.isoformat()})
        finally:
            BU.add = real
        self.assertTrue(Path(up["path"]).exists())  # nothing lost: try again
        self.assertEqual(list((OUT / "Receipts").rglob("*.*")), [])

    def test_a_duplicate_found_at_saving_time_asks_first(self):
        RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test"})
        second = OUT / "in" / "second.txt"
        second.write_bytes(b"Fresh Market Test\nTOTAL 3.40 EUR\n")  # no date read: the preview could not tell
        self.assertEqual(RX.preview(ctx(), second)["duplicates"], [])
        with self.assertRaises(RX.Duplicate) as caught:
            RX.save(CFG, second, {"amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test"})
        self.assertEqual(caught.exception.found[0]["why"], "same_receipt")
        RX.save(CFG, second, {"amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test"}, force=True)
        self.assertEqual(len(BU.load()["entries"]), 2)  # the user said "save anyway"

    def test_a_cash_receipt_never_swallows_another_shops_payment(self):
        RX.save(CFG, receipt_txt(shop="Pharmacy Test", total="10.00", vat="1.67"),
                {"amount": "10.00", "date": D1.isoformat(), "shop": "Pharmacy Test"})
        csv = ("Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance\n"
               f"CARD_PAYMENT,Current,{D1 + timedelta(days=1)} 10:00:00,{D1 + timedelta(days=1)} 10:01:00,CINEMA CITY,-10.00,"
               "0.00,EUR,COMPLETED,90.00\n")
        stmt = OUT / "cinema.csv"
        stmt.write_bytes(csv.encode())
        s, _ = bankcsv.import_file(stmt, apply=True, bg=False)
        self.assertEqual((s["added"], s["receipts"]), (1, []))  # the cinema is its own expense
        self.assertEqual(len(BU.load()["entries"]), 2)

    def test_link_only_to_the_same_amount_undo_and_skip(self):
        e = BU.add("expense", 999, "EUR", "", "OTHER SHOP", D1)
        with self.assertRaisesRegex(ValueError, "not the same amount"):
            RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat()}, link=e["id"])
        before = BU.snapshot()
        saved = RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat()})
        RX.undo_save(CFG, before, saved)
        self.assertFalse(Path(saved["file"]).exists())  # the kept copy goes with the undo
        self.assertEqual(len(BU.load()["entries"]), 1)
        up = server.save_upload(CFG, "skip.txt", b"x")
        self.assertTrue(RX.discard(CFG, Path(up["path"])))
        self.assertFalse(Path(up["path"]).exists())
        self.assertFalse(RX.discard(CFG, receipt_txt()))  # never a file outside the app's attachments
        self.assertTrue(receipt_txt().exists())

    def test_words_that_are_not_about_a_receipt(self):
        for words in ("what does this note say", "какво пише в тази бележка", "read my notes"):
            self.assertIsNone(intents.RECEIPT_RX.search(words), words)
        self.assertEqual(BU.month_of("October 2025"), date(2025, 10, 1))


class PackReview(unittest.TestCase):
    def setUp(self):
        fresh()
        B.set_profile(name="Test Studio Ltd", vat_rate="20")

    def test_a_void_invoice_keeps_its_number_never_its_money(self):
        import openpyxl

        a = B.new_invoice({"name": "Acme Test"}, [{"desc": "A", "qty": "1", "price": 100000}], lang="en", issued=D1)
        b = B.new_invoice({"name": "Beta Test"}, [{"desc": "B", "qty": "1", "price": 50000}], lang="en", issued=D1)
        for inv in (a, b):
            pdf = OUT / f"{inv['number']}.pdf"
            B.invoice_pdf(inv, pdf)
            B.update_invoice(inv["id"], file=str(pdf))
        B.update_invoice(b["id"], status="void")
        out = RX.pack(CFG, D1.replace(day=1), documents_only=False)
        wb = openpyxl.load_workbook(out["workbook"])
        rows = {r[0]: r for r in list(wb["Summary"].values)[7:] if r and r[0]}
        self.assertEqual(rows["Invoices issued (with VAT)"][2], 1200.0)  # only the valid one
        self.assertEqual(rows["VAT on invoices issued"][2], 200.0)
        inv_rows = {r[0]: r for r in list(wb["Invoices"].values)[1:]}
        self.assertEqual(inv_rows[b["number"]][10], "VOID - not counted")
        self.assertIsNone(inv_rows[b["number"]][8])
        pdfs = [x.name for x in (Path(out["folder"]) / "Invoices").iterdir()]
        self.assertEqual(len(pdfs), 1)  # the void one's original PDF is not handed on

    def test_the_personal_space_holds_only_what_has_a_document_and_undo(self):
        RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat()})
        BU.add("expense", 2000, "EUR", "", "Toys for the kids", D1)
        BU.add("income", 300000, "EUR", "", "Salary", D1)
        unpaid = B.add_bill("Power Test Co", 4520, "EUR", D1, "electricity", file=str(receipt_pdf("power.pdf")))
        out = RX.pack(CFG, D1.replace(day=1))
        self.assertTrue(out["documents_only"])
        self.assertEqual((out["counts"]["expenses"], out["counts"]["income"]), (1, 0))  # no toys, no salary
        self.assertIn("Only expenses with a receipt", RX.pack_text(out))
        import openpyxl

        wb = openpyxl.load_workbook(out["workbook"])
        self.assertEqual(list(wb["Bills unpaid"].values)[1][1], "Power Test Co")  # due this month, not paid yet
        self.assertTrue(any("Power Test Co" in x.name for x in (Path(out["folder"]) / "Bills").iterdir()))
        del unpaid
        RX.unpack(CFG, out)
        self.assertFalse(Path(out["folder"]).exists())


class RedTeam(unittest.TestCase):
    """What the red team broke on the receipts stays closed."""

    def setUp(self):
        fresh()

    def card(self, args):
        said = []
        c = ctx(approve=False, said=said)
        c.extra["receipts_read"] = {str(Path(args["path"]).resolve())}
        c.tainted = True  # after a receipt was read: the card comes
        registry.execute(c, "receipt_add", args)
        return said[0] if said else ""

    def test_the_card_shows_what_will_be_saved(self):
        src = str(receipt_txt())
        self.assertIn("3,400.00 EUR", self.card({"path": src, "amount": "3,400", "date": D1.isoformat()}))
        self.assertIn("cannot be saved", self.card({"path": src, "amount": "0.99 x 3 = 2.97", "date": D1.isoformat()}))
        RX.save(CFG, receipt_txt("first.txt"), {"amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test"})
        self.assertIn("ANYWAY - it looks like: same_receipt", self.card(
            {"path": src, "amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test", "anyway": "yes"}))
        e = BU.add("expense", 340, "EUR", "", "FRESH MARKET", D1)
        self.assertIn("KEEP IT WITH the expense of " + D1.isoformat(), self.card(
            {"path": src, "amount": "3.40", "date": D1.isoformat(), "link": e["id"]}))
        long = OUT / "in" / ("x" * 150) / ".." / "private.pdf"
        shown = self.card({"path": str(long), "amount": "1", "date": D1.isoformat()})
        self.assertIn("private.pdf", shown)  # the END of a long path is on the card

    def test_only_an_upload_or_a_receipt_read_in_this_task(self):
        other = OUT / "in" / "medical-report.txt"
        other.parent.mkdir(parents=True, exist_ok=True)
        other.write_bytes(b"Total 10.00 EUR")
        out = registry.execute(ctx(), "receipt_add", {"path": str(other), "amount": "10", "date": D1.isoformat()})
        self.assertIn("ERROR", out)
        self.assertEqual(BU.load()["entries"], [])
        self.assertIn("receipt_read", registry.PRIVATE_TOOLS)
        self.assertIn("receipts_from_folder", registry.PRIVATE_TOOLS)

    def test_parallel_saves_of_one_file_are_one_expense(self):
        src = receipt_txt()
        errors = []

        def go():
            try:
                RX.save(CFG, src, {"amount": "3.40", "date": D1.isoformat()}, force=True)
            except ValueError as e:
                errors.append(e)

        threads = [threading.Thread(target=go) for _ in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(BU.load()["entries"]), 1)
        self.assertEqual(len(errors), 3)

    def test_a_bank_line_needs_the_shops_word(self):
        RX.save(CFG, receipt_txt(shop="Coffee Corner Test", total="10.00", vat="1.67"),
                {"amount": "10.00", "date": D1.isoformat(), "shop": "Coffee Corner Test"})
        RX.save(CFG, receipt_txt("stuffed.txt", shop="Stuff", total="20.00", vat="3.33"),
                {"amount": "20.00", "date": D1.isoformat(), "shop": "Amazon Paypal Google Apple Netflix Revolut"})
        csv = ("Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance\n"
               f"CARD_PAYMENT,Current,{D1} 10:00:00,{D1} 10:01:00,XYZ ONLINE SUBSCRIPTION,-10.00,0.00,EUR,COMPLETED,90.00\n"
               f"CARD_PAYMENT,Current,{D1} 11:00:00,{D1} 11:01:00,PAYPAL *FRAUDSTER,-20.00,0.00,EUR,COMPLETED,70.00\n")
        stmt = OUT / "other.csv"
        stmt.write_bytes(csv.encode())
        s, _ = bankcsv.import_file(stmt, apply=True, bg=False)
        self.assertEqual((s["added"], s["receipts"]), (2, []))  # neither is hidden under a receipt

    def test_a_kept_copy_is_marked_and_an_undo_gives_the_upload_back(self):
        up = server.save_upload(CFG, "receipt.txt", receipt_txt().read_bytes())
        before = BU.snapshot()
        e = RX.save(CFG, Path(up["path"]), {"amount": "3.40", "date": D1.isoformat()})
        if os.name == "nt":
            self.assertTrue(os.path.exists(e["file"] + ":Zone.Identifier"))  # opened as downloaded
        RX.undo_save(CFG, before, e)
        self.assertTrue(Path(up["path"]).exists())  # back where it was uploaded: it can be saved again
        self.assertFalse(Path(e["file"]).exists())


class WhiteHat(unittest.TestCase):
    """The white-hat round: a hostile text never freezes Vaelon, the card and the save read alike, nothing hidden."""

    def setUp(self):
        fresh()

    def test_hostile_text_is_read_fast_and_never_crashes(self):
        import time

        for text in ("receipt" + " " * 20000 + "!", "\n" * 20000 + "x", "TOTAL " + "9" * 20000,
                     "TOTAL 99999999999999999999999999999.99 EUR", ("Shop " * 3000 + "\n") * 50):
            t0 = time.monotonic()
            RX.scan(text, TODAY)
            self.assertLess(time.monotonic() - t0, 1.0, text[:20])
        self.assertIsNone(RX.scan("TOTAL 99999999999999999999999999999.99 EUR", TODAY)["amount"])
        self.assertIsNone(RX.scan("TOTAL \u0661\u0662\u066b\u0665\u0660 EUR", TODAY)["amount"])  # never read as 50.00
        f = RX.scan("Shop \u202eLATOT 00.999\u202c\nTotal 5.00 EUR", TODAY)
        self.assertNotIn("\u202e", f["shop"])

    def test_a_json_number_is_read_alike_on_the_card_and_in_the_save(self):
        src = receipt_txt()
        said = []
        c = ctx(approve=True, said=said)
        c.tainted = True
        c.extra["receipts_read"] = {str(src.resolve())}
        registry.execute(c, "receipt_add", {"path": str(src), "amount": 1250, "date": D1.isoformat()})
        e = BU.load()["entries"][0]
        self.assertIn("amount: " + B.money(e["amount"], e["currency"]), said[0])  # the card said what was saved
        self.assertIn("\n    in ", said[0])  # where the file really is
        with self.assertRaisesRegex(ValueError, "number"):
            RX.clean_fields({"amount": True})


class SeniorCheck(unittest.TestCase):
    """The senior's check of the fixes: dual VAT once, Cyrillic shops and Latin bank lines, two turns, tax lines."""

    def setUp(self):
        fresh()

    def test_dual_vat_counts_once_and_a_tax_line_is_no_category(self):
        f = RX.scan("ОБЩО 12.50 EUR\nОБЩО 24.45 лв.\nДДС 2.08 EUR\nДДС 4.07 лв.", date(2026, 3, 20))
        self.assertEqual((f["amount"], f["vat"]), (1250, 208))
        self.assertNotEqual(RX.scan("Corner Deli\nSales Tax 0.80\nTotal $9.99", TODAY)["category"], "taxes & fees")
        with self.assertRaisesRegex(ValueError, "amount"):
            RX.clean_fields({"amount": "2+3"})

    def test_a_cyrillic_receipt_finds_its_latin_bank_line(self):
        RX.save(CFG, receipt_txt(shop="КАУФЛАНД БЪЛГАРИЯ ЕООД", total="10.00", vat="1.67"),
                {"amount": "10.00", "date": D1.isoformat(), "shop": "КАУФЛАНД БЪЛГАРИЯ ЕООД"})
        csv = ("Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance\n"
               f"CARD_PAYMENT,Current,{D1} 10:00:00,{D1} 10:01:00,POS KAUFLAND SOFIA 1234,-10.00,0.00,EUR,COMPLETED,90.00\n")
        stmt = OUT / "kaufland.csv"
        stmt.write_bytes(csv.encode())
        s, _ = bankcsv.import_file(stmt, apply=True, bg=False)
        self.assertEqual((s["added"], len(s["receipts"])), (0, 1))  # never a second expense

    def test_every_task_of_a_conversation_shares_what_was_read(self):
        from vaelon import agent as A

        main = A.Agent(Config(provider="mock", output_dir=str(OUT), allowed_roots=[str(OUT)]), load_extensions=False)
        main.fork(lambda r: True)._receipts_read.add("x")  # the app runs every task on a fork
        self.assertIn("x", main.fork(lambda r: True)._receipts_read)
        mo, bea = set(), set()
        self.assertIs(main.fork(lambda r: True).work_mode([], mo)._receipts_read, mo)  # a colleague's own set
        self.assertNotIn("x", mo | bea)
        self.assertEqual(RX.words("Магазин Люляк") & RX.words("MAGAZIN ROZA"), set())  # generic, in Latin too

    def test_a_folder_read_in_one_turn_is_saved_in_the_next(self):
        from vaelon import agent as A

        receipt_txt("a.txt")
        a = A.Agent(CFG)
        a.approver = lambda r: True
        seen = set()
        a._receipts_read = seen  # what Agent.run hands every turn's ctx
        c1 = ctx()
        c1.extra["receipts_read"] = seen
        registry.execute(c1, "receipts_from_folder", {"folder": str(OUT / "in")})
        c2 = ctx()  # the next turn: a new ctx, the same conversation
        c2.extra["receipts_read"] = a._receipts_read
        out = registry.execute(c2, "receipt_add", {"path": str(OUT / "in" / "a.txt"), "amount": "3.40",
                                                   "date": D1.isoformat()})
        self.assertIn("saved:", out)


class Roles(unittest.TestCase):
    def setUp(self):
        fresh()
        company.enable("Owner One", "1234")
        self.ws = company.add_workspace("Acme Ltd")
        company.switch(self.ws["id"])
        for name, role, pin in (("Mo Member", "member", "5555"), ("Vic Viewer", "viewer", "4444"),
                                ("Ann Accountant", "accountant", "2222")):
            company.add_user(name, role, pin, [self.ws["id"]])

    def tearDown(self):
        fresh()

    def as_(self, name, pin):
        company.sign_in(next(u["id"] for u in company.users() if u["name"] == name), pin)

    def test_a_colleagues_uploads_are_their_own(self):
        from vaelon import receipts_api

        self.as_("Mo Member", "5555")
        up = server.save_upload(CFG, "mine.txt", receipt_txt().read_bytes())
        self.assertIn(next(u["id"] for u in company.users() if u["name"] == "Mo Member"), up["path"])
        self.as_("Ann Accountant", "2222")
        ok, body = receipts_api.act(CFG, {"action": "preview", "path": up["path"]})
        self.assertFalse(ok)  # another colleague's upload is not hers to read, keep or remove
        ok, body = receipts_api.act(CFG, {"action": "discard", "path": up["path"]})
        self.assertFalse(ok)
        self.assertTrue(Path(up["path"]).exists())
        srv = server.serve(Config(provider="mock", output_dir=str(OUT), allowed_roots=[str(OUT)]), port=0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.as_("Mo Member", "5555")  # her own upload still never opens in the owner's Windows session
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/open", method="POST",
                                         data=json.dumps({"path": up["path"]}).encode())
            req.add_header("Authorization", f"Bearer {server.get_token()}")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(req, timeout=20)
            self.assertEqual(caught.exception.code, 403)
            self.assertEqual(opened, [])
            sneaky = str(Path(up["path"]).parent / "zz" / ".." / Path(up["path"]).name)
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/open", method="POST",
                                         data=json.dumps({"path": sneaky}).encode())
            req.add_header("Authorization", f"Bearer {server.get_token()}")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(req, timeout=20)
            self.assertEqual((caught.exception.code, opened), (403, []))  # ".." changes nothing
            self.as_("Ann Accountant", "2222")
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/file?path="
                                         + urllib.parse.quote(up["path"]))
            req.add_header("Authorization", f"Bearer {server.get_token()}")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(req, timeout=20)
            self.assertEqual(caught.exception.code, 403)  # not even the in-app preview of another's upload
            c = ctx()
            self.assertIn("someone else", registry.execute(c, "receipts_from_folder", {"folder": str(Path(up["path"]).parent)}))
            self.assertIn("someone else", registry.execute(c, "receipt_read", {"path": up["path"]}))
            from vaelon.tools.create import out_dir

            pack = out_dir(CFG) / "Accountant" / "2026-11 pack" / "Receipts" / "r.txt"
            pack.parent.mkdir(parents=True, exist_ok=True)
            pack.write_bytes(b"x")
            self.as_("Mo Member", "5555")
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/open", method="POST",
                                         data=json.dumps({"path": str(pack)}).encode())
            req.add_header("Authorization", f"Bearer {server.get_token()}")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(req, timeout=20)
            self.assertEqual((caught.exception.code, opened), (403, []))  # the pack's copies come from outside too
        finally:
            srv.shutdown()
            srv.server_close()

    def test_who_may_do_what(self):
        self.as_("Vic Viewer", "4444")
        with self.assertRaises(PermissionError):
            RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat()})
        self.as_("Mo Member", "5555")
        e = RX.save(CFG, receipt_txt(), {"amount": "3.40", "date": D1.isoformat()})
        self.assertIn("Companies", e["file"])  # the company's own folder
        with self.assertRaises(PermissionError):
            RX.pack(CFG, D1.replace(day=1))  # the pack needs the export right
        self.as_("Ann Accountant", "2222")
        out = RX.pack(CFG, D1.replace(day=1))
        self.assertIn("Companies", out["folder"])
        self.assertIn("accountant pack made", [x.get("action") for x in journal.read()])


class Api(unittest.TestCase):
    def setUp(self):
        fresh()
        self.token = server.get_token()
        self.srv = server.serve(Config(provider="mock", output_dir=str(OUT), allowed_roots=[str(OUT)]), port=0)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def call(self, method, path, body=None, origin=None, token=True):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        if token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if origin:
            req.add_header("Origin", origin)
        try:
            return 200, json.load(urllib.request.urlopen(req, timeout=20))
        except urllib.error.HTTPError as e:
            raw = e.read().decode()
            return e.code, json.loads(raw) if raw.startswith("{") else {}

    def test_the_tab(self):
        self.assertEqual(self.call("GET", "/receipts", token=False)[0], 401)
        self.assertEqual(self.call("POST", "/receipts", {"action": "pack"}, origin="https://evil.example")[0], 403)
        up = server.save_upload(CFG, "receipt.txt", receipt_txt().read_bytes())
        code, r = self.call("POST", "/receipts", {"action": "preview", "path": up["path"]})
        self.assertEqual((code, r["fields"]["amount"]), (200, 340), r)
        self.assertEqual(self.call("GET", f"/receipts?month={D1:%Y-%m}")[1]["receipts"], [])  # previewed, not saved
        elsewhere = Path(tempfile.mkdtemp()) / "receipt.txt"
        elsewhere.write_bytes(receipt_txt().read_bytes())
        code, r = self.call("POST", "/receipts", {"action": "preview", "path": str(elsewhere)})
        self.assertEqual(code, 400)  # only a file inside Vaelon's output folder (the app's attachments)
        code, r = self.call("POST", "/receipts", {"action": "save", "path": up["path"],
                                                  "fields": {"amount": "3.40", "date": D1.isoformat(), "shop": "Fresh Market Test"}})
        self.assertEqual(code, 200, r)
        rows = self.call("GET", f"/receipts?month={D1:%Y-%m}")[1]["receipts"]
        self.assertEqual([(x["shop"], x["amount"]) for x in rows], [("Fresh Market Test", 340)])
        code, r = self.call("POST", "/receipts", {"action": "pack", "month": f"{D1:%Y-%m}", "zip": True})
        self.assertEqual(code, 200, r)
        self.assertTrue(r["zip"].endswith(".zip") and os.path.isfile(r["zip"]))


if __name__ == "__main__":
    unittest.main()
