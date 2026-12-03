import { FormEvent, useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import type { AgentChatOut, ChatMessageOut, ToolCallTrace } from "../api/types";
import MarkdownMath from "../components/MarkdownMath";

interface LocalMsg {
  role: "user" | "assistant";
  content: string;
  tool_calls?: ToolCallTrace[] | null;
}

export default function ChatPage() {
  const [mode, setMode] = useState<"coach" | "feynman">("coach");
  const [messages, setMessages] = useState<LocalMsg[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [feynmanConcept, setFeynmanConcept] = useState("");
  const [feynmanExplanation, setFeynmanExplanation] = useState("");
  const [feynmanReply, setFeynmanReply] = useState<{ feedback: string; citations: string[] } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ChatMessageOut[]>("/agent/history?limit=30")
      .then((hist) =>
        setMessages(
          hist.map((h) => ({
            role: h.role === "assistant" ? "assistant" : "user",
            content: h.content,
            tool_calls: h.tool_calls,
          }))
        )
      )
      .catch(() => {});
  }, []);

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;

    setError(null);
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setSending(true);

    try {
      const res = await apiFetch<AgentChatOut>("/agent/chat", {
        method: "POST",
        body: JSON.stringify({ message: text }),
      });
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.answer, tool_calls: res.tool_calls },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Agent request failed");
    } finally {
      setSending(false);
    }
  }

  async function handleFeynman(e: FormEvent) {
    e.preventDefault();
    if (!feynmanConcept.trim() || !feynmanExplanation.trim() || sending) return;
    setError(null);
    setSending(true);
    try {
      const res = await apiFetch<{ feedback: string; citations: string[] }>(
        "/agent/feynman",
        {
          method: "POST",
          body: JSON.stringify({
            concept: feynmanConcept.trim(),
            explanation: feynmanExplanation.trim(),
          }),
        }
      );
      setFeynmanReply(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Feynman check failed");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/50 flex flex-col h-[72vh]">
      <div className="px-5 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setMode("coach")}
            className={`px-3 py-1 rounded-md text-xs font-medium ${
              mode === "coach"
                ? "bg-indigo-600 text-white"
                : "bg-slate-800 text-slate-300"
            }`}
          >
            Study + CP Coach
          </button>
          <button
            onClick={() => setMode("feynman")}
            className={`px-3 py-1 rounded-md text-xs font-medium ${
              mode === "feynman"
                ? "bg-indigo-600 text-white"
                : "bg-slate-800 text-slate-300"
            }`}
          >
            Feynman Tutor Mode
          </button>
        </div>
        <span className="text-xs text-slate-400">
          {mode === "coach"
            ? "Tools: notes RAG · weak topics · flashcards · sessions"
            : "Explain a concept in your own words to find gaps"}
        </span>
      </div>

      {error && (
        <div className="mx-5 mt-3 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs text-rose-300">
          {error}
        </div>
      )}

      {mode === "feynman" ? (
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          <form onSubmit={handleFeynman} className="space-y-3">
            <input
              type="text"
              placeholder="Concept (e.g. RK4 Method, Backpropagation, Dijkstra)"
              value={feynmanConcept}
              onChange={(e) => setFeynmanConcept(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <textarea
              rows={4}
              placeholder="Explain it simply as if teaching a friend..."
              value={feynmanExplanation}
              onChange={(e) => setFeynmanExplanation(e.target.value)}
              className="w-full px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100"
            />
            <button
              type="submit"
              disabled={sending || !feynmanConcept.trim() || !feynmanExplanation.trim()}
              className="px-4 py-2 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
            >
              {sending ? "Evaluating..." : "Check My Understanding"}
            </button>
          </form>

          {feynmanReply && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/80 p-4 space-y-2 text-sm text-slate-200">
              <MarkdownMath content={feynmanReply.feedback} />
              {feynmanReply.citations.length > 0 && (
                <p className="text-xs text-slate-500">
                  Checked against: {feynmanReply.citations.join(", ")}
                </p>
              )}
            </div>
          )}
        </div>
      ) : (
        <>
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.length === 0 && (
          <p className="text-sm text-slate-400">
            Ask anything: "What are my weakest CP topics?", "Quiz me from my ML notes", or "Set my daily study goal to 120 minutes".
          </p>
        )}

        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`flex flex-col ${
              m.role === "user" ? "items-end" : "items-start"
            }`}
          >
            <div
              className={`max-w-[85%] rounded-xl px-4 py-3 text-sm ${
                m.role === "user"
                  ? "bg-indigo-600 text-white"
                  : "bg-slate-950/80 border border-slate-800 text-slate-200"
              }`}
            >
              {m.role === "assistant" ? (
                <MarkdownMath content={m.content} />
              ) : (
                m.content
              )}
            </div>

            {m.tool_calls && m.tool_calls.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5 max-w-[85%]">
                {m.tool_calls.map((tc, j) => (
                  <details
                    key={j}
                    className="rounded border border-slate-800 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-400"
                  >
                    <summary className="cursor-pointer text-indigo-300">
                      tool: {tc.tool}
                    </summary>
                    <pre className="mt-1 text-[10px] text-slate-400 overflow-x-auto max-w-md">
                      {JSON.stringify(tc.result, null, 2)}
                    </pre>
                  </details>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <form
        onSubmit={handleSend}
        className="p-4 border-t border-slate-800 flex gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Message your study coach..."
          className="flex-1 px-3 py-2 text-sm rounded-md bg-slate-800 border border-slate-700 text-slate-100 focus:outline-none focus:border-indigo-500"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="px-4 py-2 rounded-md bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium text-white"
        >
          {sending ? "Thinking..." : "Send"}
        </button>
      </form>
        </>
      )}
    </div>
  );
}
