from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import agent, bugs, cp, dashboard, flashcards, notes, sessions

app = FastAPI(
    title="Study + CP Brain",
    description="Personal study system for competitive programming, ML, and college courses.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(notes.router)
app.include_router(flashcards.router)
app.include_router(cp.router)
app.include_router(sessions.router)
app.include_router(bugs.router)
app.include_router(dashboard.router)
app.include_router(agent.router)


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok"}
