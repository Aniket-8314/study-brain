from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import cp, flashcards, notes

app = FastAPI(
    title="Study + CP Brain",
    description="Personal study system for competitive programming, ML, and college courses.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(notes.router)
app.include_router(flashcards.router)
app.include_router(cp.router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok"}
