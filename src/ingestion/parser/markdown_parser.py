import re
from pydantic import BaseModel


class MarkdownChunk(BaseModel):
    header_path: str
    content: str
    chunk_index: int


class StructuralMarkdownParser:
    """Markdown parser that preserves H1, H2, and H3 headers inside vector chunks."""

    def __init__(self, target_chunk_size: int = 600, overlap: int = 100) -> None:
        self.target_chunk_size = target_chunk_size
        self.overlap = overlap

    def parse(self, markdown_text: str) -> list[MarkdownChunk]:
        """Parses Markdown text, tracking H1/H2/H3 headers and returning contextual chunks."""
        if not markdown_text.strip():
            return []

        lines = markdown_text.splitlines()
        header_stack: dict[int, str] = {}  # Map level (1, 2, 3) to header title
        sections: list[tuple[str, str]] = []  # List of (header_path, content_text)
        current_section_lines: list[str] = []

        for line in lines:
            header_match = re.match(r"^(#{1,3})\s+(.+)$", line.strip())
            if header_match:
                # Flush previous accumulated section
                if current_section_lines:
                    header_path = self._build_header_path(header_stack)
                    sections.append((header_path, "\n".join(current_section_lines)))
                    current_section_lines = []

                level = len(header_match.group(1))
                title = header_match.group(2).strip()

                # Update header stack and clear deeper header levels
                header_stack[level] = title
                for l in list(header_stack.keys()):
                    if l > level:
                        del header_stack[l]
            else:
                current_section_lines.append(line)

        # Flush final section
        if current_section_lines:
            header_path = self._build_header_path(header_stack)
            sections.append((header_path, "\n".join(current_section_lines)))

        # Chunk accumulated sections into target chunk sizes
        chunks: list[MarkdownChunk] = []
        global_chunk_index = 0

        for header_path, section_text in sections:
            section_text = section_text.strip()
            if not section_text:
                continue

            sub_chunks = self._chunk_text(section_text)
            for sub_text in sub_chunks:
                # Prepend header path context to chunk content
                contextual_content = (
                    f"[Header Context: {header_path}]\n\n{sub_text}"
                    if header_path
                    else sub_text
                )
                chunks.append(
                    MarkdownChunk(
                        header_path=header_path,
                        content=contextual_content,
                        chunk_index=global_chunk_index,
                    )
                )
                global_chunk_index += 1

        return chunks

    def _build_header_path(self, header_stack: dict[int, str]) -> str:
        sorted_levels = sorted(header_stack.keys())
        return " > ".join(header_stack[l] for l in sorted_levels)

    def _chunk_text(self, text: str) -> list[str]:
        if len(text) <= self.target_chunk_size:
            return [text]

        paragraphs = text.split("\n\n")
        chunks: list[str] = []
        current_chunk: list[str] = []
        current_len = 0

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            if current_len + len(para) > self.target_chunk_size and current_chunk:
                chunks.append("\n\n".join(current_chunk))
                current_chunk = [para]
                current_len = len(para)
            else:
                current_chunk.append(para)
                current_len += len(para)

        if current_chunk:
            chunks.append("\n\n".join(current_chunk))

        return chunks