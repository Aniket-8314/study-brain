import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";

export default function PomodoroTimer() {
  const [secondsLeft, setSecondsLeft] = useState(25 * 60);
  const [running, setRunning] = useState(false);
  const [loggedMsg, setLoggedMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => {
      setSecondsLeft((s) => {
        if (s <= 1) {
          setRunning(false);
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [running]);

  const mins = String(Math.floor(secondsLeft / 60)).padStart(2, "0");
  const secs = String(secondsLeft % 60).padStart(2, "0");

  async function logPomodoro() {
    try {
      await apiFetch("/sessions", {
        method: "POST",
        body: JSON.stringify({
          topic_name: "Pomodoro Focus",
          domain: "college",
          minutes: 25,
          reflection: "Completed 25m Pomodoro block",
        }),
      });
      setLoggedMsg("Logged 25m!");
      setTimeout(() => setLoggedMsg(null), 2500);
    } catch {
      setLoggedMsg("Save key first");
    }
  }

  return (
    <div className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-xs">
      <span className="font-mono font-semibold text-indigo-300 w-11 text-center">
        {mins}:{secs}
      </span>
      <button
        onClick={() => setRunning((r) => !r)}
        className="px-1.5 py-0.5 rounded bg-indigo-600 hover:bg-indigo-500 text-white"
      >
        {running ? "Pause" : "Start"}
      </button>
      <button
        onClick={() => {
          setRunning(false);
          setSecondsLeft(25 * 60);
        }}
        className="px-1.5 py-0.5 rounded bg-slate-700 hover:bg-slate-600 text-slate-200"
      >
        Reset
      </button>
      <button
        onClick={logPomodoro}
        title="Log 25m study session"
        className="px-1.5 py-0.5 rounded bg-emerald-600/80 hover:bg-emerald-500 text-white"
      >
        +25m
      </button>
      {loggedMsg && <span className="text-emerald-400">{loggedMsg}</span>}
    </div>
  );
}
