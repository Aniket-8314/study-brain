import json
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.agent.memory import append_message, load_preferences, load_recent_messages
from app.agent.tools import TOOL_SPECS, execute_tool
from app.services.llm import chat as llm_chat, strip_code_fences


def _build_system_prompt(preferences: dict[str, Any]) -> str:
    return (
        "You are Study + CP Brain, a concise personal study & competitive programming coach.\n"
        f"User preferences: {json.dumps(preferences)}\n\n"
        f"Available tools: {json.dumps(TOOL_SPECS)}\n\n"
        "Respond ONLY with valid JSON in one of two shapes:\n"
        '1) To call a tool: {"tool": "<tool_name>", "args": {...}}\n'
        '2) To give your final answer: {"answer": "<markdown response with $...$ LaTeX if needed>"}\n'
    )


def run_agent(
    db: Session,
    user_message: str,
    *,
    max_iterations: int = 5,
    chat_fn: Callable[..., str] = llm_chat,
) -> tuple[str, list[dict[str, Any]]]:
    """Run the tool-calling loop (up to 5 iterations) and persist chat history."""
    prefs = load_preferences(db)
    history = load_recent_messages(db, limit=14)
    messages = history + [{"role": "user", "content": user_message}]
    system = _build_system_prompt(prefs)

    tool_trace: list[dict[str, Any]] = []
    final_answer = "I reached the maximum tool steps without a final answer."

    for _ in range(max_iterations):
        raw = chat_fn(messages, system=system, temperature=0.2, json_mode=True)
        cleaned = strip_code_fences(raw)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            final_answer = raw
            break

        if isinstance(parsed, dict) and "tool" in parsed:
            tool_name = str(parsed["tool"])
            args = parsed.get("args") or {}
            result = execute_tool(db, tool_name, args)
            tool_trace.append({"tool": tool_name, "args": args, "result": result})
            messages.append({"role": "assistant", "content": cleaned})
            messages.append(
                {
                    "role": "user",
                    "content": f"Tool `{tool_name}` result: {json.dumps(result)}",
                }
            )
            continue

        if isinstance(parsed, dict) and "answer" in parsed:
            final_answer = str(parsed["answer"])
            break

        final_answer = cleaned
        break

    append_message(db, role="user", content=user_message)
    append_message(
        db,
        role="assistant",
        content=final_answer,
        tool_calls=tool_trace or None,
    )
    return final_answer, tool_trace
