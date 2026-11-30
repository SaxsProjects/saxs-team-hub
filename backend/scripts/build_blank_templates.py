"""Blank company form templates (to fill in by hand), drawn with the same layout as the PDFs the hub issues.

Usage (from backend/):  python -m scripts.build_blank_templates OUT_DIR

One source for both: the layout (font, text size, colours, margins, logo) is imported from app/pdf.py, so a change
there changes the issued documents and these blank templates together. Company details come from the same
settings the hub prints with (COMPANY_* environment variables or .env), so none are kept in this public repository.

One look for every document (template review, 30 Nov 2026): one font, one body text size, a plain white page,
numbers and dates in aligned label / value columns, and totals in the order Subtotal, VAT, Total.

Numbering (continuous, never reset, never reused): SP-Q quotation, SP-INV invoice / tax invoice, SP-R receipt,
SP-CN credit note, SP-SOA statement of account, SP-PS payout statement, SP-PO purchase order, SP-HO project
handover, SP-LTR letter. The Tax Invoice template is for use only once the company is registered for VAT.
"""

import sys
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

from app.config import Settings, get_settings
from app.pdf import BLUE, BODY, BOTTOM, FONT, GREY, LEFT, LIGHT, LOGO, NAVY, RIGHT, RULE, STRIPE, WIDTH
from app.pdf import NOTE_LH as NL

FOOT = 8.5  # the page footer only
TITLE = 22  # the document name only
LH = 5.2  # line height for headings and single lines
B = "______________"
BS = "__________"  # short blank for totals, so a label and its value never run into each other
VAT_STATUS = "VAT status: not registered for VAT"
VAT_ZERO = "VAT (0%, not registered)"
LINES = (
    ["#", "Description", "Qty", "Price excl. VAT (R)", "Amount excl. VAT (R)"],
    (8, 72, 12, 39, 43),
    ("LEFT", "LEFT", "RIGHT", "RIGHT", "RIGHT"),
)
CLIENT = [f"Client name: {B}", f"Company: {B}", f"Registration No (if any): {B}", f"Address: {B}", f"Email / Phone: {B}"]

# Set by configure() from the hub settings.
CO = REG = ADDR = EMAIL = PHONE = WHATSAPP = WEB = TAGLINE = SLOGAN = SIGNATORY = SIGNATORY_TITLE = ""
VAT_RATE = 15
FROM: list[str] = []
FROM_NO_VAT: list[str] = []
FROM_VAT: list[str] = []
BANK: list[str] = []
BANK_NAME = BRANCH = ""
NO_VAT_NOTE = ""


def configure(s: Settings) -> None:
    global CO, REG, ADDR, EMAIL, PHONE, WHATSAPP, WEB, TAGLINE, SLOGAN, SIGNATORY, SIGNATORY_TITLE, VAT_RATE
    global FROM, FROM_NO_VAT, FROM_VAT, BANK, BANK_NAME, BRANCH, NO_VAT_NOTE
    CO, REG = s.company_legal_name, s.company_registration_number or B
    ADDR = ", ".join(s.company_address_lines) or B
    EMAIL, PHONE, WHATSAPP, WEB = s.company_email or B, s.company_phone or B, s.company_whatsapp or B, s.company_website or B
    TAGLINE, SLOGAN = s.company_tagline, s.company_slogan
    SIGNATORY, SIGNATORY_TITLE = s.signatory_name or B, s.signatory_title
    VAT_RATE = s.vat_rate_bp // 100
    FROM = [CO, f"Registration No: {REG}", ADDR, f"{EMAIL}  |  {PHONE}", f"WhatsApp {WHATSAPP}  |  {WEB}"]
    FROM_NO_VAT = FROM[:2] + [VAT_STATUS] + FROM[2:]
    FROM_VAT = FROM[:2] + [f"VAT No: {B}"] + FROM[2:]
    BANK_NAME, BRANCH = s.company_bank_name or B, s.company_bank_branch_code or B
    BANK = [
        f"Bank: {BANK_NAME}     Account name: {s.company_bank_account_name or CO}     Account no: {B}",
        f"Branch code: {BRANCH}     Payment reference: the invoice number",
    ]
    NO_VAT_NOTE = f"{CO} is not registered for VAT, so no VAT is charged (VAT 0%)."


class Form(FPDF):
    def __init__(self, title: str):
        super().__init__(format="A4")
        self.title_text = title
        self.set_title(f"{(title or 'Letterhead').title()} template - {CO}")
        self.set_author(CO)
        self.set_auto_page_break(True, margin=297 - BOTTOM)
        self.set_margins(LEFT, 18, 210 - RIGHT)
        self.add_page()

    # ---- text helpers: the same font and size everywhere ----------------------------------------------------

    def body(self, style: str = "", colour=NAVY):
        self.set_font(FONT, style, BODY)
        self.set_text_color(*colour)

    def heading(self, text: str, colour=NAVY):
        self.body("B", colour)
        self.cell(0, LH, text.upper(), new_x="LMARGIN", new_y="NEXT")

    def width_of(self, text: str, style: str = "") -> float:
        self.set_font(FONT, style, BODY)
        return self.get_string_width(text)

    def fits(self, left: str, right: str, room: float, style: str = "", gap: float = 3):
        """Stop the build if a label and its value would overlap (Rethabile: 'paymentR' ran together)."""
        need = self.width_of(left, style) + gap + self.width_of(right, style)
        if need > room:
            raise ValueError(f"'{left}' and '{right}' need {need:.1f} mm but only {room:.1f} mm is free")

    # ---- page furniture -------------------------------------------------------------------------------------

    def header(self):
        self.image(str(LOGO), x=LEFT - 2, y=9, h=27)
        self.set_xy(90, 14)
        self.set_font(FONT, "B", 12)
        self.set_text_color(*NAVY)
        self.cell(RIGHT - 90, 6, CO, align="R")
        for i, (text, colour) in enumerate(((TAGLINE, GREY), (f"{EMAIL}  |  {PHONE}", NAVY))):
            self.set_xy(90, 21 + i * 5.5)
            self.body("", colour)
            self.cell(RIGHT - 90, 5, text, align="R")
        self.set_draw_color(*RULE)
        self.set_line_width(0.6)
        self.line(LEFT, 38, RIGHT, 38)
        self.set_y(44)

    def footer(self):
        self.set_draw_color(*NAVY)
        self.set_line_width(0.5)
        self.line(LEFT, 279, RIGHT, 279)
        self.set_y(281)
        self.set_font(FONT, "", FOOT)
        self.set_text_color(*NAVY)
        self.cell(0, 5, f"{CO}  |  Registration No: {REG}  |  {EMAIL}  |  {SLOGAN}", align="C")

    def meta_block(self, meta, y: float) -> float:
        """Numbers and dates as two aligned columns (labels, then values), set flush against the right margin."""
        label_w = max(self.width_of(f"{label}:") for label, _ in meta)
        value_w = max(self.width_of(value) for _, value in meta)
        x = RIGHT - (label_w + 3 + value_w)
        self.body()
        for i, (label, value) in enumerate(meta):
            self.set_xy(x, y + i * 5.5)
            self.cell(label_w, 5.5, f"{label}:")
            self.set_x(x + label_w + 3)
            self.cell(value_w, 5.5, value)
        return y + len(meta) * 5.5

    def title_block(self, meta):
        y = self.get_y()
        self.set_font(FONT, "B", TITLE)
        self.set_text_color(*BLUE)
        self.set_xy(LEFT, y)
        self.cell(100, 11, self.title_text)
        end = self.meta_block(meta, y + 1)
        self.set_y(max(y + 13, end) + 4)

    def parties(self, left_label, left, right_label, right):
        y = self.get_y()
        ends = []
        for x, label, lines in ((LEFT, left_label, left), (110, right_label, right)):
            self.set_xy(x, y)
            self.body("B")
            self.cell(82, LH, label.upper())
            yy = y + LH + 0.5
            for i, line in enumerate(lines):
                self.set_xy(x, yy)
                self.body("B" if i == 0 and "_" not in line else "")
                self.multi_cell(88 if x == LEFT else 82, 4.6, line, align="L")
                yy = self.get_y()
            ends.append(yy)
        self.set_y(max(ends) + 4)

    def box(self, heading, lines):
        self.heading(heading, BLUE)
        y = self.get_y() + 1
        h = len(lines) * 5.4 + 5
        self.set_fill_color(*LIGHT)
        self.rect(LEFT, y, WIDTH, h, style="F")
        self.body()
        for i, line in enumerate(lines):
            if self.width_of(line) > WIDTH - 10:
                raise ValueError(f"box line too wide: {line}")
            self.body()
            self.set_xy(LEFT + 5, y + 2.6 + i * 5.4)
            self.cell(WIDTH - 10, 5, line)
        self.set_y(y + h + 4)

    def tick(self, x: float, y: float, label: str) -> float:
        """An empty checkbox followed by its label; returns the x after it."""
        self.set_draw_color(*NAVY)
        self.set_line_width(0.3)
        self.rect(x, y + 1, 3.4, 3.4)
        self.set_xy(x + 5, y)
        self.body()
        self.cell(self.width_of(label), 5.4, label)
        return x + 5 + self.width_of(label) + 7

    def payment_box(self):
        """Receipt payment details: one checkbox per payment method (Rethabile's review)."""
        self.heading("Payment details", BLUE)
        y = self.get_y() + 1
        self.set_fill_color(*LIGHT)
        self.rect(LEFT, y, WIDTH, 16, style="F")
        self.body()
        self.set_xy(LEFT + 5, y + 2.6)
        self.cell(self.width_of("Payment method:"), 5.4, "Payment method:")
        x = LEFT + 8 + self.width_of("Payment method:")
        for option in ("EFT", "Cash", "Card"):
            x = self.tick(x, y + 2.6, option)
        self.tick(x, y + 2.6, f"Other: {BS}")
        self.set_xy(LEFT + 5, y + 8.6)
        self.body()
        self.cell(WIDTH - 10, 5.4, f"Payment reference: {B}{B}")
        self.set_y(y + 16 + 4)

    def grid(self, headings, widths, aligns, rows=6, filled=None):
        for heading, w in zip(headings, widths, strict=True):
            if self.width_of(heading, "B") + 6 > w * WIDTH / sum(widths):
                raise ValueError(f"table heading would wrap: {heading}")
        self.body()
        with self.table(
            width=WIDTH,
            col_widths=widths,
            text_align=aligns,
            headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=NAVY, size_pt=BODY),
            line_height=5.0,
            borders_layout="NONE",
            cell_fill_color=STRIPE,
            cell_fill_mode="ROWS",
            padding=(1.0, 3),
            v_align="MIDDLE",
        ) as table:
            table.row(headings)
            for r in filled or []:
                table.row(r)
            for i in range(rows):
                table.row([str(len(filled or []) + i + 1) if headings[0] == "#" else ""] + [""] * (len(headings) - 1))
        self.ln(3.5)

    def bottom(self, notes, totals, bar_label, bar_value=f"R {BS}", right=(), sign=None):
        y = self.get_y()
        ty = y
        room = RIGHT - 116
        for label, value in totals:
            self.fits(label, value, room)
            self.body()
            self.set_xy(116, ty)
            self.cell(room - self.width_of(value), 5.6, label)
            self.set_xy(116, ty)
            self.cell(room, 5.6, value, align="R")
            ty += 6
        ty += 2
        self.fits(bar_label, bar_value, RIGHT - 120, "B")
        self.set_fill_color(*BLUE)
        self.rect(114, ty, RIGHT - 114, 10, style="F")
        self.body("B", (255, 255, 255))
        self.set_xy(117, ty)
        self.cell(RIGHT - 120, 10, bar_label)
        self.set_xy(117, ty)
        self.cell(RIGHT - 120, 10, bar_value, align="R")
        ty += 14
        for heading, text in right:
            self.set_xy(116, ty)
            self.body("B")
            self.cell(room, LH, heading.upper())
            self.set_xy(116, ty + LH)
            self.body("", GREY)
            self.multi_cell(room, NL, text, align="L")
            ty = self.get_y() + 3
        if sign:
            ty = self.sign_lines(116, ty + 1, RIGHT, sign)
        ly = y
        for heading, text in notes:
            self.set_xy(LEFT, ly)
            self.body("B")
            self.cell(90, LH, heading.upper())
            self.set_xy(LEFT, ly + LH)
            self.body("", GREY)
            self.multi_cell(90, NL, text, align="L")
            ly = self.get_y() + 2.5
        self.set_y(max(ly, ty) + 4)

    def sign_lines(self, x: float, y: float, end: float, label: str, sub: str = "") -> float:
        self.set_xy(x, y)
        self.body("B")
        self.cell(end - x, LH, label.upper())
        self.set_draw_color(*GREY)
        self.set_line_width(0.2)
        field_w = self.width_of("Signature") + 3
        for j, field in enumerate(("Name", "Signature", "Date")):
            yy = y + 11 + j * 7
            self.set_xy(x, yy - 4.8)
            self.body("", GREY)
            self.cell(field_w, 4.8, field)
            self.line(x + field_w, yy, end, yy)
        bottom = y + 11 + 2 * 7 + 2
        if sub:
            self.set_xy(x, bottom + 1)
            self.body("I", GREY)
            self.multi_cell(end - x, NL, sub, align="L")
            bottom = self.get_y()
        return bottom + 3

    def text(self, heading, body):
        self.heading(heading)
        self.body("", GREY)
        self.multi_cell(0, NL, body, align="L", new_x="LMARGIN", new_y="NEXT")
        self.ln(2.5)

    def signatures(self, blocks):
        y = self.get_y() + 3
        need = 30 + (6 if any(sub for _, sub in blocks) else 0)
        if y + need > BOTTOM:
            self.add_page()
            y = self.get_y()
        width = WIDTH / len(blocks)
        ends = [
            self.sign_lines(LEFT + i * width, y, LEFT + (i + 1) * width - 8, label, sub) for i, (label, sub) in enumerate(blocks)
        ]
        self.set_y(max(ends))


def letterhead():
    f = Form("")
    y = f.get_y() + 2
    f.body()
    indent = f.width_of("To: ")
    for i in range(3):
        f.set_xy(LEFT, y + i * 5.5)
        f.body()
        if i == 0:
            f.cell(indent, 5.5, "To: ")
        f.set_x(LEFT + indent)
        f.cell(70, 5.5, B + B)
    end = f.meta_block([("Our reference", f"SP-LTR-{B}"), ("Your reference", B), ("Date", B)], y)
    f.set_y(end + 9)
    f.body()
    f.cell(0, LH, f"Dear {B}{B},", new_x="LMARGIN", new_y="NEXT")
    f.ln(4)
    f.body("B")
    f.cell(0, LH, f"RE: {B}{B}{B}", new_x="LMARGIN", new_y="NEXT")
    f.set_y(236)
    f.body()
    f.cell(0, LH, "Yours sincerely", new_x="LMARGIN", new_y="NEXT")
    f.ln(14)
    f.body("B")
    f.cell(0, LH, SIGNATORY, new_x="LMARGIN", new_y="NEXT")
    f.body()
    f.cell(0, LH, f"{SIGNATORY_TITLE}, {CO}", new_x="LMARGIN", new_y="NEXT")
    return f


def invoice():
    f = Form("INVOICE")
    f.title_block(
        [("Invoice No", f"SP-INV-{B}"), ("Invoice date", B), ("Due date", f"{BS} (7 days)"), ("Quotation ref", f"SP-Q-{B}")]
    )
    f.parties("From", FROM_NO_VAT, "Bill to", CLIENT)
    f.box("Banking details", BANK)
    f.grid(*LINES, rows=4)
    f.bottom(
        [
            (
                "Payment terms",
                (
                    "Payment is due within 7 days of the invoice date. Please use the invoice number as your payment "
                    f"reference and email proof of payment to {EMAIL}."
                ),
            ),
            ("VAT", NO_VAT_NOTE),
            (
                "Ownership",
                (
                    "Ownership of the delivered work passes to the client once this invoice is paid in full, as set out "
                    "in the client service agreement."
                ),
            ),
            ("Thank you for your business", f"Queries: {EMAIL} or WhatsApp {WHATSAPP}."),
        ],
        [
            ("Subtotal (excl. VAT)", f"R {BS}"),
            (VAT_ZERO, "R 0.00"),
            ("Total (incl. VAT)", f"R {BS}"),
            ("Less deposit / paid", f"R {BS}"),
        ],
        "AMOUNT DUE (ZAR)",
        sign="Issued by (for SaxsProjects)",
    )
    return f


def tax_invoice():
    f = Form("TAX INVOICE")
    f.title_block(
        [("Tax invoice No", f"SP-INV-{B}"), ("Date of issue", B), ("Due date", f"{BS} (7 days)"), ("Quotation ref", f"SP-Q-{B}")]
    )
    f.parties("Supplier", FROM_VAT, "Recipient", CLIENT + [f"Recipient VAT No: {B}"])
    f.box("Banking details", BANK)
    f.grid(*LINES, rows=4)
    f.bottom(
        [
            (
                "Payment terms",
                (
                    "Payment is due within 7 days of the date of issue. Please use the tax invoice number as your payment "
                    f"reference and email proof of payment to {EMAIL}."
                ),
            ),
            (
                "VAT",
                (
                    f"VAT is charged at the standard rate of {VAT_RATE}%. Use this template only once SARS has registered "
                    f"{CO} as a VAT vendor."
                ),
            ),
            ("Ownership", "Ownership of the delivered work passes to the client once this invoice is paid in full."),
            ("Thank you for your business", f"Queries: {EMAIL} or WhatsApp {WHATSAPP}."),
        ],
        [
            ("Subtotal (excl. VAT)", f"R {BS}"),
            (f"VAT at {VAT_RATE}%", f"R {BS}"),
            ("Total (incl. VAT)", f"R {BS}"),
            ("Less deposit / paid", f"R {BS}"),
        ],
        "AMOUNT DUE (ZAR)",
        sign="Issued by (for SaxsProjects)",
    )
    return f


def quotation():
    f = Form("QUOTATION")
    f.title_block([("Quotation No", f"SP-Q-{B}"), ("Date", B), ("Valid until", f"{BS} (30 days)")])
    f.parties("From", FROM_NO_VAT, "Quotation for", CLIENT)
    f.box("Project scope", [B * 6])
    f.grid(*LINES, rows=4)
    f.bottom(
        [
            (
                "Payment terms",
                (
                    "50% deposit before work begins; balance on completion and handover. Invoices are payable within 7 "
                    "days. All prices are in South African Rand."
                ),
            ),
            ("VAT", NO_VAT_NOTE),
            (
                "Conditions",
                (
                    "Valid for 30 days. Work starts once the signed acceptance and the deposit are received. Changes to "
                    "the scope are quoted separately."
                ),
            ),
        ],
        [("Subtotal (excl. VAT)", f"R {BS}"), (VAT_ZERO, "R 0.00")],
        "TOTAL (ZAR)",
    )
    f.signatures([("Issued by (for SaxsProjects)", ""), ("Client acceptance", "I accept this quotation and its conditions.")])
    return f


def receipt():
    f = Form("RECEIPT")
    f.title_block([("Receipt No", f"SP-R-{B}"), ("Date received", B), ("Invoice paid", f"SP-INV-{B}")])
    f.parties("Received by", FROM_NO_VAT, "Received from", CLIENT)
    f.payment_box()
    f.grid(
        ["#", "Invoice paid", "Invoice date", "Invoice total (R)", "Amount paid (R)"],
        (8, 60, 32, 37, 37),
        ("LEFT", "LEFT", "LEFT", "RIGHT", "RIGHT"),
        rows=3,
    )
    f.bottom(
        [
            (
                "About this receipt",
                (
                    f"This receipt confirms that {CO} received the payment shown. It is not a tax invoice. {CO} is not "
                    "registered for VAT, so no VAT was charged."
                ),
            ),
            ("Balance", "Any amount still owing is shown on the right and on your next statement of account."),
            ("Thank you", f"Queries: {EMAIL} or WhatsApp {WHATSAPP}."),
        ],
        [
            ("Invoice total", f"R {BS}"),
            ("Previously paid", f"R {BS}"),
            ("This payment", f"R {BS}"),
            ("Balance still owing", f"R {BS}"),
        ],
        "AMOUNT RECEIVED (ZAR)",
        sign="Received by (for SaxsProjects)",
    )
    return f


def credit_note():
    f = Form("CREDIT NOTE")
    f.title_block([("Credit note No", f"SP-CN-{B}"), ("Date", B), ("Credits invoice", f"SP-INV-{B}")])
    f.parties("From", FROM_NO_VAT, "Issued to", CLIENT)
    f.box("Reason for the credit", [B * 6])
    f.grid(["#", "Item credited", "Qty", "Price excl. VAT (R)", "Amount excl. VAT (R)"], LINES[1], LINES[2], rows=4)
    f.bottom(
        [
            (
                "About this credit note",
                (
                    "This credit note reduces the amount owed on the invoice shown above. No payment is due for the "
                    "credited amount. If the invoice was already paid, the credit is refunded or set off against a later "
                    "invoice, as agreed."
                ),
            ),
            ("Queries", f"Queries may be sent to {EMAIL} quoting the credit note number."),
        ],
        [("Subtotal (excl. VAT)", f"R {BS}"), (VAT_ZERO, "R 0.00"), ("Balance after credit", f"R {BS}")],
        "AMOUNT CREDITED (ZAR)",
    )
    f.signatures([("Issued by (for SaxsProjects)", "")])
    return f


def statement():
    f = Form("STATEMENT")
    f.title_block([("Statement No", f"SP-SOA-{B}"), ("Statement date", B), ("Period", f"{BS} to {BS}")])
    f.parties("From", FROM_NO_VAT, "Account holder", CLIENT)
    f.grid(
        ["Date", "Document No", "Description", "Debit (R)", "Credit (R)", "Balance (R)"],
        (20, 28, 50, 25, 25, 26),
        ("LEFT", "LEFT", "LEFT", "RIGHT", "RIGHT", "RIGHT"),
        rows=8,
        filled=[["", "", "Balance brought forward", "", "", ""]],
    )
    f.heading("Age analysis", BLUE)
    f.grid(["Current", "30 days", "60 days", "90 days +", "Total due"], (35, 35, 35, 35, 34), ("RIGHT",) * 5, rows=1)
    f.box("Banking details", BANK[:1] + [f"Branch code: {BRANCH}     Payment reference: the invoice number(s) you are paying"])
    f.bottom(
        [
            (
                "Please note",
                (
                    "Debits are invoices; credits are payments and credit notes. If your records differ, please contact "
                    f"{EMAIL} within 14 days of the statement date."
                ),
            )
        ],
        [],
        "BALANCE DUE (ZAR)",
    )
    return f


def payout_statement():
    f = Form("PAYOUT STATEMENT")
    f.title_block([("Statement No", f"SP-PS-{B}"), ("Statement date", B), ("Payout period", B)])
    f.parties(
        "Contractor",
        [f"Name: {B}", f"Role: {B}", "Agreement ref: SP/ICA/2026/____"],
        "Project",
        [f"Project name: {B}", f"Client: {B}", f"Client invoice: SP-INV-{B}", f"Client payment date: {B}"],
    )
    f.box(
        "Calculation basis",
        [
            "Net project income = amount received from the client less direct project costs.",
            "Payout = net project income x rate x agreed work share (rate: 15%, or 20% after a written review).",
        ],
    )
    f.grid(
        ["#", "Item", "Amount"],
        (10, 124, 40),
        ("LEFT", "LEFT", "RIGHT"),
        rows=0,
        filled=[
            ["1", "Amount received from the client", f"R {BS}"],
            ["2", "Less direct project costs (hosting, domains, tools, payment fees)", f"R {BS}"],
            ["3", "Net project income", f"R {BS}"],
            ["4", "Contractor rate (15% or 20%)", f"{BS} %"],
            ["5", "Agreed work share", f"{BS} %"],
            ["6", "Payout amount (net project income x rate x work share)", f"R {BS}"],
        ],
    )
    f.bottom(
        [
            (
                "Notes",
                (
                    "Calculated in line with the Independent Contractor Agreement. No payout is due on amounts not yet "
                    "received from the client. Work shares are those agreed in writing before work began."
                ),
            ),
            ("Tax", "You are engaged as an independent contractor and are responsible for declaring this income to SARS."),
        ],
        [("Due date (payment + 7 days)", BS), ("Date paid", BS), ("EFT reference", BS)],
        "AMOUNT PAID (ZAR)",
        right=[("Queries", f"Please raise any query about this statement within 14 days by email to {EMAIL}.")],
    )
    f.signatures([("Issued by (for SaxsProjects)", ""), ("Contractor", "I confirm that I received this statement.")])
    return f


def purchase_order():
    f = Form("PURCHASE ORDER")
    f.title_block([("Purchase order No", f"SP-PO-{B}"), ("Order date", B), ("Required by", B)])
    f.parties(
        "Ordered by",
        FROM_NO_VAT,
        "Supplier",
        [
            f"Supplier name: {B}",
            f"Registration No (if any): {B}",
            f"Supplier VAT No: {B}",
            f"Address: {B}",
            f"Email / Phone: {B}",
        ],
    )
    f.box(
        "Delivery",
        [f"Deliver to: {ADDR}", f"Digital goods and services: by email to {EMAIL}", f"Contact: {B}     Phone: {PHONE}"],
    )
    f.grid(["#", "Item / service", "Qty", "Unit price (R)", "Amount (R)"], LINES[1], LINES[2], rows=4)
    f.bottom(
        [
            (
                "Supplier instructions",
                (
                    f"Quote this purchase order number on your invoice and address it to {CO}, Registration No {REG}. We "
                    "pay within 30 days of a correct invoice unless agreed otherwise in writing."
                ),
            ),
            (
                "Changes",
                (
                    "Only orders signed by an authorised person bind the company. Changes to price, quantity or dates "
                    "need a written amendment."
                ),
            ),
        ],
        [("Subtotal", f"R {BS}"), ("Supplier's VAT", f"R {BS}")],
        "ORDER TOTAL (ZAR)",
    )
    f.signatures([("Authorised by (for SaxsProjects)", ""), ("Accepted by supplier", "")])
    return f


def handover():
    f = Form("PROJECT HANDOVER")
    f.title_block([("Handover No", f"SP-HO-{B}"), ("Date", B), ("Quotation / agreement", B)])
    f.parties("Delivered by", FROM[:2] + FROM[3:], "Client", CLIENT)
    f.box("Project", [f"Project name: {B * 4}", f"Live address / app store link: {B * 4}"])
    f.grid(
        ["#", "Deliverable", "Where it is (link / location)", "Accepted (Y/N)"],
        (8, 66, 66, 34),
        ("LEFT", "LEFT", "LEFT", "CENTER"),
        rows=6,
    )
    f.text(
        "What is handed over",
        "Source code (repository transferred or access granted); hosting and domain accounts in the client's name; "
        "documentation and admin guide; credentials shared through a password manager, never by email or chat. "
        "Support after handover is as set out in the client service agreement.",
    )
    f.text(
        "Acceptance",
        "By signing, the client confirms that the deliverables above were received and work as agreed, subject to any "
        "items marked N, which SaxsProjects will fix within the agreed support period. Ownership passes to the client "
        "once all invoices for the project are paid in full.",
    )
    f.signatures([("Handed over by (for SaxsProjects)", ""), ("Accepted by the client", "")])
    return f


FORMS = {
    "SaxsProjects_Letterhead.pdf": letterhead,
    "SaxsProjects_Invoice_Template.pdf": invoice,
    "SaxsProjects_Tax_Invoice_Template_VAT_registered_only.pdf": tax_invoice,
    "SaxsProjects_Quotation_Template.pdf": quotation,
    "SaxsProjects_Receipt_Template.pdf": receipt,
    "SaxsProjects_Credit_Note_Template.pdf": credit_note,
    "SaxsProjects_Statement_of_Account_Template.pdf": statement,
    "SaxsProjects_Payout_Statement_Template.pdf": payout_statement,
    "SaxsProjects_Purchase_Order_Template.pdf": purchase_order,
    "SaxsProjects_Project_Handover_and_Acceptance_Template.pdf": handover,
}


def build(out: Path, settings: Settings | None = None) -> list[Path]:
    """Write every template into `out`; each must fit on one page."""
    configure(settings or get_settings())
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, make in FORMS.items():
        pdf = make()
        if pdf.pages_count != 1:
            raise SystemExit(f"{name} runs to {pdf.pages_count} pages; every template must fit on one page")
        pdf.output(str(out / name))
        written.append(out / name)
    return written


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python -m scripts.build_blank_templates OUT_DIR")
    for path in build(Path(sys.argv[1])):
        print("wrote", path)
