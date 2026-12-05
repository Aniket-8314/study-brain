import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type { Flashcard, FlashcardGradeOut } from "../api/types";
import MarkdownMath from "../components/MarkdownMath";

const GRADES = [
  { label: "Again", quality: 1, cls: "bg-rose-600 hover:bg-rose-500" },
  { label: "Hard", quality: 3, cls: "bg-amber-600 hover:bg-amber-500" },
  { label: "Good", quality: 4, cls: "bg-emerald-600 hover:bg-emerald-500" },
  { label: "Easy", quality: 5, cls: "bg-sky-600 hover:bg-sky-500" },
] as const;

export default function ReviewPage() {
  const [cards, setCards] = useState<Flashcard[]>([]);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [loading, setLoading] = useState(true);
  const [lastGrade, setLastGrade] = useState<string | null>(null);
  const [quickText, setQuickText] = useState("");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadDue() {
    setLoading(true);
    setError(null);
    try {
      const due = await apiFetch<Flashcard[]>("/flashcards/due?limit=20");
      setCards(due);
      setIndex(0);
      setFlipped(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load due cards");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDue();
  }, []);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "TEXTAREA" || tag === "INPUT") return;
      if (!cards[index]) return;

      if (e.code === "Space") {
        e.preventDefault();
        setFlipped((f) => !f);
      } else if (flipped && ["1", "2", "3", "4"].includes(e.key)) {
        e.preventDefault();
        const grade = GRADES[Number(e.key) - 1];
        if (grade) handleGrade(grade.quality);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [cards, index, flipped]);

  async function handleGrade(quality: number) {
    const current = cards[index];
    if (!current) return;
    setError(null);
    try {
      const res = await apiFetch<FlashcardGradeOut>(
        `/flashcards/${current.id}/grade`,
        {
          method: "POST",
          body: JSON.stringify({ quality }),
        }
      );
      setLastGrade(
        `Scheduled next review in ${res.interval_days} day(s) (ease ${res.ease.toFixed(2)}).`
      );
      setFlipped(false);
      setIndex((i) => i + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Grade failed");
    }
  }

  async function handleQuickGenerate(e: FormEvent) {
    e.preventDefault();
    if (!quickText.trim()) return;
    setGenerating(true);
    setError(null);
    try {
      await apiFetch<Flashcard[]>("/flashcards/generate", {
        method: "POST",
        body: JSON.stringify({ text: quickText.trim(), count: 3 }),
      });
      setQuickText("");
      await loadDue();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setGenerating(false);
    }
  }

  const current = cards[index];

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {lastGrade && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {lastGrade}
        </div>
      )}

      <section className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-6 shadow-lg shadow-black/20">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-base font-semibold text-slate-100">
            Spaced Repetition Review
          </h2>
          <span className="text-xs px-2.5 py-0.5 rounded-full bg-slate-800 text-slate-300">
            {loading
              ? "Loading..."
              : current
              ? `Card ${index + 1} of ${cards.length} due`
              : "Queue complete"}
          </span>
        </div>

        {!loading && current ? (
          <div className="space-y-4">
            <div
              onClick={() => setFlipped((f) => !f)}
              className="cursor-pointer rounded-2xl border border-slate-700/80 bg-gradient-to-b from-slate-950/90 to-slate-900/80 p-8 min-h-56 flex flex-col justify-center items-center text-center shadow-inner hover:border-indigo-500/60"
            >
              <span className="text-[11px] uppercase tracking-wider text-slate-500 mb-3">
                {flipped ? "Answer (Back)" : "Prompt (Front) — click to flip"}
              </span>
              <div className="text-lg text-slate-100 max-w-xl">
                <MarkdownMath content={flipped ? current.back : current.front} />
              </div>
            </div>

            {!flipped ? (
              <div className="flex justify-center">
                <button
                  onClick={() => setFlipped(true)}
                  className="px-6 py-2 rounded-md bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white"
                >
                  Show Answer [Space]
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-4 gap-3">
                {GRADES.map((g, i) => (
                  <button
                    key={g.label}
                    onClick={() => handleGrade(g.quality)}
                    className={`py-2.5 rounded-md text-sm font-medium text-white ${g.cls}`}
                  >
                    {g.label} [{i + 1}]
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          !loading && (
            <div className="text-center py-8 space-y-3">
              <p className="text-sm text-slate-400">
                No flashcards due right now.
              </p>
              <button
                onClick={loadDue}
                className="px-4 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200"
              >
                Refresh Queue
              </button>
            </div>
          )
        )}
      </section>

      {/* Quick generate from pasted text */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <h3 className="text-sm font-semibold text-slate-200 mb-2">
          Quick Generate Flashcards from Text
        </h3>
        <form onSubmit={handleQuickGenerate} className="space-y-3">
          <textarea
            rows={3}
            placeholder="Paste any study paragraph or definition to turn into 3 flashcards..."
            value={quickText}
            onChange={(e) => setQuickText(e.target.value)}
            className="w-full px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 focus:outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            disabled={generating || !quickText.trim()}
            className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
          >
            {generating ? "Generating..." : "Generate Cards"}
          </button>
        </form>
      </section>
    </div>
  );
}
