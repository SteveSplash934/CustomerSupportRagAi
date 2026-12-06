import csv
import io
import json
import logging
import mailbox
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import UTC, datetime
from email import policy
from email.message import Message
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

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
    """Extract supported document bytes into Markdown-oriented plain text."""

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
            elif ext == ".xml":
                raw_text = cls._extract_xml(file_bytes)
            elif ext in (".yaml", ".yml"):
                raw_text = cls._extract_yaml(file_bytes)
            elif ext == ".jsonl":
                raw_text = cls._extract_jsonl(file_bytes)
            elif ext == ".eml":
                raw_text = cls._extract_eml(file_bytes)
            elif ext == ".msg":
                raw_text = cls._extract_msg(file_bytes)
            elif ext == ".mbox":
                raw_text = cls._extract_mbox(file_bytes)
            elif ext == ".sql":
                raw_text = cls._extract_sql(file_bytes)
            elif ext == ".xls":
                raw_text = cls._extract_xls(file_bytes)
            elif ext == ".pptx":
                raw_text = cls._extract_pptx(file_bytes)
            else:  # .md, .txt, fallback
                raw_text = file_bytes.decode("utf-8", errors="ignore")
        except Exception:
            logger.exception(f"Error extracting content from '{file_path}'")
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
                texts = [node.text for node in p.iter(f"{{{ns['w']}}}t") if node.text]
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

        workbook = openpyxl.load_workbook(
            io.BytesIO(file_bytes), data_only=True, read_only=True
        )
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

        return "\n".join(DocumentExtractor._format_structured_node(parsed))

    @staticmethod
    def _format_structured_node(node: object, depth: int = 1) -> list[str]:
        """Format nested mappings and sequences as hierarchical Markdown."""
        lines: list[str] = []
        indent = "  " * (depth - 1)

        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    lines.append(f"{indent}- **{key}**:")
                    lines.extend(
                        DocumentExtractor._format_structured_node(value, depth + 1)
                    )
                else:
                    lines.append(f"{indent}- **{key}**: {value}")
        elif isinstance(node, list):
            for value in node:
                if isinstance(value, (dict, list)):
                    lines.append(f"{indent}-")
                    lines.extend(
                        DocumentExtractor._format_structured_node(value, depth + 1)
                    )
                else:
                    lines.append(f"{indent}- {value}")
        else:
            lines.append(f"{indent}- {node}")
        return lines

    @staticmethod
    def _strip_xml_namespace(tag: str) -> str:
        """Return a readable XML tag without namespace URI or prefix boilerplate."""
        return tag.rsplit("}", 1)[-1].split(":", 1)[-1]

    @classmethod
    def _extract_xml(cls, file_bytes: bytes) -> str:
        """Render XML elements, attributes, and text nodes as indented Markdown."""
        root = ET.fromstring(file_bytes)
        lines: list[str] = []

        def walk(element: ET.Element, depth: int) -> None:
            indent = "  " * depth
            tag = cls._strip_xml_namespace(element.tag)
            attributes = ", ".join(
                f"{cls._strip_xml_namespace(key)}={value}"
                for key, value in element.attrib.items()
            )
            suffix = f" ({attributes})" if attributes else ""
            text = (element.text or "").strip()
            value = f": {text}" if text else ""
            lines.append(f"{indent}- **{tag}**{suffix}{value}")
            for child in element:
                walk(child, depth + 1)
                tail = (child.tail or "").strip()
                if tail:
                    lines.append(f"{indent}  - {tail}")

        walk(root, 0)
        return "\n".join(lines)

    @staticmethod
    def _extract_yaml(file_bytes: bytes) -> str:
        """Safely parse YAML and flatten it into hierarchical Markdown lists."""
        import yaml

        parsed = yaml.safe_load(file_bytes.decode("utf-8", errors="ignore"))
        return "\n".join(DocumentExtractor._format_structured_node(parsed))

    @staticmethod
    def _extract_jsonl(file_bytes: bytes) -> str:
        """Render each non-empty JSON Lines record as an independent Markdown block."""
        records: list[str] = []
        text = file_bytes.decode("utf-8", errors="ignore")
        for line_number, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            parsed = json.loads(line)
            formatted = "\n".join(DocumentExtractor._format_structured_node(parsed))
            records.append(f"## Record {line_number}\n\n{formatted}")
        return "\n\n".join(records)

    @staticmethod
    def _message_body(message: Message) -> str:
        """Extract readable plain text, falling back to sanitized HTML content."""
        plain_parts: list[str] = []
        html_parts: list[str] = []
        parts = message.walk() if message.is_multipart() else [message]
        for part in parts:
            if part.get_content_disposition() == "attachment":
                continue
            content_type = part.get_content_type()
            if content_type not in ("text/plain", "text/html"):
                continue
            try:
                if hasattr(part, "get_content"):
                    content = part.get_content()
                else:
                    payload = part.get_payload(decode=True) or b""
                    charset = part.get_content_charset() or "utf-8"
                    content = payload.decode(charset, errors="replace")
            except (LookupError, UnicodeDecodeError):
                payload = part.get_payload(decode=True) or b""
                content = payload.decode("utf-8", errors="ignore")
            if not isinstance(content, str) or not content.strip():
                continue
            if content_type == "text/plain":
                plain_parts.append(content.strip())
            else:
                parser = _HTMLTextExtractor()
                parser.feed(content)
                html_parts.append(parser.get_text())
        return "\n\n".join(plain_parts or html_parts)

    @classmethod
    def _format_email(cls, message: Message, heading: str | None = None) -> str:
        """Format selected email headers and message body as Markdown."""
        lines = [heading] if heading else []
        for header in ("Subject", "From", "To", "Date"):
            value = message.get(header)
            if value:
                lines.append(f"- **{header}**: {value}")
        body = cls._message_body(message)
        if body:
            lines.extend(("", body))
        return "\n".join(lines)

    @classmethod
    def _extract_eml(cls, file_bytes: bytes) -> str:
        """Extract standard email headers and readable MIME body content."""
        message = BytesParser(policy=policy.default).parsebytes(file_bytes)
        return cls._format_email(message)

    @staticmethod
    def _extract_msg(file_bytes: bytes) -> str:
        """Extract Outlook message metadata and body through extract-msg."""
        import extract_msg

        temp_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".msg", delete=False) as temp_file:
                temp_file.write(file_bytes)
                temp_path = temp_file.name
            message = extract_msg.openMsg(temp_path)
            try:
                fields = (
                    ("Subject", getattr(message, "subject", None)),
                    ("From", getattr(message, "sender", None)),
                    ("To", getattr(message, "to", None)),
                    ("Date", getattr(message, "date", None)),
                )
                lines = [f"- **{name}**: {value}" for name, value in fields if value]
                body = getattr(message, "body", None) or getattr(
                    message, "htmlBody", None
                )
                if isinstance(body, bytes):
                    body = body.decode("utf-8", errors="ignore")
                if body:
                    lines.extend(("", str(body).strip()))
                attachments = getattr(message, "attachments", None) or []
                names = [
                    getattr(item, "longFilename", None)
                    or getattr(item, "shortFilename", None)
                    for item in attachments
                ]
                names = [name for name in names if name]
                if names:
                    lines.extend(
                        ("", "### Attachments", *(f"- {name}" for name in names))
                    )
                return "\n".join(lines)
            finally:
                message.close()
        finally:
            if temp_path:
                Path(temp_path).unlink(missing_ok=True)

    @classmethod
    def _extract_mbox(cls, file_bytes: bytes) -> str:
        """Parse an mbox and render messages in chronological order."""
        temp_path: str | None = None
        box: mailbox.mbox | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".mbox", delete=False) as temp_file:
                temp_file.write(file_bytes)
                temp_path = temp_file.name
            box = mailbox.mbox(temp_path, create=False)
            messages = list(box)

            def message_date(message: Message) -> datetime:
                try:
                    parsed = parsedate_to_datetime(message.get("Date", ""))
                    if parsed is None:
                        raise ValueError
                    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
                except (TypeError, ValueError, OverflowError):
                    return datetime.max.replace(tzinfo=UTC)

            messages.sort(key=message_date)
            return "\n\n".join(
                cls._format_email(message, f"## Message {index}")
                for index, message in enumerate(messages, 1)
            )
        finally:
            if box is not None:
                box.close()
            if temp_path:
                Path(temp_path).unlink(missing_ok=True)

    @staticmethod
    def _extract_sql(file_bytes: bytes) -> str:
        """Wrap SQL in Markdown and summarize detected statements and comments."""
        sql = file_bytes.decode("utf-8", errors="ignore").strip()
        comments = [
            (line_match.group(1) or line_match.group(2) or "").strip()
            for line_match in re.finditer(
                r"--\s*(.*)$|/\*([\s\S]*?)\*/", sql, re.MULTILINE
            )
        ]
        statement_types = re.findall(
            r"\b(CREATE\s+TABLE|ALTER\s+TABLE|DROP\s+TABLE|INSERT\s+INTO|UPDATE|DELETE\s+FROM|SELECT)\b",
            sql,
            re.IGNORECASE,
        )
        descriptions = [
            f"- **Statement**: {statement.upper()}" for statement in statement_types
        ]
        descriptions.extend(
            f"- **Comment**: {comment}" for comment in comments if comment
        )
        overview = "\n".join(descriptions) or "- **Statement**: SQL script"
        return f"## SQL Overview\n\n{overview}\n\n```sql\n{sql}\n```"

    @staticmethod
    def _extract_xls(file_bytes: bytes) -> str:
        """Convert legacy Excel workbook sheets into Markdown tables."""
        import xlrd

        workbook = xlrd.open_workbook(file_contents=file_bytes)
        sheets: list[str] = []
        for sheet in workbook.sheets():
            rows = [
                [
                    str(sheet.cell_value(row, column)).strip()
                    for column in range(sheet.ncols)
                ]
                for row in range(sheet.nrows)
            ]
            rows = [row for row in rows if any(row)]
            if not rows:
                continue
            headers = rows[0]
            lines = [
                f"# Sheet: {sheet.name}",
                "| " + " | ".join(headers) + " |",
                "| " + " | ".join(["---"] * len(headers)) + " |",
            ]
            for row in rows[1:]:
                padded = row + [""] * (len(headers) - len(row))
                lines.append("| " + " | ".join(padded[: len(headers)]) + " |")
            sheets.append("\n".join(lines))
        return "\n\n".join(sheets)

    @staticmethod
    def _extract_pptx(file_bytes: bytes) -> str:
        """Extract PowerPoint text slide-by-slide while preserving bullet levels."""
        from pptx import Presentation

        presentation = Presentation(io.BytesIO(file_bytes))
        slides: list[str] = []
        for index, slide in enumerate(presentation.slides, 1):
            title_shape = slide.shapes.title
            title = (
                title_shape.text.strip()
                if title_shape and title_shape.text
                else "Untitled"
            )
            lines = [f"## Slide {index}: {title}"]
            for shape in slide.shapes:
                if shape is title_shape or not getattr(shape, "has_text_frame", False):
                    continue
                for paragraph in shape.text_frame.paragraphs:
                    text = paragraph.text.strip()
                    if text:
                        lines.append(f"{'  ' * paragraph.level}- {text}")
            slides.append("\n".join(lines))
        return "\n\n".join(slides)
