import pytest
from src.ingestion.parser.markdown_parser import StructuralMarkdownParser


def test_parser_preserves_h1_h2_h3_hierarchy():
    sample_markdown = """# Company Policy

Welcome to our knowledge base.

## Refund Policy

Refunds are processed within 14 business days.

### Edge Cases

For damaged goods, contact support immediately.
"""
    parser = StructuralMarkdownParser()
    chunks = parser.parse(sample_markdown)

    assert len(chunks) > 0

    # Check header context in first section
    assert "[Header Context: Company Policy]" in chunks[0].content
    assert "Welcome to our knowledge base." in chunks[0].content

    # Check header context in H2 section
    refund_chunk = next(c for c in chunks if "Refund Policy" in c.content)
    assert "[Header Context: Company Policy > Refund Policy]" in refund_chunk.content

    # Check header context in H3 section
    edge_chunk = next(c for c in chunks if "Edge Cases" in c.content)
    assert (
        "[Header Context: Company Policy > Refund Policy > Edge Cases]"
        in edge_chunk.content
    )


def test_parser_handles_empty_markdown():
    parser = StructuralMarkdownParser()
    chunks = parser.parse("")
    assert chunks == []