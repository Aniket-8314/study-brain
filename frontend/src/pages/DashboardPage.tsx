import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type { DashboardOut } from "../api/types";

interface DashboardPageProps {
  onNavigate: (page: "Review" | "CP" | "Notes") => void;
}

export default function DashboardPage({ onNavigate }: DashboardPageProps) {
  const [data, setData] = useState<DashboardOut | null>(null);
  const [dailyMins, setDailyMins] = useState(90);
  const [goalRating, setGoalRating] = useState(1600);
  const [studyStyle, setStudyStyle] = useState("concise with examples");
  const [examDates, setExamDates] = useState<Record<string, string>>({});
  const [examTopic, setExamTopic] = useState("");
  const [examDate, setExamDate] = useState("");
  const [prefSaved, setPrefSaved] = useState<string | null>(null);
  const [copiedProfile, setCopiedProfile] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadDashboard() {
    try {
      const d = await apiFetch<DashboardOut>("/dashboard");
      setData(d);
      setDailyMins(d.daily_minutes);
      setGoalRating(d.goal_cf_rating);
      setStudyStyle(d.study_style);
      setExamDates(d.exam_dates);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  async function savePreferences(
    nextMins: number,
    nextExams: Record<string, string>,
    nextGoal = goalRating,
    nextStyle = studyStyle
  ) {
    setPrefSaved(null);
    try {
      await apiFetch("/dashboard/preferences", {
        method: "POST",
        body: JSON.stringify({
          daily_minutes: nextMins,
          goal_cf_rating: nextGoal,
          study_style: nextStyle,
          exam_dates: nextExams,
        }),
      });
      setPrefSaved("Updated personal goals & preferences.");
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save preferences");
    }
  }

  function handleAddExam(e: FormEvent) {
    e.preventDefault();
    if (!examTopic.trim() || !examDate) return;
    const next = { ...examDates, [examTopic.trim()]: examDate };
    setExamDates(next);
    setExamTopic("");
    setExamDate("");
    savePreferences(dailyMins, next);
  }

  if (error) {
    return (
      <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
        {error}
      </div>
    );
  }

  if (!data) {
    return <p className="text-sm text-slate-400">Loading dashboard...</p>;
  }

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="rounded-2xl border border-slate-800/80 bg-gradient-to-b from-slate-900/80 to-slate-950/80 p-5 shadow-lg shadow-black/20 hover:border-indigo-500/40">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Due Flashcards
          </div>
          <div className="mt-2 text-4xl font-bold text-indigo-400">
            {data.due_flashcards}
          </div>
          <button
            onClick={() => onNavigate("Review")}
            className="mt-3 text-xs font-medium text-indigo-300 hover:text-indigo-200"
          >
            Start review →
          </button>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-gradient-to-b from-slate-900/80 to-slate-950/80 p-5 shadow-lg shadow-black/20 hover:border-emerald-500/40">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Active Streak
          </div>
          <div className="mt-2 text-4xl font-bold text-emerald-400">
            {data.streak_days}d
          </div>
          <div className="mt-3 text-xs text-slate-500">
            Reviews + CP + Study sessions
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-gradient-to-b from-slate-900/80 to-slate-950/80 p-5 shadow-lg shadow-black/20 hover:border-amber-500/40">
          <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
            Codeforces Rating
          </div>
          <div className="mt-2 text-4xl font-bold text-amber-400">
            {data.cf_rating}
          </div>
          <button
            onClick={() => onNavigate("CP")}
            className="mt-3 text-xs font-medium text-amber-300 hover:text-amber-200"
          >
            Open CP Brain →
          </button>
        </div>
      </div>

      {/* Today's Plan + Weak Topics */}
      <div className="grid md:grid-cols-2 gap-6">
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-base font-semibold text-slate-100">
              Today's Study Plan
            </h2>
            <button
              type="button"
              onClick={() => {
                const weakStr = data.weak_topics
                  .map((w) => `${w.topic_name} (${(w.weakness * 100).toFixed(0)}%)`)
                  .join(", ");
                const planStr = data.today_plan
                  .map((b) => `- ${b.title} (${b.minutes}m): ${b.detail}`)
                  .join("\n");
                const txt = `My Study + CP Context:\n- CF Rating: ${data.cf_rating}\n- Streak: ${data.streak_days}d\n- Weak CP Topics: ${weakStr || "none yet"}\n- Today's Plan (${data.daily_minutes}m):\n${planStr}`;
                navigator.clipboard.writeText(txt);
                setCopiedProfile(true);
                setTimeout(() => setCopiedProfile(false), 2000);
              }}
              className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-indigo-300"
            >
              {copiedProfile ? "Copied!" : "Copy Context for Claude/GPT"}
            </button>
          </div>
          <div className="space-y-3">
            {data.today_plan.map((block, i) => {
              const target =
                block.kind === "flashcards"
                  ? "Review"
                  : block.kind === "cp"
                  ? "CP"
                  : "Notes";
              return (
                <div
                  key={i}
                  onClick={() => onNavigate(target)}
                  className="cursor-pointer rounded-lg border border-slate-800 bg-slate-950/60 p-3.5 hover:border-indigo-500/50 transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-100">
                      {block.title}
                    </span>
                    <span className="text-xs px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300 shrink-0">
                      {block.minutes} min
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">{block.detail}</p>
                </div>
              );
            })}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5">
          <h2 className="text-base font-semibold text-slate-100 mb-3">
            Top Weak CP Topics
          </h2>
          {data.weak_topics.length > 0 ? (
            <div className="space-y-3">
              {data.weak_topics.map((t) => (
                <div key={t.topic_name} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-200">{t.topic_name}</span>
                    <span className="text-slate-400 font-mono">
                      {(t.weakness * 100).toFixed(0)}% ({t.attempts} tries)
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        t.weakness >= 0.65
                          ? "bg-rose-500"
                          : t.weakness >= 0.45
                          ? "bg-amber-500"
                          : "bg-emerald-500"
                      }`}
                      style={{ width: `${Math.min(100, t.weakness * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-400">
              Sync Codeforces on the CP tab to see your weak topics.
            </p>
          )}
        </section>
      </div>

      {/* Goals & Exam Dates */}
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-slate-100">
            Personal Goals, Study Style & Exam Dates
          </h2>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-400">Daily min:</span>
            <input
              type="number"
              min={15}
              max={600}
              value={dailyMins}
              onChange={(e) => setDailyMins(Number(e.target.value))}
              className="w-16 px-2 py-1 rounded bg-slate-800 border border-slate-700 text-slate-100"
            />
            <span className="text-slate-400">Goal CF:</span>
            <input
              type="number"
              min={800}
              max={3500}
              step={50}
              value={goalRating}
              onChange={(e) => setGoalRating(Number(e.target.value))}
              className="w-20 px-2 py-1 rounded bg-slate-800 border border-slate-700 text-slate-100"
            />
            <input
              type="text"
              value={studyStyle}
              onChange={(e) => setStudyStyle(e.target.value)}
              placeholder="Tutor style"
              className="w-40 px-2 py-1 rounded bg-slate-800 border border-slate-700 text-slate-100"
            />
            <button
              onClick={() => savePreferences(dailyMins, examDates)}
              className="px-3 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-white"
            >
              Save Goals
            </button>
          </div>
        </div>

        <form onSubmit={handleAddExam} className="flex flex-wrap gap-2 items-center">
          <input
            type="text"
            value={examTopic}
            onChange={(e) => setExamTopic(e.target.value)}
            placeholder="Course / Topic (e.g. Numerical Methods)"
            className="flex-1 min-w-48 px-3 py-1.5 text-xs rounded bg-slate-800 border border-slate-700 text-slate-100"
          />
          <input
            type="date"
            value={examDate}
            onChange={(e) => setExamDate(e.target.value)}
            className="px-3 py-1.5 text-xs rounded bg-slate-800 border border-slate-700 text-slate-100"
          />
          <button
            type="submit"
            className="px-3 py-1.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200"
          >
            Add Exam
          </button>
        </form>

        {Object.keys(examDates).length > 0 && (
          <div className="flex flex-wrap gap-2">
            {Object.entries(examDates).map(([topic, dt]) => (
              <span
                key={topic}
                className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-950/60 px-3 py-1 text-xs text-slate-200"
              >
                {topic}: {dt}
                <button
                  onClick={() => {
                    const next = { ...examDates };
                    delete next[topic];
                    setExamDates(next);
                    savePreferences(dailyMins, next);
                  }}
                  className="text-slate-500 hover:text-rose-400"
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
        {prefSaved && <p className="text-xs text-emerald-400">{prefSaved}</p>}
      </section>
    </div>
  );
}
