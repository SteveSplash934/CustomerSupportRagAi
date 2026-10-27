import csv
import io
import json
import logging
from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

logger = logging.getLogger(__name__)


class _HTMLTextExtractor(HTMLParser):
    """HTML parser that ignores scripts, styles, and extracts readable text."""

    def __init__(self) -> None:
        super().__init__()
        self.text_parts: list[str] = []
        self.ignore_tags = {"script", "style", "head", "noscript", "svg"}
        self.current_tag = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.current_tag = tag.lower()
        if self.current_tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.text_parts.append("\n\n# ")
        elif self.current_tag in ("p", "div", "tr"):
            self.text_parts.append("\n")
        elif self.current_tag == "li":
            self.text_parts.append("\n- ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == self.current_tag:
            self.current_tag = ""

    def handle_data(self, data: str) -> None:
        if self.current_tag not in self.ignore_tags:
            cleaned = data.strip()
            if cleaned:
                self.text_parts.append(cleaned + " ")

    def get_text(self) -> str:
        return "".join(self.text_parts).strip()


class DocumentExtractor:
    """Unified extractor supporting .pdf, .docx, .html, .htm, .csv, .xlsx, .json, .md, and .txt."""

    SUPPORTED_EXTENSIONS = (
        ".md",
        ".txt",
        ".docx",
        ".pdf",
        ".html",
        ".htm",
        ".csv",
        ".xlsx",
        ".json",
    )

    @classmethod
    def is_supported(cls, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        return ext in cls.SUPPORTED_EXTENSIONS

    @classmethod
    def extract_text(cls, file_path: str, file_bytes: bytes) -> str:
        """Dispatches raw bytes to the appropriate extractor based on file extension."""
        ext = Path(file_path).suffix.lower()
        raw_text = ""

        try:
            if ext == ".pdf":
                raw_text = cls._extract_pdf(file_bytes)
            elif ext == ".docx":
                raw_text = cls._extract_docx(file_bytes)
            elif ext in (".html", ".htm"):
                raw_text = cls._extract_html(file_bytes)
            elif ext == ".csv":
                raw_text = cls._extract_csv(file_bytes)
            elif ext == ".xlsx":
                raw_text = cls._extract_xlsx(file_bytes)
            elif ext == ".json":
                raw_text = cls._extract_json(file_bytes)
            else:  # .md, .txt, fallback
                raw_text = file_bytes.decode("utf-8", errors="ignore")
        except Exception as e:
            logger.error(f"Error extracting content from '{file_path}': {e}", exc_info=True)
            return ""

        # Sanitize NULL bytes to protect PostgreSQL
        return raw_text.replace("\x00", "").strip()

    @staticmethod
    def _extract_pdf(file_bytes: bytes) -> str:
        """Extracts text page-by-page from PDF files using pypdf."""
        import pypdf

        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        pages_text: list[str] = []
        for i, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ""
            if text.strip():
                pages_text.append(f"## Page {i}\n\n{text.strip()}")
        return "\n\n".join(pages_text)

    @staticmethod
    def _extract_docx(file_bytes: bytes) -> str:
        """Extracts paragraphs and tables from Word documents using built-in zipfile & ElementTree."""
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as docx:
            xml_content = docx.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            paragraphs: list[str] = []
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            for p in tree.iter(f"{{{ns['w']}}}p"):
                texts = [
                    node.text
                    for node in p.iter(f"{{{ns['w']}}}t")
                    if node.text
                ]
                if texts:
                    paragraphs.append("".join(texts))
            return "\n\n".join(paragraphs)

    @staticmethod
    def _extract_html(file_bytes: bytes) -> str:
        """Extracts clean text from HTML, stripping scripts, styles, and tags."""
        html_content = file_bytes.decode("utf-8", errors="ignore")
        parser = _HTMLTextExtractor()
        parser.feed(html_content)
        return parser.get_text()

    @staticmethod
    def _extract_csv(file_bytes: bytes) -> str:
        """Converts CSV rows into readable Markdown table format."""
        text_stream = io.StringIO(file_bytes.decode("utf-8", errors="ignore"))
        reader = csv.reader(text_stream)
        rows = list(reader)

        if not rows:
            return ""

        headers = rows[0]
        md_table: list[str] = [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join(["---"] * len(headers)) + " |",
        ]

        for row in rows[1:]:
            if any(cell.strip() for cell in row):
                padded_row = row + [""] * (len(headers) - len(row))
                md_table.append("| " + " | ".join(padded_row[: len(headers)]) + " |")

        return "\n".join(md_table)

    @staticmethod
    def _extract_xlsx(file_bytes: bytes) -> str:
        """Converts Excel workbook sheets into Markdown tables using openpyxl."""
        import openpyxl

        workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
        sheets_output: list[str] = []

        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            rows: list[list[str]] = []
            for row in sheet.iter_rows(values_only=True):
                str_row = [str(val).strip() if val is not None else "" for val in row]
                if any(str_row):
                    rows.append(str_row)

            if not rows:
                continue

            headers = rows[0]
            sheet_md = [
                f"# Sheet: {sheet_name}",
                "| " + " | ".join(headers) + " |",
                "| " + " | ".join(["---"] * len(headers)) + " |",
            ]
            for r in rows[1:]:
                padded = r + [""] * (len(headers) - len(r))
                sheet_md.append("| " + " | ".join(padded[: len(headers)]) + " |")

            sheets_output.append("\n".join(sheet_md))

        return "\n\n".join(sheets_output)

    @staticmethod
    def _extract_json(file_bytes: bytes) -> str:
        """Flattens JSON data into structured Markdown key-value blocks."""
        parsed = json.loads(file_bytes.decode("utf-8", errors="ignore"))

        def format_node(node: object, depth: int = 1) -> list[str]:
            lines = []
            prefix = "#" * min(depth + 1, 6)
            indent = "  " * (depth - 1)

            if isinstance(node, dict):
                for k, v in node.items():
                    if isinstance(v, (dict, list)):
                        lines.append(f"{indent}{prefix} {k}")
                        lines.extend(format_node(v, depth + 1))
                    else:
                        lines.append(f"{indent}- **{k}**: {v}")
            elif isinstance(node, list):
                for item in node:
                    if isinstance(item, (dict, list)):
                        lines.extend(format_node(item, depth + 1))
                    else:
                        lines.append(f"{indent}- {item}")
            else:
                lines.append(f"{indent}{node}")
            return lines

        return "\n".join(format_node(parsed))