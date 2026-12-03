from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.db import get_db
from app.models.core import Item, Topic
from app.schemas.notes import NoteAskIn, NoteAskOut, NoteChunkOut, NoteUploadOut
from app.services.embeddings import embed_one
from app.services.llm import chat as llm_chat
from app.services.pdf_ingest import ingest_pdf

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
