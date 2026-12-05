import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type {
  CPProblem,
  CPSyncOut,
  CPWeaknessOut,
  LeetCodeAnalytics,
  LeetCodeRec,
} from "../api/types";

const MISTAKE_CATEGORIES = [
  "off_by_one",
  "overflow",
  "wrong_greedy",
  "edge_case",
  "tle_complexity",
  "implementation",
];

function heatColor(count: number, weakness: number): string {
  if (count === 0) return "bg-slate-800/70";
  if (weakness >= 0.65) {
    return count >= 3 ? "bg-rose-500" : "bg-rose-500/60";
  }
  if (weakness >= 0.45) {
    return count >= 3 ? "bg-amber-500" : "bg-amber-500/60";
  }
  return count >= 3 ? "bg-emerald-500" : "bg-emerald-500/60";
}

export default function CPPage() {
  const [handle, setHandle] = useState("Aniket8314");
  const [includeProblemset, setIncludeProblemset] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  const [lcUsername, setLcUsername] = useState(
    () => localStorage.getItem("study_brain_lc_username") ?? ""
  );
  const [lcSyncing, setLcSyncing] = useState(false);
  const [lcAnalytics, setLcAnalytics] = useState<LeetCodeAnalytics | null>(null);
  const [lcRecs, setLcRecs] = useState<LeetCodeRec[]>([]);
  const [manualTitle, setManualTitle] = useState("");
  const [manualTags, setManualTags] = useState("dp, array");
  const [manualDiff, setManualDiff] = useState(1400);
  const [manualVerdict, setManualVerdict] = useState("OK");

  const [weaknessData, setWeaknessData] = useState<CPWeaknessOut | null>(null);
  const [recommended, setRecommended] = useState<CPProblem[]>([]);
  const [failures, setFailures] = useState<CPProblem[]>([]);
  const [similarTitle, setSimilarTitle] = useState<string | null>(null);
  const [similarList, setSimilarList] = useState<CPProblem[]>([]);

  const [mistakeTarget, setMistakeTarget] = useState<CPProblem | null>(null);
  const [mistakeCategory, setMistakeCategory] = useState(MISTAKE_CATEGORIES[0]);
  const [mistakeNote, setMistakeNote] = useState("");
  const [mistakeSaved, setMistakeSaved] = useState<string | null>(null);

  const [upsolve, setUpsolve] = useState<CPProblem[]>([]);
  const [stressSummary, setStressSummary] = useState("");
  const [stressConstraints, setStressConstraints] = useState("N <= 10^5");
  const [stressOut, setStressOut] = useState<{ generator_code: string; instructions: string } | null>(null);
  const [stressLoading, setStressLoading] = useState(false);

  const [error, setError] = useState<string | null>(null);

  async function loadCPData() {
    try {
      const [w, rec, fail, up, lc, lcr] = await Promise.all([
        apiFetch<CPWeaknessOut>("/cp/weakness"),
        apiFetch<CPProblem[]>("/cp/recommend"),
        apiFetch<CPProblem[]>("/cp/recent-failures?limit=8"),
        apiFetch<CPProblem[]>("/cp/upsolve?limit=10"),
        apiFetch<LeetCodeAnalytics>("/cp/leetcode/analytics"),
        apiFetch<LeetCodeRec[]>("/cp/leetcode/recommend?limit=6"),
      ]);
      setWeaknessData(w);
      setRecommended(rec);
      setFailures(fail);
      setUpsolve(up);
      setLcAnalytics(lc);
      setLcRecs(lcr);
      if (lc.username && !lcUsername) {
        setLcUsername(lc.username);
        localStorage.setItem("study_brain_lc_username", lc.username);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load CP data");
    }
  }

  useEffect(() => {
    loadCPData();
    const savedLc = localStorage.getItem("study_brain_lc_username");
    if (savedLc) {
      apiFetch("/cp/leetcode/sync", {
        method: "POST",
        body: JSON.stringify({ username: savedLc, limit: 15 }),
      })
        .then(() => loadCPData())
        .catch(() => {});
    }
  }, []);

  async function handleSync(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSyncMsg(null);
    setSyncing(true);
    try {
      const res = await apiFetch<CPSyncOut>("/cp/sync", {
        method: "POST",
        body: JSON.stringify({
          handle: handle.trim(),
          include_problemset: includeProblemset,
          problemset_limit: 300,
        }),
      });
      setSyncMsg(
        `Synced ${res.handle} (rating ${res.rating}): +${res.submissions_added} submissions, +${res.problems_upserted} problemset items.`
      );
      await loadCPData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  }

  async function handleLeetCodeSync(e: FormEvent) {
    e.preventDefault();
    const uname = lcUsername.trim();
    if (!uname) return;
    setError(null);
    setSyncMsg(null);
    setLcSyncing(true);
    try {
      localStorage.setItem("study_brain_lc_username", uname);
      const res = await apiFetch<{ username: string; submissions_added: number }>(
        "/cp/leetcode/sync",
        {
          method: "POST",
          body: JSON.stringify({ username: uname, limit: 15 }),
        }
      );
      setSyncMsg(
        `LeetCode (${res.username}): +${res.submissions_added} accepted submission(s) synced.`
      );
      await loadCPData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "LeetCode sync failed");
    } finally {
      setLcSyncing(false);
    }
  }

  async function handleManualLog(e: FormEvent) {
    e.preventDefault();
    if (!manualTitle.trim()) return;
    setError(null);
    setSyncMsg(null);
    try {
      await apiFetch("/cp/manual", {
        method: "POST",
        body: JSON.stringify({
          title: manualTitle.trim(),
          source: "leetcode",
          difficulty: manualDiff,
          tags: manualTags
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          verdict: manualVerdict,
        }),
      });
      setSyncMsg(`Logged "${manualTitle.trim()}" (${manualVerdict}).`);
      setManualTitle("");
      await loadCPData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Manual log failed");
    }
  }

  async function handleSimilar(prob: CPProblem) {
    setError(null);
    setSimilarTitle(prob.title ?? prob.external_id ?? `#${prob.id}`);
    try {
      const list = await apiFetch<CPProblem[]>(`/cp/similar/${prob.id}?limit=6`);
      setSimilarList(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Similar lookup failed");
    }
  }

  async function handleSaveMistake(e: FormEvent) {
    e.preventDefault();
    if (!mistakeTarget) return;
    setError(null);
    try {
      await apiFetch(`/cp/${mistakeTarget.id}/mistake`, {
        method: "POST",
        body: JSON.stringify({
          category: mistakeCategory,
          note: mistakeNote.trim() || null,
        }),
      });
      setMistakeSaved(
        `Tagged ${mistakeTarget.external_id ?? mistakeTarget.title} as ${mistakeCategory}.`
      );
      setMistakeNote("");
      setMistakeTarget(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to tag mistake");
    }
  }

  async function handleStressTest(e: FormEvent) {
    e.preventDefault();
    if (!stressSummary.trim()) return;
    setError(null);
    setStressLoading(true);
    try {
      const res = await apiFetch<{ generator_code: string; instructions: string }>(
        "/cp/stress-test",
        {
          method: "POST",
          body: JSON.stringify({
            problem_summary: stressSummary.trim(),
            constraints: stressConstraints.trim(),
            language: "cpp",
          }),
        }
      );
      setStressOut(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Stress test generation failed");
    } finally {
      setStressLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {/* Sync Bar */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100">
              Codeforces Sync
            </h2>
            <p className="text-xs text-slate-400">
              Current rating: {weaknessData?.rating ?? 1200}
            </p>
          </div>
          <form onSubmit={handleSync} className="flex flex-wrap items-center gap-3">
            <input
              type="text"
              value={handle}
              onChange={(e) => setHandle(e.target.value)}
              placeholder="CF Handle"
              className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 w-36"
            />
            <label className="flex items-center gap-1.5 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={includeProblemset}
                onChange={(e) => setIncludeProblemset(e.target.checked)}
                className="rounded border-slate-700"
              />
              Import problemset (300)
            </label>
            <button
              type="submit"
              disabled={syncing || !handle.trim()}
              className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
            >
              {syncing ? "Syncing..." : "Sync Codeforces"}
            </button>
          </form>
        </div>
        {syncMsg && <p className="mt-3 text-sm text-emerald-400">{syncMsg}</p>}

        {/* LeetCode Sync + Manual Log */}
        <div className="mt-4 pt-4 border-t border-slate-800 grid md:grid-cols-2 gap-4">
          <form onSubmit={handleLeetCodeSync} className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-amber-300 w-full">
              LeetCode Sync (recent AC via GraphQL)
            </span>
            <input
              type="text"
              value={lcUsername}
              onChange={(e) => setLcUsername(e.target.value)}
              placeholder="LeetCode username"
              className="flex-1 min-w-36 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <button
              type="submit"
              disabled={lcSyncing || !lcUsername.trim()}
              className="px-3 py-1.5 rounded-md bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-xs font-medium text-white"
            >
              {lcSyncing ? "Syncing..." : "Sync LeetCode"}
            </button>
          </form>

          <form onSubmit={handleManualLog} className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-slate-300 w-full">
              Manual Problem Log (works for any WA/TLE/AC)
            </span>
            <input
              type="text"
              value={manualTitle}
              onChange={(e) => setManualTitle(e.target.value)}
              placeholder="Title (e.g. Two Sum)"
              className="flex-1 min-w-32 px-2.5 py-1.5 text-xs rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <input
              type="text"
              value={manualTags}
              onChange={(e) => setManualTags(e.target.value)}
              placeholder="tags"
              className="w-28 px-2.5 py-1.5 text-xs rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <select
              value={manualDiff}
              onChange={(e) => setManualDiff(Number(e.target.value))}
              className="px-2 py-1.5 text-xs rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            >
              <option value={1000}>Easy</option>
              <option value={1400}>Medium</option>
              <option value={1800}>Hard</option>
            </select>
            <select
              value={manualVerdict}
              onChange={(e) => setManualVerdict(e.target.value)}
              className="px-2 py-1.5 text-xs rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            >
              <option value="OK">OK</option>
              <option value="WA">WA</option>
              <option value="TLE">TLE</option>
            </select>
            <button
              type="submit"
              disabled={!manualTitle.trim()}
              className="px-3 py-1.5 rounded-md bg-slate-700 hover:bg-slate-600 text-xs font-medium text-white"
            >
              Log
            </button>
          </form>
        </div>
      </section>

      {/* LeetCode Analytics + Direct Problem Links */}
      {lcAnalytics && (lcAnalytics.total_solved > 0 || lcAnalytics.recent_problems.length > 0) && (
        <section className="rounded-xl border border-amber-500/30 bg-slate-900/50 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-amber-300">
                LeetCode Analytics {lcAnalytics.username ? `(${lcAnalytics.username})` : ""}
              </h2>
              {lcAnalytics.ranking > 0 && (
                <p className="text-xs text-slate-400">
                  Global Rank: #{lcAnalytics.ranking.toLocaleString()}
                </p>
              )}
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              <span className="px-2.5 py-1 rounded bg-slate-800 text-slate-200">
                Total: <strong>{lcAnalytics.total_solved}</strong>
              </span>
              <span className="px-2.5 py-1 rounded bg-emerald-500/15 text-emerald-300">
                Easy: <strong>{lcAnalytics.easy_solved}</strong>
              </span>
              <span className="px-2.5 py-1 rounded bg-amber-500/15 text-amber-300">
                Medium: <strong>{lcAnalytics.medium_solved}</strong>
              </span>
              <span className="px-2.5 py-1 rounded bg-rose-500/15 text-rose-300">
                Hard: <strong>{lcAnalytics.hard_solved}</strong>
              </span>
            </div>
          </div>

          {lcAnalytics.top_tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {lcAnalytics.top_tags.map((t) => (
                <span
                  key={t.tag}
                  className="px-2.5 py-0.5 rounded-full bg-slate-800 text-xs text-slate-300"
                >
                  {t.tag} · {t.count}
                </span>
              ))}
            </div>
          )}

          {lcAnalytics.recent_problems.length > 0 && (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {lcAnalytics.recent_problems.map((p) => (
                <a
                  key={p.id}
                  href={p.url}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-2.5 hover:border-amber-500/50 flex items-center justify-between gap-2"
                >
                  <span className="text-xs font-medium text-slate-200 truncate">
                    {p.title ?? p.external_id}
                  </span>
                  <span className="text-[11px] text-amber-300 shrink-0">
                    Open LC ↗
                  </span>
                </a>
              ))}
            </div>
          )}

          {lcRecs.length > 0 && (
            <div className="pt-3 border-t border-slate-800 space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-300">
                Recommended Next LeetCode Problems (Mistakes & Less-Covered Topics)
              </h3>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {lcRecs.map((r) => (
                  <a
                    key={r.slug}
                    href={r.url}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 hover:border-amber-500/60 flex flex-col justify-between gap-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-slate-100 truncate">
                        {r.title}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 shrink-0">
                        {r.difficulty}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-400">
                      <span className="truncate">
                        {r.topic} · {r.reason}
                      </span>
                      <span className="text-amber-300 shrink-0 ml-1">Solve ↗</span>
                    </div>
                  </a>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* Weakness Heatmap */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
        <h2 className="text-base font-semibold text-slate-100 mb-3">
          Weakness Heatmap (Topics × Last 6 Weeks)
        </h2>
        {weaknessData && weaknessData.heatmap.length > 0 ? (
          <div className="space-y-2">
            <div className="grid grid-cols-[1fr_repeat(6,28px)_64px] items-center gap-2 text-[11px] text-slate-500 pb-1 border-b border-slate-800">
              <span>Topic</span>
              {["-5w", "-4w", "-3w", "-2w", "-1w", "Now"].map((lbl) => (
                <span key={lbl} className="text-center">
                  {lbl}
                </span>
              ))}
              <span className="text-right">Score</span>
            </div>
            {weaknessData.heatmap.map((row) => (
              <div
                key={row.topic_name}
                className="grid grid-cols-[1fr_repeat(6,28px)_64px] items-center gap-2 text-xs"
              >
                <span className="text-slate-200 truncate">{row.topic_name}</span>
                {row.weeks.map((cnt, i) => (
                  <div
                    key={i}
                    title={`${cnt} attempt(s)`}
                    className={`h-6 w-7 rounded ${heatColor(cnt, row.weakness)} flex items-center justify-center text-[10px] text-white/90`}
                  >
                    {cnt > 0 ? cnt : ""}
                  </div>
                ))}
                <span className="text-right font-mono text-slate-300">
                  {row.weakness.toFixed(2)}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400">
            Sync your Codeforces submissions to populate your weakness heatmap.
          </p>
        )}
      </section>

      {/* Recommended & Recent Failures */}
      <div className="grid md:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="text-base font-semibold text-slate-100 mb-3">
            Recommended Next Problems
          </h2>
          {recommended.length > 0 ? (
            <div className="space-y-2.5">
              {recommended.map((p) => (
                <div
                  key={p.id}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <a
                      href={p.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sm font-medium text-indigo-300 hover:underline truncate block"
                    >
                      {p.title ?? p.external_id}
                    </a>
                    <span className="text-xs text-slate-400">
                      {p.topic ?? "cp"} · rating {p.difficulty ?? "?"}
                    </span>
                  </div>
                  <button
                    onClick={() => handleSimilar(p)}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 shrink-0"
                  >
                    Similar
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400">
              Check "Import problemset" during sync to get unsolved problem recommendations.
            </p>
          )}
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="text-base font-semibold text-slate-100 mb-3">
            Recent Failures & Mistake Tagger
          </h2>
          {mistakeSaved && (
            <p className="mb-2 text-xs text-emerald-400">{mistakeSaved}</p>
          )}
          {failures.length > 0 ? (
            <div className="space-y-2.5">
              {failures.map((p) => (
                <div
                  key={p.id}
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <a
                      href={p.url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sm font-medium text-slate-200 hover:text-indigo-300 truncate block"
                    >
                      {p.title ?? p.external_id}
                    </a>
                    <span className="text-xs text-rose-400">
                      {p.topic} · rating {p.difficulty ?? "?"}
                    </span>
                  </div>
                  <div className="flex gap-1.5 shrink-0">
                    <button
                      onClick={() => handleSimilar(p)}
                      className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
                    >
                      Similar
                    </button>
                    <button
                      onClick={() => setMistakeTarget(p)}
                      className="px-2 py-1 rounded bg-amber-600/80 hover:bg-amber-500 text-xs text-white"
                    >
                      Tag Mistake
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400">No recent failed attempts.</p>
          )}
        </section>
      </div>

      {/* Mistake Modal / Form */}
      {mistakeTarget && (
        <section className="rounded-xl border border-amber-500/40 bg-slate-900/80 p-5">
          <h3 className="text-sm font-semibold text-amber-300 mb-3">
            Tag Mistake for {mistakeTarget.title ?? mistakeTarget.external_id}
          </h3>
          <form onSubmit={handleSaveMistake} className="flex flex-wrap gap-3 items-end">
            <div>
              <label className="block text-xs text-slate-400 mb-1">Category</label>
              <select
                value={mistakeCategory}
                onChange={(e) => setMistakeCategory(e.target.value)}
                className="px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
              >
                {MISTAKE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex-1 min-w-48">
              <label className="block text-xs text-slate-400 mb-1">Note</label>
              <input
                type="text"
                value={mistakeNote}
                onChange={(e) => setMistakeNote(e.target.value)}
                placeholder="What went wrong?"
                className="w-full px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-1.5 rounded-md bg-amber-600 hover:bg-amber-500 text-sm font-medium text-white"
            >
              Save
            </button>
            <button
              type="button"
              onClick={() => setMistakeTarget(null)}
              className="px-3 py-1.5 rounded-md bg-slate-800 text-sm text-slate-300"
            >
              Cancel
            </button>
          </form>
        </section>
      )}

      {/* Similar Problems Panel */}
      {similarTitle && (
        <section className="rounded-xl border border-indigo-500/30 bg-slate-900/60 p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-indigo-300">
              Similar Unsolved Problems to: {similarTitle}
            </h3>
            <button
              onClick={() => setSimilarTitle(null)}
              className="text-xs text-slate-400 hover:text-slate-200"
            >
              Close
            </button>
          </div>
          {similarList.length > 0 ? (
            <div className="grid sm:grid-cols-2 gap-2.5">
              {similarList.map((p) => (
                <a
                  key={p.id}
                  href={p.url}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 hover:border-indigo-500/50 block"
                >
                  <div className="text-sm font-medium text-slate-100 truncate">
                    {p.title ?? p.external_id}
                  </div>
                  <div className="text-xs text-slate-400">
                    rating {p.difficulty ?? "?"}
                  </div>
                </a>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">
              No embedded problemset items yet—sync with "Import problemset" checked.
            </p>
          )}
        </section>
      )}

      {/* Post-Contest Upsolve Queue + Stress-Test Generator */}
      <div className="grid md:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="text-base font-semibold text-slate-100 mb-3">
            Post-Contest Upsolve Queue ({upsolve.length})
          </h2>
          {upsolve.length > 0 ? (
            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {upsolve.map((p) => (
                <a
                  key={p.id}
                  href={p.url}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 flex items-center justify-between hover:border-indigo-500/50"
                >
                  <span className="text-sm text-slate-200 truncate">
                    {p.title ?? p.external_id}
                  </span>
                  <span className="text-xs text-rose-400 shrink-0 ml-2">
                    {p.topic} · {p.difficulty ?? "?"}
                  </span>
                </a>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400">
              No pending upsolves—every attempted problem has an AC!
            </p>
          )}
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5 space-y-3">
          <h2 className="text-base font-semibold text-slate-100">
            Stress-Test Generator
          </h2>
          <form onSubmit={handleStressTest} className="space-y-2.5">
            <textarea
              rows={2}
              placeholder="Describe input format & problem (e.g. tree of N nodes with weights)..."
              value={stressSummary}
              onChange={(e) => setStressSummary(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <div className="flex gap-2">
              <input
                type="text"
                value={stressConstraints}
                onChange={(e) => setStressConstraints(e.target.value)}
                placeholder="Constraints"
                className="flex-1 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
              />
              <button
                type="submit"
                disabled={stressLoading || !stressSummary.trim()}
                className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
              >
                {stressLoading ? "Generating..." : "Generate gen.py"}
              </button>
            </div>
          </form>
          {stressOut && (
            <div className="space-y-2 pt-2 border-t border-slate-800">
              <pre className="max-h-48 overflow-auto rounded bg-slate-950 p-3 text-xs text-emerald-300 font-mono">
                {stressOut.generator_code}
              </pre>
              <p className="text-xs text-slate-400">{stressOut.instructions}</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
