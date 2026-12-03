# Study + CP Brain

A zero-cost personal study operating system for **competitive programming (Codeforces + LeetCode)**, **machine learning**, and **college courses** — built with **FastAPI**, **PostgreSQL + pgvector**, **React + Tailwind + KaTeX**, and **local ONNX embeddings**.

## Features

- **Dashboard:** Due flashcard count, active study streak, Codeforces rating, top weak topics, and a deterministic (zero-LLM-quota) daily study plan.
- **Notes RAG:** Upload PDFs with page-aware overlapping chunks, semantic search (`all-MiniLM-L6-v2` 384-dim via `fastembed`), Q&A with `[file p.N]` citations, and KaTeX math rendering.
- **Spaced Repetition Review:** SM-2 flashcard scheduling (`Again`, `Hard`, `Good`, `Easy`) with chunk-level LLM generation caching.
- **CP Brain:** Codeforces & LeetCode sync (plus manual problem logging), time-decayed weakness scoring, 6-week CSS-grid heatmap, similar/next-problem recommender, mistake tagger, post-contest upsolve queue, and random stress-test generator.
- **Study Room:** Embedded YouTube/website viewer with bookmarks alongside an Active Study Pad (`Notes → Flashcards`, `Feynman Check`, `Log Session`) and a header **Pomodoro Timer**.
- **AI Coach & Feynman Tutor:** Provider-agnostic tool-calling agent (Gemini + Groq fallback with 429 retry) and persistent chat memory.
- **Bug Journal & Snippet Vault:** Semantic search over saved bugs/snippets and aggregated CP mistake patterns.

## Tech Stack

| Layer | Choice |
| --- | --- |
| Backend | FastAPI, SQLAlchemy 2, Alembic, Pydantic Settings |
| Database | PostgreSQL 16 + `pgvector` (HNSW cosine index) |
| Embeddings | `fastembed` (`sentence-transformers/all-MiniLM-L6-v2`, 384-dim) |
| LLM | Gemini + Groq REST via `httpx` (429 backoff + fallback) |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, KaTeX |
| CI / Automation | GitHub Actions (`ci.yml` pytest, `sync.yml` nightly CF sync) |

## Quick Start (Local)

1. **Copy environment template:**
   ```powershell
   copy .env.example .env
   ```
   Fill in `API_KEY`, `GEMINI_API_KEY`, and/or `GROQ_API_KEY`.

2. **One-command launch (Windows PowerShell with Docker Desktop running):**
   ```powershell
   .\start.ps1
   ```
   Then open `http://localhost:5173`, paste your `API_KEY` in the top-right box, and click **Save**.

3. **Run tests:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest -v
   ```

## Free-Tier Deployment

1. **Database (Neon or Supabase free):** Create a Postgres DB, enable `vector` (`CREATE EXTENSION IF NOT EXISTS vector;`), and run `alembic upgrade head` against its `DATABASE_URL`.
2. **Backend (Render free):** Connect this repo using [render.yaml](render.yaml) / [backend/Dockerfile](backend/Dockerfile) and set `DATABASE_URL`, `API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`.
3. **Frontend (Vercel free):** Import `frontend/` (uses [frontend/vercel.json](frontend/vercel.json)) and set `VITE_API_URL` to your Render backend URL.
4. **Nightly Sync:** Add `STUDY_BRAIN_API_URL` and `STUDY_BRAIN_API_KEY` to your GitHub repository secrets for `.github/workflows/sync.yml`.
