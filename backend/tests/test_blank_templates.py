"""The blank company templates are drawn with the hub's own layout, so they always match the issued documents."""

from app.config import get_settings
from scripts import build_blank_templates as blank

from .test_client_finance import pdf_text


def company():
    return get_settings().model_copy(
        update={
            "company_registration_number": "2000/000000/07",
            "company_address": "1 Example Street|Example Town",
            "company_email": "info@example.com",
            "company_phone": "+27 00 000 0000",
            "company_website": "www.example.com",
            "signatory_name": "Example Director",
        }
    )


def test_every_blank_template_builds_on_one_page_with_the_review_fixes(tmp_path):
    written = blank.build(tmp_path, company())
    assert len(written) == len(blank.FORMS) == 10
    text = {p.name: pdf_text(p.read_bytes()) for p in written}
    invoice = text["SaxsProjects_Invoice_Template.pdf"]
    assert invoice.index("Subtotal (excl. VAT)") < invoice.index("VAT (0%, not registered)") < invoice.index("Total (incl. VAT)")
    assert "VAT (if registered)" not in text["SaxsProjects_Quotation_Template.pdf"]
    receipt = text["SaxsProjects_Receipt_Template.pdf"]
    assert all(m in receipt for m in ("Payment method:", "EFT", "Cash", "Card", "Other"))
    assert "CONTRACTOR" in text["SaxsProjects_Payout_Statement_Template.pdf"]
    assert "2000/000000/07" in text["SaxsProjects_Letterhead.pdf"]


def test_blank_templates_use_the_issued_documents_layout():
    from app import pdf

    assert (blank.FONT, blank.BODY, blank.LEFT, blank.RIGHT, blank.LOGO) == (pdf.FONT, pdf.BODY, pdf.LEFT, pdf.RIGHT, pdf.LOGO)
