import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type { BugItem, BugPattern, SessionStatsOut } from "../api/types";

export default function JournalPage() {
  const [stats, setStats] = useState<SessionStatsOut | null>(null);
  const [topicName, setTopicName] = useState("");
  const [domain, setDomain] = useState("college");
  const [minutes, setMinutes] = useState(45);
  const [reflection, setReflection] = useState("");

  const [entryType, setEntryType] = useState<"bug" | "snippet">("bug");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [answer, setAnswer] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [items, setItems] = useState<BugItem[]>([]);
  const [patterns, setPatterns] = useState<BugPattern[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadAll(q?: string) {
    try {
      const [s, b, p] = await Promise.all([
        apiFetch<SessionStatsOut>("/sessions/stats?days=30"),
        apiFetch<BugItem[]>(
          q ? `/bugs?q=${encodeURIComponent(q)}` : "/bugs"
        ),
        apiFetch<BugPattern[]>("/bugs/patterns"),
      ]);
      setStats(s);
      setItems(b);
      setPatterns(p);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load journal");
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleLogSession(e: FormEvent) {
    e.preventDefault();
    if (!topicName.trim()) return;
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/sessions", {
        method: "POST",
        body: JSON.stringify({
          topic_name: topicName.trim(),
          domain,
          minutes,
          reflection: reflection.trim() || null,
        }),
      });
      setTopicName("");
      setReflection("");
      setNotice("Study session logged.");
      await loadAll(searchQ.trim() || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to log session");
    }
  }

  async function handleAddEntry(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/bugs", {
        method: "POST",
        body: JSON.stringify({
          type: entryType,
          title: title.trim(),
          content: content.trim(),
          answer: answer.trim() || null,
        }),
      });
      setTitle("");
      setContent("");
      setAnswer("");
      setNotice(`Saved ${entryType} to vault.`);
      await loadAll(searchQ.trim() || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save entry");
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {notice}
        </div>
      )}

      {/* Session Logger + 30d Stats */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h2 className="text-base font-semibold text-slate-100">
            Study Session Log
          </h2>
          {stats && (
            <span className="text-xs text-slate-400">
              Last 30d: <strong className="text-slate-200">{stats.total_minutes} min</strong> across{" "}
              {stats.sessions_count} session(s) · Streak {stats.streak_days}d
            </span>
          )}
        </div>
        <form onSubmit={handleLogSession} className="flex flex-wrap gap-3 items-end">
          <input
            type="text"
            placeholder="Topic (e.g. Backpropagation)"
            value={topicName}
            onChange={(e) => setTopicName(e.target.value)}
            className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
          />
          <select
            value={domain}
            onChange={(e) => setDomain(e.target.value)}
            className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
          >
            <option value="college">College</option>
            <option value="ml">ML</option>
            <option value="cp">CP</option>
            <option value="dev">Dev</option>
          </select>
          <input
            type="number"
            min={1}
            max={600}
            value={minutes}
            onChange={(e) => setMinutes(Number(e.target.value))}
            className="w-20 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
          />
          <input
            type="text"
            placeholder="Quick reflection (optional)"
            value={reflection}
            onChange={(e) => setReflection(e.target.value)}
            className="flex-1 min-w-44 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
          />
          <button
            type="submit"
            className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white"
          >
            Log Session
          </button>
        </form>
      </section>

      {/* Bug Journal & Snippet Vault */}
      <div className="grid md:grid-cols-3 gap-6">
        <section className="md:col-span-2 rounded-xl border border-slate-800 bg-slate-900/50 p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-100">
            Bug Journal & Snippet Vault
          </h2>
          <form onSubmit={handleAddEntry} className="space-y-3">
            <div className="flex gap-2">
              <select
                value={entryType}
                onChange={(e) => setEntryType(e.target.value as "bug" | "snippet")}
                className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
              >
                <option value="bug">Bug</option>
                <option value="snippet">Snippet</option>
              </select>
              <input
                type="text"
                placeholder="Title (e.g. Segment Tree Lazy Prop or Int Overflow)"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="flex-1 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
              />
            </div>
            <textarea
              rows={3}
              placeholder="Code snippet or bug description..."
              value={content}
              onChange={(e) => setContent(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 font-mono"
            />
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="Fix / takeaway (optional)"
                value={answer}
                onChange={(e) => setAnswer(e.target.value)}
                className="flex-1 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
              />
              <button
                type="submit"
                className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white"
              >
                Save
              </button>
            </div>
          </form>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadAll(searchQ.trim() || undefined);
            }}
            className="flex gap-2 pt-2 border-t border-slate-800"
          >
            <input
              type="text"
              placeholder="Semantic search bugs & snippets..."
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              className="flex-1 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <button
              type="submit"
              className="px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
            >
              Search
            </button>
          </form>

          <div className="space-y-2.5">
            {items.map((it) => (
              <div
                key={it.id}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 space-y-1.5"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-100">
                    {it.title}
                  </span>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-indigo-300 uppercase">
                    {it.type}
                  </span>
                </div>
                <pre className="text-xs text-slate-300 whitespace-pre-wrap font-mono">
                  {it.content}
                </pre>
                {it.answer && (
                  <p className="text-xs text-emerald-400">Fix: {it.answer}</p>
                )}
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="text-base font-semibold text-slate-100 mb-3">
            CP Mistake Patterns
          </h2>
          {patterns.length > 0 ? (
            <div className="space-y-2">
              {patterns.map((p) => (
                <div
                  key={p.category}
                  className="flex items-center justify-between text-xs rounded border border-slate-800 bg-slate-950/50 px-3 py-2"
                >
                  <span className="text-slate-200">{p.category}</span>
                  <span className="font-mono text-amber-300">{p.count}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">
              Tag mistakes on the CP tab to see recurring patterns here.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
