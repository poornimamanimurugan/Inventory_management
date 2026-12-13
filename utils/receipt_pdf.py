"""Build a printable PDF sales bill/receipt using fpdf2."""

from fpdf import FPDF

BRAND = "INVENTORY MANAGEMENT SYSTEM"


def _safe(text):
    """Core PDF fonts are Latin-1; replace unsupported characters."""
    return str(text).encode("latin-1", "replace").decode("latin-1")


def build_sale_receipt_pdf(detail):
    """Return the PDF bytes for a sale detail (sale header + line items)."""
    sale = detail["sale"]    # header row: reference, date, cashier, total
    items = detail["items"]  # list of line items for the sale

    # A4 portrait page with automatic page breaks and equal side margins.
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(15, 15, 15)
    pdf.add_page()

    # ---- Header ----
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(0, 10, BRAND, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, "Sales Invoice / Receipt", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # ---- Bill meta ----
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "", 10)
    meta = [
        ("Bill No.", sale["reference"]),
        ("Date", sale["created_at"]),
        ("Cashier", sale["username"]),
    ]
    for label, value in meta:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(28, 7, _safe(label + ":"))
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(0, 7, _safe(value), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # ---- Items table ----
    with pdf.table(
        col_widths=(26, 76, 16, 30, 30),
        text_align="LEFT",
        line_height=8,
        first_row_as_headings=True,
    ) as table:
        header = table.row()
        for text, align in (
            ("SKU", "LEFT"), ("Item", "LEFT"), ("Qty", "RIGHT"),
            ("Unit price", "RIGHT"), ("Subtotal", "RIGHT"),
        ):
            header.cell(_safe(text), align=align)
        for item in items:
            subtotal = item["quantity"] * item["unit_price"]
            row = table.row()
            row.cell(_safe(item["sku"]), align="LEFT")
            row.cell(_safe(item["name"]), align="LEFT")
            row.cell(str(item["quantity"]), align="RIGHT")
            row.cell(f'{item["unit_price"]:.2f}', align="RIGHT")
            row.cell(f"{subtotal:.2f}", align="RIGHT")

    # ---- Total ----
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 10, _safe(f'Total: {sale["total_amount"]:.2f}'), align="R",
             new_x="LMARGIN", new_y="NEXT")

    # ---- Footer ----
    pdf.ln(8)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, "Thank you for your purchase.", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, "This is a computer-generated receipt.", align="C",
             new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
