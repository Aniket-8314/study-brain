import { FormEvent, useEffect, useRef, useState } from "react";
import { apiFetch, getApiKey } from "../api/client";
import type {
  Flashcard,
  LibrarySource,
  NoteAskOut,
  NoteChunk,
  NoteUploadOut,
} from "../api/types";
import MarkdownMath from "../components/MarkdownMath";

export default function NotesPage() {
  const [file, setFile] = useState<File | null>(null);
  const [topicName, setTopicName] = useState("");
  const [domain, setDomain] = useState<"college" | "ml" | "cp" | "dev">("college");
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const [question, setQuestion] = useState("");
  const [askResult, setAskResult] = useState<NoteAskOut | null>(null);
  const [asking, setAsking] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [chunks, setChunks] = useState<NoteChunk[]>([]);
  const [searching, setSearching] = useState(false);
  const [cardNotice, setCardNotice] = useState<Record<number, string>>({});
  const [importTitle, setImportTitle] = useState("");
  const [importSource, setImportSource] = useState<"chatgpt" | "claude" | "gemini" | "markdown">("chatgpt");
  const [importText, setImportText] = useState("");
  const [importing, setImporting] = useState(false);
  const [copiedCtx, setCopiedCtx] = useState(false);
  const [library, setLibrary] = useState<LibrarySource[]>([]);
  const [viewingSource, setViewingSource] = useState<string | null>(null);
  const [sourceChunks, setSourceChunks] = useState<NoteChunk[]>([]);
  const [error, setError] = useState<string | null>(null);
  const sliderRef = useRef<HTMLDivElement | null>(null);

  async function loadLibrary() {
    try {
      const list = await apiFetch<LibrarySource[]>("/notes/library");
      setLibrary(list);
    } catch {
      // ignore if key not set yet
    }
  }

  useEffect(() => {
    loadLibrary();
  }, []);

  async function openSource(src: string) {
    setError(null);
    try {
      const list = await apiFetch<NoteChunk[]>(
        `/notes/source?source=${encodeURIComponent(src)}`
      );
      setViewingSource(src);
      setSourceChunks(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load note");
    }
  }

  async function openOriginalPdf(filename: string) {
    setError(null);
    try {
      const base = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
      const res = await fetch(
        `${base}/notes/pdf?filename=${encodeURIComponent(filename)}`,
        { headers: { "X-API-Key": getApiKey() } }
      );
      if (!res.ok) throw new Error(`PDF not found locally (${res.status})`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open PDF");
    }
  }

  async function deleteSource(src: string) {
    setError(null);
    try {
      await apiFetch(`/notes/source?source=${encodeURIComponent(src)}`, {
        method: "DELETE",
      });
      if (viewingSource === src) {
        setViewingSource(null);
        setSourceChunks([]);
      }
      await loadLibrary();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  function slideChunks(dir: -1 | 1) {
    if (!sliderRef.current) return;
    const width = sliderRef.current.clientWidth * 0.8;
    sliderRef.current.scrollBy({ left: dir * width, behavior: "smooth" });
  }

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError(null);
    setUploadStatus(null);
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      if (topicName.trim()) form.append("topic_name", topicName.trim());
      form.append("domain", domain);

      const res = await apiFetch<NoteUploadOut>("/notes/upload", {
        method: "POST",
        body: form,
      });
      setUploadStatus(`Uploaded ${res.filename}: ${res.chunks_created} chunks indexed.`);
      await loadLibrary();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setError(null);
    setAsking(true);
    try {
      const res = await apiFetch<NoteAskOut>("/notes/ask", {
        method: "POST",
        body: JSON.stringify({ question: question.trim(), top_k: 5 }),
      });
      setAskResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ask failed");
    } finally {
      setAsking(false);
    }
  }

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setError(null);
    setSearching(true);
    try {
      const res = await apiFetch<NoteChunk[]>(
        `/notes/search?q=${encodeURIComponent(searchQuery.trim())}&limit=5`
      );
      setChunks(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  }

  async function handleMakeCards(itemId: number) {
    setError(null);
    setCardNotice((prev) => ({ ...prev, [itemId]: "Generating..." }));
    try {
      const cards = await apiFetch<Flashcard[]>("/flashcards/generate", {
        method: "POST",
        body: JSON.stringify({ item_id: itemId, count: 4 }),
      });
      setCardNotice((prev) => ({
        ...prev,
        [itemId]: `${cards.length} flashcards ready in Review!`,
      }));
    } catch (err) {
      setCardNotice((prev) => ({ ...prev, [itemId]: "Failed" }));
      setError(err instanceof Error ? err.message : "Card generation failed");
    }
  }

  async function handleImportText(e: FormEvent) {
    e.preventDefault();
    if (!importTitle.trim() || !importText.trim()) return;
    setError(null);
    setUploadStatus(null);
    setImporting(true);
    try {
      const res = await apiFetch<NoteUploadOut>("/notes/import-text", {
        method: "POST",
        body: JSON.stringify({
          title: importTitle.trim(),
          content: importText.trim(),
          source: importSource,
          topic_name: topicName.trim() || null,
          domain,
        }),
      });
      setUploadStatus(`Imported ${res.filename}: ${res.chunks_created} chunks indexed.`);
      setImportTitle("");
      setImportText("");
      await loadLibrary();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setImporting(false);
    }
  }

  function handleCopyContext() {
    if (!askResult) return;
    const ctx = askResult.citations
      .map((c) => `[${c.source ?? "note"} p.${c.page ?? "?"}]\n${c.content}`)
      .join("\n\n---\n\n");
    const prompt = `Here are excerpts from my study notes:\n\n${ctx}\n\nMy question: ${question}`;
    navigator.clipboard.writeText(prompt);
    setCopiedCtx(true);
    setTimeout(() => setCopiedCtx(false), 2000);
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {/* Upload PDF */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <h2 className="text-base font-semibold text-slate-100 mb-3">Upload PDF Notes</h2>
        <form onSubmit={handleUpload} className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-xs text-slate-400 mb-1">PDF File</label>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="text-sm text-slate-300 file:mr-3 file:rounded-md file:border-0 file:bg-slate-800 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-200 hover:file:bg-slate-700"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Topic (optional)</label>
            <input
              type="text"
              placeholder="e.g. Linear Algebra"
              value={topicName}
              onChange={(e) => setTopicName(e.target.value)}
              className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Domain</label>
            <select
              value={domain}
              onChange={(e) => setDomain(e.target.value as typeof domain)}
              className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            >
              <option value="college">College</option>
              <option value="ml">ML</option>
              <option value="cp">CP</option>
              <option value="dev">Dev</option>
            </select>
          </div>
          <button
            type="submit"
            disabled={!file || uploading}
            className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
          >
            {uploading ? "Indexing..." : "Upload & Index"}
          </button>
        </form>
        {uploadStatus && (
          <p className="mt-3 text-sm text-emerald-400">{uploadStatus}</p>
        )}
      </section>

      {/* Import AI Chat / Markdown Note */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <h2 className="text-base font-semibold text-slate-100 mb-3">
          Import ChatGPT / Claude / Gemini Note
        </h2>
        <form onSubmit={handleImportText} className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <select
              value={importSource}
              onChange={(e) => setImportSource(e.target.value as typeof importSource)}
              className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            >
              <option value="chatgpt">ChatGPT</option>
              <option value="claude">Claude</option>
              <option value="gemini">Gemini</option>
              <option value="markdown">Markdown</option>
            </select>
            <input
              type="text"
              placeholder="Note title (e.g. Transformer Self-Attention)"
              value={importTitle}
              onChange={(e) => setImportTitle(e.target.value)}
              className="flex-1 min-w-52 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <button
              type="submit"
              disabled={importing || !importTitle.trim() || !importText.trim()}
              className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
            >
              {importing ? "Indexing..." : "Index into Brain"}
            </button>
          </div>
          <textarea
            rows={4}
            placeholder="Paste an explanation, derivation, or summary from ChatGPT, Claude, or Gemini..."
            value={importText}
            onChange={(e) => setImportText(e.target.value)}
            className="w-full px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
          />
        </form>
      </section>

      {/* Ask Notes (RAG) */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <h2 className="text-base font-semibold text-slate-100 mb-3">
          Ask Your Notes (with Citations)
        </h2>
        <form onSubmit={handleAsk} className="flex gap-2">
          <input
            type="text"
            placeholder="Ask a question about your uploaded PDFs..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            className="flex-1 px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 focus:outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            className="px-4 py-2 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
          >
            {asking ? "Thinking..." : "Ask"}
          </button>
        </form>

        {askResult && (
          <div className="mt-4 space-y-3">
            <div className="rounded-lg bg-slate-950/70 border border-slate-800 p-4 text-sm text-slate-200">
              <MarkdownMath content={askResult.answer} />
            </div>
            {askResult.citations.length > 0 && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
                    Sources
                  </p>
                  <button
                    type="button"
                    onClick={handleCopyContext}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-indigo-300"
                  >
                    {copiedCtx ? "Copied!" : "Copy Context for Claude/GPT"}
                  </button>
                </div>
                {askResult.citations.map((c) => (
                  <details
                    key={c.id}
                    className="rounded-lg border border-slate-800 bg-slate-950/40 px-3 py-2 text-xs text-slate-300"
                  >
                    <summary className="cursor-pointer font-medium text-indigo-300">
                      [{c.source ?? "note"} p.{c.page ?? "?"}]{" "}
                      {c.score !== null && (
                        <span className="text-slate-500 ml-1">
                          similarity {c.score}
                        </span>
                      )}
                    </summary>
                    <p className="mt-2 text-slate-400 leading-relaxed">{c.content}</p>
                  </details>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      {/* Semantic Search + Generate Flashcards */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <h2 className="text-base font-semibold text-slate-100 mb-3">
          Search Chunks & Generate Flashcards
        </h2>
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search concepts across your notes..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="flex-1 px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 focus:outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            disabled={searching || !searchQuery.trim()}
            className="px-4 py-2 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sm font-medium text-slate-100"
          >
            {searching ? "Searching..." : "Search"}
          </button>
        </form>

        {chunks.length > 0 && (
          <div className="mt-4 space-y-2">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>{chunks.length} matching chunk(s) — slide horizontally</span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => slideChunks(-1)}
                  className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200"
                >
                  ← Prev
                </button>
                <button
                  type="button"
                  onClick={() => slideChunks(1)}
                  className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200"
                >
                  Next →
                </button>
              </div>
            </div>

            <div
              ref={sliderRef}
              className="flex gap-4 overflow-x-auto snap-x snap-mandatory pb-2"
            >
              {chunks.map((c, idx) => (
                <div
                  key={c.id}
                  className="min-w-[88%] md:min-w-[75%] snap-center rounded-lg border border-slate-800 bg-slate-950/60 p-4 flex flex-col gap-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-indigo-300">
                      #{idx + 1} · {c.source ?? "note"} · p.{c.page ?? "?"}
                      {c.score !== null && (
                        <span className="text-slate-500 ml-2">
                          sim {c.score}
                        </span>
                      )}
                    </span>
                    <div className="flex items-center gap-2">
                      {cardNotice[c.id] && (
                        <span className="text-xs text-emerald-400">
                          {cardNotice[c.id]}
                        </span>
                      )}
                      <button
                        onClick={() => handleMakeCards(c.id)}
                        className="px-3 py-1 rounded bg-indigo-600/90 hover:bg-indigo-500 text-xs font-medium text-white"
                      >
                        Generate Flashcards
                      </button>
                    </div>
                  </div>
                  <div className="max-h-64 overflow-y-auto pr-2 text-sm text-slate-200 leading-relaxed whitespace-pre-wrap">
                    {c.content}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Saved Notes Library ("See It Again") */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-100">
            Saved Notes Library ({library.length})
          </h2>
          <button
            type="button"
            onClick={loadLibrary}
            className="text-xs text-indigo-300 hover:underline"
          >
            Refresh
          </button>
        </div>

        {library.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {library.map((item) => (
              <div
                key={item.source}
                className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs ${
                  viewingSource === item.source
                    ? "border-indigo-500 bg-indigo-600/20 text-indigo-200"
                    : "border-slate-800 bg-slate-950/60 text-slate-300"
                }`}
              >
                <button
                  type="button"
                  onClick={() => openSource(item.source)}
                  className="hover:text-white font-medium"
                >
                  {item.source} ({item.chunks})
                </button>
                <button
                  type="button"
                  onClick={() => deleteSource(item.source)}
                  className="text-slate-500 hover:text-rose-400"
                  title="Delete"
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-400">
            No saved PDFs, AI notes, or YouTube summaries yet.
          </p>
        )}

        {viewingSource && sourceChunks.length > 0 && (
          <div className="mt-3 rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-3 max-h-96 overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span className="text-xs font-semibold text-indigo-300">
                Viewing: {viewingSource}
              </span>
              <div className="flex items-center gap-3">
                {viewingSource.toLowerCase().endsWith(".pdf") && (
                  <button
                    type="button"
                    onClick={() => openOriginalPdf(viewingSource)}
                    className="text-xs text-emerald-400 hover:underline"
                  >
                    Open Original PDF ↗
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setViewingSource(null)}
                  className="text-xs text-slate-400 hover:text-slate-200"
                >
                  Close
                </button>
              </div>
            </div>
            {sourceChunks.map((c) => (
              <div key={c.id} className="space-y-1 border-b border-slate-800/60 pb-3 last:border-0">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] text-slate-500">
                    Part / Page {c.page ?? "?"}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleMakeCards(c.id)}
                    className="px-2 py-0.5 rounded bg-indigo-600/80 hover:bg-indigo-500 text-[11px] text-white"
                  >
                    Generate Flashcards
                  </button>
                </div>
                <div className="text-sm text-slate-200">
                  <MarkdownMath content={c.content} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
