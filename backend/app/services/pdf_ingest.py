from dataclasses import dataclass
import io
import re
import unicodedata
from typing import Callable

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Item
from app.services.embeddings import embed

_WHITESPACE_RE = re.compile(r"\s+")
_UNPRINTABLE_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd\ue000-\uf8ff]+")
_LIGATURES = str.maketrans(
    {
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
        "\u2217": "*",
        "\u2044": "/",
        "\u2212": "-",
        # Cambria Math / Word PDF ToUnicode CMap artifacts
        "\u0b35": "_1",
        "\u0b36": "_2",
        "\u0b37": "_3",
        "\u0b38": "_4",
        "\u0b39": "5",
        "\u0b3c": "8",
        "\u0b3f": "-",
        "\u0be6": "_s",
        "\u0be7": "_1",
        "\u0be8": "_2",
        "\u0be9": "_3",
        "\u0bea": "_4",
        "\u0beb": "5",
        "\u0bee": "8",
        "\u0bb8": "_s",
        "\u0bbf": "-",
        "\u0d6b": "(",
        "\u0d6f": ")",
        "\u11f1": "'",
    }
)


def clean_pdf_text(raw: str) -> str:
    """Normalize math Unicode, ligatures, PDF glyph boxes, and whitespace."""
    text = unicodedata.normalize("NFKC", raw)
    text = text.translate(_LIGATURES)
    text = _UNPRINTABLE_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


@dataclass(frozen=True)
class Chunk:
    page: int
    chunk_index: int
    text: str


def extract_pages(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Extract normalized non-empty text per 1-indexed page from PDF bytes."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages: list[tuple[int, str]] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        cleaned = clean_pdf_text(raw)
        if cleaned:
            pages.append((idx, cleaned))
    return pages


def chunk_pages(
    pages: list[tuple[int, str]],
    chunk_size: int = 500,
    overlap: int = 50,
) -> list[Chunk]:
    """Split each page into overlapping word-window chunks, preserving page numbers."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size")

    step = chunk_size - overlap
    chunks: list[Chunk] = []

    for page_num, text in pages:
        words = text.split()
        if not words:
            continue
        chunk_idx = 0
        for start in range(0, len(words), step):
            window = words[start : start + chunk_size]
            chunks.append(
                Chunk(page=page_num, chunk_index=chunk_idx, text=" ".join(window))
            )
            chunk_idx += 1
            if start + chunk_size >= len(words):
                break

    return chunks


def ingest_pdf(
    db: Session,
    *,
    filename: str,
    pdf_bytes: bytes,
    topic_id: int | None = None,
    chunk_size: int = 500,
    overlap: int = 50,
    embed_fn: Callable[[list[str]], list[list[float]]] = embed,
) -> list[Item]:
    """Extract, chunk, embed, and store PDF chunks in the items table."""
    pages = extract_pages(pdf_bytes)
    chunks = chunk_pages(pages, chunk_size=chunk_size, overlap=overlap)
    if not chunks:
        return []

    vectors = embed_fn([c.text for c in chunks])
    ext_ids = [f"{filename}:p{c.page}:c{c.chunk_index}" for c in chunks]

    existing = {
        row.external_id: row
        for row in db.scalars(
            select(Item).where(Item.source == filename, Item.external_id.in_(ext_ids))
        )
    }

    stored: list[Item] = []
    for chunk, vec, ext_id in zip(chunks, vectors, ext_ids, strict=True):
        item = existing.get(ext_id)
        if item is None:
            item = Item(
                type="note_chunk",
                topic_id=topic_id,
                title=f"{filename} (p.{chunk.page})",
                content=chunk.text,
                source=filename,
                external_id=ext_id,
                page=chunk.page,
                embedding=vec,
            )
            db.add(item)
        else:
            item.topic_id = topic_id
            item.content = chunk.text
            item.embedding = vec
        stored.append(item)

    db.commit()
    for item in stored:
        db.refresh(item)
    return stored
