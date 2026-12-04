import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type { Flashcard } from "../api/types";
import MarkdownMath from "../components/MarkdownMath";

interface SavedLink {
  title: string;
  url: string;
}

const STORAGE_KEY = "study_brain_saved_links";
const LAYOUT_KEY = "study_brain_room_layout";
const TABS_KEY = "study_brain_room_tabs";

interface StudyTab {
  id: string;
  title: string;
  url: string;
}

interface StudyRoomPageProps {
  isActive?: boolean;
  onExpand?: () => void;
}

const DEFAULT_URL = "https://www.youtube.com/watch?v=aircAruvnKk";

function loadTabs(): StudyTab[] {
  try {
    const raw = localStorage.getItem(TABS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as StudyTab[];
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch {
    // ignore
  }
  return [{ id: "tab-1", title: "Neural Networks", url: DEFAULT_URL }];
}

interface RoomLayout {
  widthPct: number;
  heightPx: number;
}

function loadLayout(): RoomLayout {
  try {
    const raw = localStorage.getItem(LAYOUT_KEY);
    if (raw) return JSON.parse(raw) as RoomLayout;
  } catch {
    // ignore
  }
  return { widthPct: 60, heightPx: 460 };
}

function loadSavedLinks(): SavedLink[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as SavedLink[]) : [];
  } catch {
    return [];
  }
}

function toEmbedUrl(rawUrl: string): string {
  const trimmed = rawUrl.trim();
  if (!trimmed) return "";
  try {
    const u = new URL(trimmed.startsWith("http") ? trimmed : `https://${trimmed}`);
    if (u.hostname.includes("youtube.com")) {
      const v = u.searchParams.get("v");
      if (v) return `https://www.youtube.com/embed/${v}`;
      if (u.pathname.startsWith("/shorts/")) {
        const id = u.pathname.split("/shorts/")[1]?.split("/")[0];
        if (id) return `https://www.youtube.com/embed/${id}`;
      }
    }
    if (u.hostname === "youtu.be") {
      const id = u.pathname.replace("/", "");
      if (id) return `https://www.youtube.com/embed/${id}`;
    }
    return u.toString();
  } catch {
    return trimmed;
  }
}

export default function StudyRoomPage({
  isActive = true,
  onExpand,
}: StudyRoomPageProps) {
  const [tabs, setTabs] = useState<StudyTab[]>(loadTabs);
  const [activeTabId, setActiveTabId] = useState<string>(() => loadTabs()[0].id);
  const [miniEnabled, setMiniEnabled] = useState(true);
  const [hasVisited, setHasVisited] = useState(isActive);

  useEffect(() => {
    if (isActive) setHasVisited(true);
  }, [isActive]);

  const currentTab = tabs.find((t) => t.id === activeTabId) ?? tabs[0];
  const [urlInput, setUrlInput] = useState(currentTab.url);
  const activeUrl = toEmbedUrl(currentTab.url);
  const rawOpenUrl = currentTab.url;
  const [savedLinks, setSavedLinks] = useState<SavedLink[]>(loadSavedLinks);

  const [topic, setTopic] = useState(currentTab.title);
  const [notes, setNotes] = useState("");
  const [previewNotes, setPreviewNotes] = useState(false);
  const [minutes, setMinutes] = useState(25);
  const [feynmanFeedback, setFeynmanFeedback] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [layout, setLayout] = useState<RoomLayout>(loadLayout);

  function updateLayout(patch: Partial<RoomLayout>) {
    setLayout((prev) => {
      const next = { ...prev, ...patch };
      localStorage.setItem(LAYOUT_KEY, JSON.stringify(next));
      return next;
    });
  }

  function persistTabs(next: StudyTab[]) {
    setTabs(next);
    localStorage.setItem(TABS_KEY, JSON.stringify(next));
  }

  function selectTab(tab: StudyTab) {
    setActiveTabId(tab.id);
    setUrlInput(tab.url);
    setTopic(tab.title);
  }

  function addTab(url = DEFAULT_URL, title = "New Study Tab") {
    const id = `tab-${Date.now()}`;
    const created: StudyTab = { id, title, url };
    persistTabs([...tabs, created]);
    selectTab(created);
  }

  function closeTab(id: string) {
    if (tabs.length <= 1) return;
    const next = tabs.filter((t) => t.id !== id);
    persistTabs(next);
    if (activeTabId === id) {
      selectTab(next[next.length - 1]);
    }
  }

  function handleLoadUrl(e: FormEvent) {
    e.preventDefault();
    const cleaned = urlInput.trim();
    if (!cleaned) return;
    const next = tabs.map((t) =>
      t.id === currentTab.id
        ? { ...t, url: cleaned, title: topic.trim() || t.title }
        : t
    );
    persistTabs(next);
  }

  function handleSaveBookmark() {
    if (!urlInput.trim()) return;
    const next = [
      { title: topic.trim() || urlInput.trim(), url: urlInput.trim() },
      ...savedLinks.filter((l) => l.url !== urlInput.trim()),
    ].slice(0, 8);
    setSavedLinks(next);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    setNotice("Saved link to bookmarks.");
  }

  async function handleMakeFlashcards() {
    if (!notes.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const cards = await apiFetch<Flashcard[]>("/flashcards/generate", {
        method: "POST",
        body: JSON.stringify({ text: notes.trim(), count: 3 }),
      });
      setNotice(`Created ${cards.length} flashcards in Review!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate flashcards");
    } finally {
      setBusy(false);
    }
  }

  async function handleFeynmanCheck() {
    if (!notes.trim()) return;
    setBusy(true);
    setError(null);
    setFeynmanFeedback(null);
    try {
      const res = await apiFetch<{ feedback: string }>("/agent/feynman", {
        method: "POST",
        body: JSON.stringify({
          concept: topic.trim() || "Current Study Topic",
          explanation: notes.trim(),
        }),
      });
      setFeynmanFeedback(res.feedback);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Feynman check failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleFetchTranscript() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await apiFetch<{ summary: string | null; transcript: string }>(
        "/notes/youtube-transcript",
        {
          method: "POST",
          body: JSON.stringify({ url: rawOpenUrl, summarize: true }),
        }
      );
      setNotes(res.summary || res.transcript);
      setPreviewNotes(true);
      setNotice("Fetched YouTube transcript summary into your study pad!");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not fetch YouTube transcript"
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleLogSession() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch("/sessions", {
        method: "POST",
        body: JSON.stringify({
          topic_name: topic.trim() || "Study Room",
          domain: "college",
          minutes,
          reflection: notes.trim().slice(0, 240) || `Studied ${rawOpenUrl}`,
        }),
      });
      setNotice(`Logged ${minutes} min for "${topic.trim() || "Study Room"}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Session log failed");
    } finally {
      setBusy(false);
    }
  }

  const showMini = !isActive && hasVisited && miniEnabled;
  if (!isActive && !showMini) {
    return null;
  }

  return (
    <div className={isActive ? "space-y-4" : ""}>
      {/* Tab Strip + URL Bar & Bookmarks */}
      <section
        className={
          isActive
            ? "rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-3"
            : "hidden"
        }
      >
        <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-800 pb-2.5">
          {tabs.map((tab) => (
            <div
              key={tab.id}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-t-md text-xs border ${
                tab.id === currentTab.id
                  ? "border-indigo-500/60 bg-slate-800 text-indigo-200"
                  : "border-slate-800 bg-slate-950/60 text-slate-400 hover:text-slate-200"
              }`}
            >
              <button
                type="button"
                onClick={() => selectTab(tab)}
                className="max-w-36 truncate font-medium"
              >
                {tab.title}
              </button>
              {tabs.length > 1 && (
                <button
                  type="button"
                  onClick={() => closeTab(tab.id)}
                  className="text-slate-500 hover:text-rose-400 ml-1"
                  title="Close tab"
                >
                  ×
                </button>
              )}
            </div>
          ))}
          <button
            type="button"
            onClick={() => addTab()}
            className="px-2.5 py-1 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200"
          >
            + Tab
          </button>
        </div>

        <form onSubmit={handleLoadUrl} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            placeholder="Paste any YouTube or website URL..."
            className="flex-1 min-w-60 px-3 py-1.5 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
          />
          <button
            type="submit"
            className="px-4 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 text-sm font-medium text-white"
          >
            Load
          </button>
          <button
            type="button"
            onClick={handleSaveBookmark}
            className="px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200"
          >
            Bookmark
          </button>
          <a
            href={rawOpenUrl}
            target="_blank"
            rel="noreferrer"
            className="px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-indigo-300 flex items-center"
          >
            Open Tab ↗
          </a>
        </form>

        {savedLinks.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {savedLinks.map((l) => (
              <button
                key={l.url}
                onClick={() => {
                  const next = tabs.map((t) =>
                    t.id === currentTab.id ? { ...t, url: l.url, title: l.title } : t
                  );
                  persistTabs(next);
                  setUrlInput(l.url);
                  setTopic(l.title);
                }}
                className="px-2.5 py-1 rounded-full bg-slate-800/80 hover:bg-slate-700 text-xs text-slate-300"
              >
                {l.title}
              </button>
            ))}
          </div>
        )}
      </section>

      {/* Size Controls + Split Workspace */}
      <div
        className={
          isActive
            ? "flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/40 px-4 py-2 text-xs text-slate-300"
            : "hidden"
        }
      >
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-slate-400">Screen Size:</span>
          {[
            { label: "50/50", widthPct: 50 },
            { label: "65/35", widthPct: 65 },
            { label: "80/20", widthPct: 80 },
            { label: "Theater", widthPct: 100 },
          ].map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => updateLayout({ widthPct: preset.widthPct })}
              className={`px-2 py-0.5 rounded border ${
                layout.widthPct === preset.widthPct
                  ? "border-indigo-500 bg-indigo-600/30 text-indigo-200"
                  : "border-slate-700 bg-slate-800 hover:bg-slate-700"
              }`}
            >
              {preset.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2">
            <span className="text-slate-400">Width {layout.widthPct}%</span>
            <input
              type="range"
              min={35}
              max={100}
              step={5}
              value={layout.widthPct}
              onChange={(e) => updateLayout({ widthPct: Number(e.target.value) })}
              className="w-24 accent-indigo-500"
            />
          </label>
          <label className="flex items-center gap-2">
            <span className="text-slate-400">Height {layout.heightPx}px</span>
            <input
              type="range"
              min={300}
              max={760}
              step={20}
              value={layout.heightPx}
              onChange={(e) => updateLayout({ heightPx: Number(e.target.value) })}
              className="w-24 accent-indigo-500"
            />
          </label>
          <label className="flex items-center gap-1.5 cursor-pointer">
            <input
              type="checkbox"
              checked={miniEnabled}
              onChange={(e) => setMiniEnabled(e.target.checked)}
              className="rounded border-slate-700"
            />
            <span className="text-slate-400">Mini-player on other tabs</span>
          </label>
        </div>
      </div>

      <div
        className={`flex flex-col ${
          layout.widthPct === 100 ? "" : "lg:flex-row"
        } gap-4 items-start`}
      >
        {isActive && (
          <style>{`@media (min-width: 1024px) { #study-viewer-box { width: ${layout.widthPct}% !important; } }`}</style>
        )}
        <div
          id="study-viewer-box"
          className={
            showMini
              ? "fixed bottom-4 right-4 w-80 z-50 rounded-xl border border-indigo-500/50 bg-slate-950 shadow-2xl overflow-hidden flex flex-col"
              : "w-full rounded-xl border border-slate-800 bg-slate-950 overflow-hidden flex flex-col shrink-0"
          }
        >
          <div className="px-3 py-1.5 border-b border-slate-800 text-[11px] text-slate-400 flex items-center justify-between gap-2">
            <span className="truncate">
              {showMini ? currentTab.title : "Embedded Study Viewer"}
            </span>
            {showMini ? (
              <div className="flex items-center gap-2 shrink-0">
                {onExpand && (
                  <button
                    type="button"
                    onClick={onExpand}
                    className="text-indigo-300 hover:text-indigo-200"
                  >
                    Expand
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setMiniEnabled(false)}
                  className="text-slate-400 hover:text-rose-400"
                  title="Close mini-player"
                >
                  ×
                </button>
              </div>
            ) : (
              <span>If a site blocks embedding, use "Open Tab ↗"</span>
            )}
          </div>
          <iframe
            src={activeUrl}
            title="Study Viewer"
            style={{ height: showMini ? "180px" : `${layout.heightPx}px` }}
            className="w-full bg-black"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        </div>

        <div
          className={
            isActive
              ? "w-full flex-1 min-w-[260px] rounded-xl border border-slate-800 bg-slate-900/50 p-4 flex flex-col gap-3"
              : "hidden"
          }
        >
          <h2 className="text-sm font-semibold text-slate-100">
            Active Study Pad (Recall + Flashcards + Log)
          </h2>

          {error && (
            <div className="rounded border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {error}
            </div>
          )}
          {notice && (
            <div className="rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
              {notice}
            </div>
          )}

          <div className="flex gap-2">
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Topic / Concept"
              className="flex-1 px-2.5 py-1.5 text-xs rounded bg-slate-800 border border-slate-700 text-slate-100"
            />
            <input
              type="number"
              min={1}
              max={300}
              value={minutes}
              onChange={(e) => setMinutes(Number(e.target.value))}
              className="w-16 px-2 py-1.5 text-xs rounded bg-slate-800 border border-slate-700 text-slate-100"
            />
          </div>

          <div className="flex items-center justify-between">
            <span className="text-[11px] text-slate-400">
              {previewNotes ? "Rendered View (Markdown + KaTeX)" : "Edit Mode"}
            </span>
            <button
              type="button"
              onClick={() => setPreviewNotes((p) => !p)}
              className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-[11px] text-indigo-300"
            >
              {previewNotes ? "Edit Notes" : "Preview (KaTeX)"}
            </button>
          </div>

          {previewNotes ? (
            <div className="w-full max-h-64 overflow-y-auto rounded-md border border-slate-700 bg-slate-950/70 p-3 text-xs text-slate-200">
              <MarkdownMath content={notes || "_No notes yet._"} />
            </div>
          ) : (
            <textarea
              rows={8}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Write what you learned in your own words (active recall), or paste key points from the video/article..."
              className="w-full px-3 py-2 text-xs rounded-md bg-slate-800 border border-slate-700 text-slate-100 leading-relaxed"
            />
          )}

          <div className="flex flex-wrap gap-2">
            <button
              onClick={handleFetchTranscript}
              disabled={busy}
              className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-xs font-medium text-white"
            >
              YT Summary
            </button>
            <button
              onClick={handleMakeFlashcards}
              disabled={busy || !notes.trim()}
              className="px-3 py-1.5 rounded bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-xs font-medium text-white"
            >
              Notes → Flashcards
            </button>
            <button
              onClick={handleFeynmanCheck}
              disabled={busy || !notes.trim()}
              className="px-3 py-1.5 rounded bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-xs font-medium text-white"
            >
              Feynman Check
            </button>
            <button
              onClick={handleLogSession}
              disabled={busy}
              className="px-3 py-1.5 rounded bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-medium text-white"
            >
              Log {minutes}m
            </button>
          </div>

          {feynmanFeedback && (
            <div className="max-h-44 overflow-y-auto rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs text-slate-200">
              <MarkdownMath content={feynmanFeedback} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
