from pathlib import Path
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.db import get_db
from app.models.core import Item, Topic
from app.schemas.notes import NoteAskIn, NoteAskOut, NoteChunkOut, NoteUploadOut
from app.services.embeddings import embed, embed_one
from app.services.llm import chat as llm_chat
from app.services.pdf_ingest import chunk_pages, ingest_pdf

router = APIRouter(
    prefix="/notes",
    tags=["notes"],
    dependencies=[Depends(verify_token)],
)

_RAG_SYSTEM = (
    "You are a clear, precise study tutor. Answer ONLY using the provided context excerpts. "
    "Structure your explanation cleanly with short paragraphs or bullet points, and cite every claim inline using [filename p.N]. "
    "Format all mathematical expressions in valid LaTeX: use $...$ for inline math and $$...$$ on its own line for display equations, "
    "preserving the exact variables, subscripts, and operators from the notes. "
    "If the context does not contain enough information, say so clearly."
)

PDF_STORAGE_DIR = Path(__file__).resolve().parents[3] / "data" / "pdfs"


def _safe_pdf_path(filename: str) -> Path:
    return PDF_STORAGE_DIR / Path(filename).name


def _resolve_topic_id(
    db: Session,
    topic_id: int | None,
    topic_name: str | None,
    domain: str,
) -> int | None:
    if topic_id is not None:
        return topic_id
    if not topic_name:
        return None
    name = topic_name.strip()
    existing = db.scalar(
        select(Topic).where(Topic.name == name, Topic.domain == domain)
    )
    if existing is not None:
        return existing.id
    topic = Topic(name=name, domain=domain)
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return topic.id


def _search_chunks(
    db: Session, query: str, topic_id: int | None, limit: int
) -> list[NoteChunkOut]:
    vec = embed_one(query)
    distance = Item.embedding.cosine_distance(vec).label("distance")
    stmt = (
        select(Item, distance)
        .where(Item.type == "note_chunk", Item.embedding.is_not(None))
        .order_by(distance.asc())
        .limit(limit)
    )
    if topic_id is not None:
        stmt = stmt.where(Item.topic_id == topic_id)

    rows = db.execute(stmt).all()
    return [
        NoteChunkOut(
            id=item.id,
            title=item.title,
            content=item.content,
            source=item.source,
            page=item.page,
            topic_id=item.topic_id,
            score=round(1.0 - float(dist), 4),
        )
        for item, dist in rows
    ]


@router.post("/upload", response_model=NoteUploadOut)
async def upload_pdf(
    file: UploadFile = File(...),
    topic_id: int | None = Form(default=None),
    topic_name: str | None = Form(default=None),
    domain: str = Form(default="college"),
    db: Session = Depends(get_db),
) -> NoteUploadOut:
    """Upload a PDF, extract and chunk pages, embed locally, and store chunks."""
    filename = file.filename or "untitled.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    pdf_bytes = await file.read()
    PDF_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    _safe_pdf_path(filename).write_bytes(pdf_bytes)

    resolved_topic_id = _resolve_topic_id(db, topic_id, topic_name, domain)
    items = ingest_pdf(
        db,
        filename=filename,
        pdf_bytes=pdf_bytes,
        topic_id=resolved_topic_id,
    )
    return NoteUploadOut(
        filename=filename,
        chunks_created=len(items),
        topic_id=resolved_topic_id,
    )


class NoteImportTextIn(BaseModel):
    title: str = Field(min_length=1)
    content: str = Field(min_length=10)
    source: str = "ai_note"
    topic_name: str | None = None
    domain: str = "ml"


@router.post("/import-text", response_model=NoteUploadOut)
def import_text_note(
    payload: NoteImportTextIn,
    db: Session = Depends(get_db),
) -> NoteUploadOut:
    """Chunk, embed, and index pasted Markdown or ChatGPT/Claude/Gemini notes."""
    title = payload.title.strip()
    src = f"{payload.source.strip()}:{title}"
    resolved_topic_id = _resolve_topic_id(db, None, payload.topic_name, payload.domain)

    chunks = chunk_pages([(1, payload.content.strip())], chunk_size=400, overlap=40)
    if not chunks:
        return NoteUploadOut(filename=src, chunks_created=0, topic_id=resolved_topic_id)

    vecs = embed([c.text for c in chunks])
    for c, vec in zip(chunks, vecs, strict=True):
        db.add(
            Item(
                type="note_chunk",
                topic_id=resolved_topic_id,
                title=f"{title} (part {c.chunk_index + 1})",
                content=c.text,
                source=src,
                external_id=f"{src}:c{c.chunk_index}",
                page=c.chunk_index + 1,
                embedding=vec,
            )
        )
    db.commit()
    return NoteUploadOut(
        filename=src,
        chunks_created=len(chunks),
        topic_id=resolved_topic_id,
    )


@router.get("/search", response_model=list[NoteChunkOut])
def search_notes(
    q: str = Query(min_length=1),
    topic_id: int | None = Query(default=None),
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[NoteChunkOut]:
    """Semantic search over ingested note chunks."""
    return _search_chunks(db, q, topic_id, limit)


@router.post("/ask", response_model=NoteAskOut)
def ask_notes(
    payload: NoteAskIn,
    db: Session = Depends(get_db),
) -> NoteAskOut:
    """Answer a question from ingested notes with [file p.N] citations."""
    chunks = _search_chunks(db, payload.question, payload.topic_id, payload.top_k)
    if not chunks:
        return NoteAskOut(
            answer="No matching notes found yet. Upload a PDF first.",
            citations=[],
        )

    context_blocks = [
        f"[{c.source or 'note'} p.{c.page or '?'}]\n{c.content}" for c in chunks
    ]
    user_prompt = (
        "Context:\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nQuestion: {payload.question}"
    )
    answer = llm_chat(
        [{"role": "user", "content": user_prompt}],
        system=_RAG_SYSTEM,
        temperature=0.1,
    )
    return NoteAskOut(answer=answer, citations=chunks)


class LibrarySourceOut(BaseModel):
    source: str
    chunks: int
    topic_id: int | None = None
    summary: str | None = None


@router.get("/library", response_model=list[LibrarySourceOut])
def list_notes_library(db: Session = Depends(get_db)) -> list[LibrarySourceOut]:
    """List all uploaded PDFs, imported AI notes, and YouTube summaries."""
    rows = db.execute(
        select(
            Item.source,
            func.count(Item.id).label("cnt"),
            func.max(Item.topic_id).label("tid"),
            func.max(Item.answer).label("summary"),
        )
        .where(Item.type == "note_chunk", Item.source.is_not(None))
        .group_by(Item.source)
        .order_by(func.max(Item.created_at).desc())
    ).all()
    return [
        LibrarySourceOut(
            source=src,
            chunks=int(cnt),
            topic_id=tid,
            summary=summary,
        )
        for src, cnt, tid, summary in rows
    ]


@router.get("/source", response_model=list[NoteChunkOut])
def get_note_source(
    source: str = Query(min_length=1),
    db: Session = Depends(get_db),
) -> list[NoteChunkOut]:
    """Return all chunks for a saved source in page/part order."""
    items = db.scalars(
        select(Item)
        .where(Item.type == "note_chunk", Item.source == source)
        .order_by(Item.page.asc().nullsfirst(), Item.id.asc())
    ).all()
    return [
        NoteChunkOut(
            id=it.id,
            title=it.title,
            content=it.answer or it.content,
            source=it.source,
            page=it.page,
            topic_id=it.topic_id,
            score=None,
        )
        for it in items
    ]


@router.get("/pdf")
def get_saved_pdf(filename: str = Query(min_length=1)) -> FileResponse:
    """Serve the locally archived PDF file (never stored in Postgres or git)."""
    path = _safe_pdf_path(filename)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Local PDF file not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)


@router.delete("/source")
def delete_note_source(
    source: str = Query(min_length=1),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Delete all note chunks belonging to a source (and its local PDF if present)."""
    res = db.execute(
        delete(Item).where(Item.type == "note_chunk", Item.source == source)
    )
    db.commit()
    if source.lower().endswith(".pdf"):
        pdf_path = _safe_pdf_path(source)
        if pdf_path.is_file():
            pdf_path.unlink()
    return {"deleted": res.rowcount or 0}


_YT_ID_RE = re.compile(
    r"(?:v=|youtu\.be/|youtube\.com/(?:embed|shorts)/)([A-Za-z0-9_-]{11})"
)


def extract_youtube_id(url: str) -> str | None:
    match = _YT_ID_RE.search(url)
    return match.group(1) if match else None


class YouTubeTranscriptIn(BaseModel):
    url: str = Field(min_length=5)
    summarize: bool = True


class YouTubeTranscriptOut(BaseModel):
    video_id: str
    transcript: str
    summary: str | None = None


@router.post("/youtube-transcript", response_model=YouTubeTranscriptOut)
def fetch_youtube_transcript(
    payload: YouTubeTranscriptIn,
    db: Session = Depends(get_db),
) -> YouTubeTranscriptOut:
    """Fetch, cache, and index YouTube captions into pgvector, with optional summary."""
    video_id = extract_youtube_id(payload.url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL")

    cached = db.scalar(
        select(Item).where(
            Item.source == "yt_summary", Item.external_id == video_id
        )
    )
    if cached is not None and (not payload.summarize or cached.answer):
        return YouTubeTranscriptOut(
            video_id=video_id,
            transcript=cached.content,
            summary=cached.answer,
        )

    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        api = YouTubeTranscriptApi()
        if hasattr(api, "fetch"):
            try:
                snippets = api.fetch(video_id, languages=["en", "en-IN", "en-US", "hi"])
            except Exception:
                tlist = api.list(video_id)
                first = next(iter(tlist))
                snippets = first.fetch()
            text = " ".join(getattr(s, "text", str(s)) for s in snippets)
        else:
            snippets = YouTubeTranscriptApi.get_transcript(
                video_id, languages=["en", "en-IN", "en-US", "hi"]
            )
            text = " ".join(s["text"] for s in snippets)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Could not fetch transcript: {exc}"
        ) from exc

    cleaned = re.sub(r"\s+", " ", text).strip()

    # Index full transcript into pgvector so Notes Q&A can search the whole video
    yt_source = f"yt:{video_id}"
    chunks = chunk_pages([(1, cleaned)], chunk_size=400, overlap=40)
    if chunks:
        ext_ids = [f"{yt_source}:c{c.chunk_index}" for c in chunks]
        existing_ids = set(
            db.scalars(
                select(Item.external_id).where(
                    Item.source == yt_source, Item.external_id.in_(ext_ids)
                )
            )
        )
        new_chunks = [
            (c, eid) for c, eid in zip(chunks, ext_ids, strict=True) if eid not in existing_ids
        ]
        if new_chunks:
            vecs = embed([c.text for c, _ in new_chunks])
            for (c, eid), vec in zip(new_chunks, vecs, strict=True):
                db.add(
                    Item(
                        type="note_chunk",
                        title=f"YouTube {video_id} (part {c.chunk_index + 1})",
                        content=c.text,
                        source=yt_source,
                        external_id=eid,
                        page=c.chunk_index + 1,
                        embedding=vec,
                    )
                )

    summary = None
    if payload.summarize and cleaned:
        summary = llm_chat(
            [
                {
                    "role": "user",
                    "content": f"Summarize the key concepts from this lecture transcript in clear English:\n\n{cleaned[:12000]}",
                }
            ],
            system=(
                "You are a concise study tutor. Summarize in clear English (even if the transcript is in Hindi/Hinglish) "
                "using clean headings and bullet points. Only use LaTeX ($...$ / $$...$$) if the lecture actually contains "
                "mathematical equations—never invent formulas for purely conceptual topics."
            ),
            temperature=0.2,
        )

    if cached is None:
        db.add(
            Item(
                type="note_chunk",
                title=f"YouTube {video_id}",
                content=cleaned[:12000],
                answer=summary,
                source="yt_summary",
                external_id=video_id,
            )
        )
    else:
        cached.content = cleaned[:12000]
        if summary:
            cached.answer = summary

    db.commit()
    return YouTubeTranscriptOut(
        video_id=video_id,
        transcript=cleaned[:12000],
        summary=summary,
    )
