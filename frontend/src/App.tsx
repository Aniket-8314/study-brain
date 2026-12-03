import { lazy, Suspense, useEffect, useState } from "react";
import { apiFetch, getApiKey, setApiKey } from "./api/client";
import PomodoroTimer from "./components/PomodoroTimer";
import StudyRoomPage from "./pages/StudyRoomPage";

const ChatPage = lazy(() => import("./pages/ChatPage"));
const CPPage = lazy(() => import("./pages/CPPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const JournalPage = lazy(() => import("./pages/JournalPage"));
const NotesPage = lazy(() => import("./pages/NotesPage"));
const ReviewPage = lazy(() => import("./pages/ReviewPage"));

type Page =
  | "Dashboard"
  | "Review"
  | "Notes"
  | "CP"
  | "Study Room"
  | "Chat"
  | "Journal";

const PAGES: Page[] = [
  "Dashboard",
  "Review",
  "Notes",
  "CP",
  "Study Room",
  "Chat",
  "Journal",
];

export default function App() {
  const [page, setPage] = useState<Page>("Dashboard");
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [apiKeyInput, setApiKeyInput] = useState(getApiKey());

  useEffect(() => {
    apiFetch<{ status: string }>("/health")
      .then((d) => setBackendOk(d.status === "ok"))
      .catch(() => setBackendOk(false));
  }, []);

  const saveKey = () => {
    setApiKey(apiKeyInput.trim());
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-slate-800 bg-slate-900/70 px-6 py-3 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="text-lg font-semibold tracking-tight text-indigo-400">
            Study + CP Brain
          </span>
          <span
            className={`text-xs px-2 py-0.5 rounded-full border ${
              backendOk === true
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                : backendOk === false
                ? "border-rose-500/40 bg-rose-500/10 text-rose-300"
                : "border-slate-700 bg-slate-800 text-slate-400"
            }`}
          >
            {backendOk === true
              ? "API online"
              : backendOk === false
              ? "API offline"
              : "Checking API..."}
          </span>
        </div>

        <nav className="flex flex-wrap gap-1">
          {PAGES.map((p) => (
            <button
              key={p}
              onClick={() => setPage(p)}
              className={`px-3 py-1.5 rounded-md text-sm font-medium transition ${
                page === p
                  ? "bg-indigo-600 text-white"
                  : "text-slate-300 hover:bg-slate-800"
              }`}
            >
              {p}
            </button>
          ))}
        </nav>

        <div className="flex flex-wrap items-center gap-2">
          <PomodoroTimer />
          <input
            type="password"
            placeholder="API Key"
            value={apiKeyInput}
            onChange={(e) => setApiKeyInput(e.target.value)}
            className="px-2.5 py-1 text-xs rounded bg-slate-800 border border-slate-700 text-slate-200 w-36 focus:outline-none focus:border-indigo-500"
          />
          <button
            onClick={saveKey}
            className="px-2.5 py-1 text-xs rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200"
          >
            Save
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto p-6">
        <StudyRoomPage
          isActive={page === "Study Room"}
          onExpand={() => setPage("Study Room")}
        />
        <Suspense fallback={<p className="text-sm text-slate-400">Loading...</p>}>
          {page === "Dashboard" ? (
            <DashboardPage onNavigate={(p) => setPage(p)} />
          ) : page === "Notes" ? (
            <NotesPage />
          ) : page === "Review" ? (
            <ReviewPage />
          ) : page === "CP" ? (
            <CPPage />
          ) : page === "Study Room" ? null : page === "Chat" ? (
            <ChatPage />
          ) : (
            <JournalPage />
          )}
        </Suspense>
      </main>
    </div>
  );
}
