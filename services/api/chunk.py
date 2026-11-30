"""Chunking with source metadata. Paragraph-aware splits, ~900 chars with
~120 overlap. Section = nearest preceding markdown heading (or the xlsx
sheet line); retrieval and citations carry {file, section} so every
answer can name where a claim came from."""
import re

MAX_CHARS = 900
OVERLAP = 120


def _sections(text):
    """Yield (section_title, block) pairs split on markdown headings."""
    section, buf = "", []
    for line in text.splitlines():
        m = re.match(r"^#{1,4}\s+(.*)", line)
        if m:
            if buf:
                yield section, "\n".join(buf)
            section, buf = m.group(1).strip(), [line]
        else:
            buf.append(line)
    if buf:
        yield section, "\n".join(buf)


def chunk_text(filename, text):
    chunks = []
    for section, block in _sections(text):
        block = block.strip()
        if not block:
            continue
        start = 0
        while start < len(block):
            piece = block[start:start + MAX_CHARS]
            if piece.strip():
                chunks.append({
                    "file": filename,
                    "section": section,
                    "idx": len(chunks),
                    "text": piece.strip(),
                })
            if start + MAX_CHARS >= len(block):
                break
            start += MAX_CHARS - OVERLAP
    return chunks
