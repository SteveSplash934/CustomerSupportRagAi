import io
import mailbox
import tempfile
from email.message import EmailMessage
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pptx import Presentation

from src.ingestion.parser.extractors import DocumentExtractor


def test_supported_extensions():
    assert DocumentExtractor.is_supported("test.pdf")
    assert DocumentExtractor.is_supported("sheet.xlsx")
    assert DocumentExtractor.is_supported("data.csv")
    assert DocumentExtractor.is_supported("doc.docx")
    assert DocumentExtractor.is_supported("page.html")
    assert DocumentExtractor.is_supported("api.json")
    for extension in (
        ".xml",
        ".yaml",
        ".yml",
        ".jsonl",
        ".eml",
        ".msg",
        ".mbox",
        ".sql",
        ".xls",
        ".pptx",
    ):
        assert DocumentExtractor.is_supported(f"document{extension}")
    assert not DocumentExtractor.is_supported("image.png")
    assert not DocumentExtractor.is_supported("archive.zip")


def test_csv_extraction():
    csv_bytes = b"Product,Price,Stock\nLaptop,999,50\nPhone,499,100\n"
    text = DocumentExtractor.extract_text("inventory.csv", csv_bytes)

    assert "| Product | Price | Stock |" in text
    assert "| Laptop | 999 | 50 |" in text


def test_html_extraction():
    html_bytes = b"""
    <html>
      <head><title>FAQ</title><style>body { color: red; }</style></head>
      <body>
        <h1>Refund Policy</h1>
        <script>console.log('secret');</script>
        <p>Refunds are processed within 5 business days.</p>
      </body>
    </html>
    """
    text = DocumentExtractor.extract_text("page.html", html_bytes)

    assert "Refund Policy" in text
    assert "Refunds are processed within 5 business days." in text
    assert "console.log" not in text
    assert "body { color: red; }" not in text


def test_json_extraction():
    json_bytes = b"""
    {
      "service": "Billing API",
      "version": "2.0",
      "endpoints": ["/charges", "/refunds"]
    }
    """
    text = DocumentExtractor.extract_text("api.json", json_bytes)

    assert "**service**: Billing API" in text
    assert "**version**: 2.0" in text
    assert "/charges" in text
    assert "/refunds" in text


def test_xml_extraction_strips_namespaces_and_keeps_attributes():
    xml_bytes = b"""<ns:catalog xmlns:ns="urn:store"><ns:item sku="A-1">Keyboard</ns:item></ns:catalog>"""

    text = DocumentExtractor.extract_text("catalog.xml", xml_bytes)

    assert "**catalog**" in text
    assert "**item** (sku=A-1): Keyboard" in text
    assert "urn:store" not in text


def test_yaml_and_yml_extraction_flattens_nested_values():
    yaml_bytes = b"service:\n  name: Support API\n  regions:\n    - eu-west-1\n"

    for file_name in ("service.yaml", "service.yml"):
        text = DocumentExtractor.extract_text(file_name, yaml_bytes)
        assert "**service**" in text
        assert "**name**: Support API" in text
        assert "eu-west-1" in text


def test_jsonl_extraction_formats_each_record():
    data = b'{"ticket": "CS-1", "status": "open"}\n{"ticket": "CS-2", "status": "closed"}\n'

    text = DocumentExtractor.extract_text("tickets.jsonl", data)

    assert "## Record 1" in text
    assert "## Record 2" in text
    assert "**ticket**: CS-1" in text
    assert "**status**: closed" in text


def test_eml_extraction_includes_headers_and_plain_text_body():
    message = EmailMessage()
    message["Subject"] = "Account verification"
    message["From"] = "support@example.com"
    message["To"] = "customer@example.com"
    message["Date"] = "Fri, 04 Dec 2026 10:00:00 +0000"
    message.set_content("Use the verification link within 24 hours.")
    message.add_alternative("<p>HTML fallback</p>", subtype="html")

    text = DocumentExtractor.extract_text("verification.eml", message.as_bytes())

    assert "**Subject**: Account verification" in text
    assert "**From**: support@example.com" in text
    assert "Use the verification link within 24 hours." in text
    assert "HTML fallback" not in text


def test_msg_extraction_uses_outlook_metadata_and_cleans_temp_file():
    fake_message = SimpleNamespace(
        subject="Escalated ticket",
        sender="agent@example.com",
        to="ops@example.com",
        date="2026-12-04",
        body="Investigate incident INC-12.",
        attachments=[SimpleNamespace(longFilename="report.pdf", shortFilename=None)],
        close=lambda: None,
    )
    opened_path: list[str] = []

    def open_message(path: str):
        opened_path.append(path)
        return fake_message

    with patch("extract_msg.openMsg", side_effect=open_message):
        text = DocumentExtractor.extract_text("incident.msg", b"mock outlook bytes")

    assert "**Subject**: Escalated ticket" in text
    assert "Investigate incident INC-12." in text
    assert "report.pdf" in text
    assert opened_path and not Path(opened_path[0]).exists()


def test_mbox_extraction_orders_messages_chronologically():
    with tempfile.NamedTemporaryFile(suffix=".mbox", delete=False) as temp_file:
        mbox_path = Path(temp_file.name)
    try:
        box = mailbox.mbox(mbox_path)
        later = EmailMessage()
        later["Subject"] = "Second"
        later["Date"] = "Sat, 05 Dec 2026 12:00:00 +0000"
        later.set_content("Second response")
        earlier = EmailMessage()
        earlier["Subject"] = "First"
        earlier["Date"] = "Sat, 05 Dec 2026 10:00:00 +0000"
        earlier.set_content("Initial request")
        box.add(later)
        box.add(earlier)
        box.flush()
        box.close()

        text = DocumentExtractor.extract_text("support.mbox", mbox_path.read_bytes())
    finally:
        mbox_path.unlink(missing_ok=True)

    assert text.index("**Subject**: First") < text.index("**Subject**: Second")
    assert "Initial request" in text
    assert "Second response" in text


def test_sql_extraction_preserves_script_and_adds_semantic_overview():
    sql_bytes = b"-- Customer records\nCREATE TABLE customers (id BIGINT);\nINSERT INTO customers VALUES (1);"

    text = DocumentExtractor.extract_text("schema.sql", sql_bytes)

    assert "## SQL Overview" in text
    assert "**Statement**: CREATE TABLE" in text
    assert "**Statement**: INSERT INTO" in text
    assert "**Comment**: Customer records" in text
    assert "```sql" in text


def test_xls_extraction_converts_legacy_sheet_to_markdown():
    fake_sheet = SimpleNamespace(
        name="Inventory",
        nrows=2,
        ncols=2,
        cell_value=lambda row, column: (("Product", "Stock"), ("Keyboard", 12))[row][
            column
        ],
    )
    fake_workbook = SimpleNamespace(sheets=lambda: [fake_sheet])

    with patch("xlrd.open_workbook", return_value=fake_workbook) as open_workbook:
        text = DocumentExtractor.extract_text("inventory.xls", b"legacy workbook bytes")

    open_workbook.assert_called_once_with(file_contents=b"legacy workbook bytes")
    assert "# Sheet: Inventory" in text
    assert "| Product | Stock |" in text
    assert "| Keyboard | 12 |" in text


def test_pptx_extraction_preserves_slide_title_and_bullets():
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "Returns Policy"
    text_frame = slide.placeholders[1].text_frame
    text_frame.paragraphs[0].text = "Return within 30 days"
    nested = text_frame.add_paragraph()
    nested.text = "Proof of purchase required"
    nested.level = 1
    buffer = io.BytesIO()
    presentation.save(buffer)

    text = DocumentExtractor.extract_text("policy.pptx", buffer.getvalue())

    assert "## Slide 1: Returns Policy" in text
    assert "- Return within 30 days" in text
    assert "  - Proof of purchase required" in text


def test_new_extractors_strip_null_bytes_from_output():
    text = DocumentExtractor.extract_text(
        "records.jsonl", b'{"content": "safe\\u0000text"}\n'
    )

    assert "\x00" not in text
    assert "safetext" in text
