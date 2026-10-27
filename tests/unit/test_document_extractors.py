from src.ingestion.parser.extractors import DocumentExtractor


def test_supported_extensions():
    assert DocumentExtractor.is_supported("test.pdf")
    assert DocumentExtractor.is_supported("sheet.xlsx")
    assert DocumentExtractor.is_supported("data.csv")
    assert DocumentExtractor.is_supported("doc.docx")
    assert DocumentExtractor.is_supported("page.html")
    assert DocumentExtractor.is_supported("api.json")
    assert not DocumentExtractor.is_supported("image.png")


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