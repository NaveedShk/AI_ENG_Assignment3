"""
Part D: an iterative ReAct agent over the cafe's MCP tools.

    uv run python assignment/part_d/react_agent.py                       # the challenge request
    uv run python assignment/part_d/react_agent.py "What time do you close on Friday?"
    uv run python assignment/part_d/react_agent.py --max-steps 3 --no-think "..."

The loop is written out by hand (no agent framework), following:

    while steps < MAX_STEPS:
        decision = ask_llm(messages, available_tools)        # REASON  (Thought + choice)
        if decision is final_answer:
            return decision
        result = execute_selected_mcp_tool(decision)         # ACT     (the app runs it)
        messages += [tool_call, tool_result]                 # OBSERVE (fed back next turn)
    return safe_stop_message

Where each ReAct part happens:
    Reason / decide : ask_llm()           - the LLM reads the whole history and either
                                            requests a tool (name + arguments) or answers.
    Act             : execute_tool()      - THIS PROGRAM validates the request and sends
                                            a JSON-RPC tools/call to the MCP server.
    Observe         : messages.append({"role": "tool", ...}) - the result (or an error
                                            message) goes back into the history, and the
                                            next ask_llm() call reasons over it.

Safeguards (requirement 19/20):
    - MAX_STEPS iteration limit with a safe stop message
    - unknown tool names        -> error observation listing the valid tools
    - malformed arguments       -> JSON parse / schema check (required, types, unknown keys)
    - tool errors and timeouts  -> caught, returned to the LLM as an observation
    - repeated identical calls  -> not re-executed; the LLM is told to change course
    - observation size cap      -> limits context growth
    - "answer without evidence" -> one nudge to consult the documents first
    - citation check            -> flags source files the answer cites but never retrieved
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

import ollama
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from client.main import mcp_tools_to_ollama_format

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:1.7b")
MAX_STEPS = 6
TOOL_TIMEOUT_S = 60
MAX_OBSERVATION_CHARS = 2500
RESULTS = Path(__file__).parents[1] / "results"
RESULTS.mkdir(exist_ok=True)

SERVER = StdioServerParameters(command="uv", args=["run", "python", "-m", "server.main"], env=dict(os.environ))

CHALLENGE = ("I'm planning to visit the café with my cat. Can I sit outside, what food options "
             "are available, and are there any allergy considerations I should know about?")

SYSTEM_PROMPT = """You are a careful research agent for The Wandering Kettle cafe. You can only \
know about the cafe through the tools. You work in a loop: think, call ONE tool, read its \
result, then decide again.

How to work:
1. Split the user's request into separate sub-questions. Every sub-question needs its own evidence.
2. Call one tool per step. search_sections with a short, focused query is usually best. \
Use get_document with an exact file name (see list_documents) when you need a whole file.
3. After each result, check which sub-questions still lack evidence and search for those next. \
Never repeat an identical call; rephrase the query instead.
4. If a search finds nothing relevant to a sub-question, treat it as NOT covered by the documents. \
Do not guess. A rule about one kind of animal does not automatically apply to another.
5. When every sub-question is answered or confirmed missing, stop calling tools and reply \
with the final answer in this format:

Confirmed by the cafe documents:
- <fact> [<source file> / <section>]
Not found in the cafe documents:
- <what is unknown> (suggest asking the staff)

Never invent policies, menu items, prices or allergy information."""

NUDGE = ("You have not consulted any tool yet, so you have no evidence. "
         "Use the tools to check the cafe documents before answering.")


# =============================================================================
# REASON: ask the LLM for its next decision
# =============================================================================

def make_ollama_llm(model: str, think: bool) -> Callable[[list[dict], list[dict]], dict]:
    """Return ask_llm(messages, tools) -> {"thinking", "content", "tool_calls": [(name, args)]}."""
    def ask_llm(messages: list[dict], tools: list[dict]) -> dict:
        # num_ctx: Ollama's default window is 4096 tokens; the ReAct history grows
        # every iteration, and silent truncation would drop earlier observations.
        response = ollama.chat(model=model, messages=messages, tools=tools, think=think,
                               options={"temperature": 0, "num_ctx": 8192})
        msg = response.message
        return {
            "thinking": (getattr(msg, "thinking", None) or "").strip(),
            "content": (msg.content or "").strip(),
            "tool_calls": [(c.function.name, c.function.arguments) for c in (msg.tool_calls or [])],
        }
    return ask_llm


# =============================================================================
# ACT: validate and execute the tool call (the application does this, not the LLM)
# =============================================================================

def validate_arguments(schema: dict, raw) -> tuple[dict | None, str | None]:
    """Check LLM-produced arguments against the tool's MCP inputSchema.

    Returns (clean_arguments, None) or (None, error_message).
    """
    if raw is None:
        raw = {}
    if isinstance(raw, str):                       # some models send a JSON string
        try:
            raw = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError as exc:
            return None, f"arguments are not valid JSON ({exc.msg})"
    if not isinstance(raw, dict):
        return None, f"arguments must be a JSON object, got {type(raw).__name__}"

    props = schema.get("properties", {})
    missing = [k for k in schema.get("required", []) if k not in raw or raw[k] in (None, "")]
    if missing:
        return None, f"missing required argument(s): {missing}"

    clean: dict = {}
    for key, value in raw.items():
        if key not in props:
            continue                               # drop unknown keys instead of failing
        expected = props[key].get("type")
        try:
            if expected == "integer":
                clean[key] = int(value)
            elif expected == "number":
                clean[key] = float(value)
            elif expected == "string":
                clean[key] = value if isinstance(value, str) else json.dumps(value)
            else:
                clean[key] = value
        except (TypeError, ValueError):
            return None, f"argument '{key}' must be of type {expected}, got {value!r}"
    return clean, None


async def execute_tool(session: ClientSession, tools: dict, name: str, raw_args,
                       history: dict) -> tuple[str, str, dict | None]:
    """Run one requested tool call. Returns (observation, status, cleaned_args)."""
    if name not in tools:
        return (f"ERROR: there is no tool named '{name}'. Available tools: {sorted(tools)}.",
                "invalid_tool", None)

    args, error = validate_arguments(tools[name].input_schema, raw_args)
    if error:
        return f"ERROR: invalid arguments for {name}: {error}. Schema: {json.dumps(tools[name].input_schema)}", "invalid_args", None

    key = f"{name}:{json.dumps(args, sort_keys=True)}"
    if key in history:
        return (f"NOTE: you already called {name} with these exact arguments in iteration "
                f"{history[key]}; the result is in the history above. Use a different query or give the final answer.",
                "repeated", args)

    try:
        result = await asyncio.wait_for(session.call_tool(name, args), TOOL_TIMEOUT_S)
    except asyncio.TimeoutError:
        return f"ERROR: {name} did not answer within {TOOL_TIMEOUT_S}s.", "tool_error", args
    except Exception as exc:                       # transport or server failure
        return f"ERROR: calling {name} failed: {exc}", "tool_error", args

    text = "\n".join(getattr(block, "text", "") for block in result.content).strip()
    if result.is_error:
        return f"ERROR: the tool reported a failure: {text}", "tool_error", args
    if len(text) > MAX_OBSERVATION_CHARS:          # keep the context from growing unbounded
        text = text[:MAX_OBSERVATION_CHARS] + f"\n...[truncated {len(text) - MAX_OBSERVATION_CHARS} chars]"
    return text or "(the tool returned no text)", "ok", args


# =============================================================================
# The ReAct loop
# =============================================================================

async def run_agent(session: ClientSession, question: str, ask_llm: Callable,
                    max_steps: int = MAX_STEPS, verbose: bool = True) -> dict:
    """Run the Thought -> Action -> Observation loop until a final answer or MAX_STEPS."""
    mcp_tools = {t.name: t for t in (await session.list_tools()).tools}
    llm_tools = mcp_tools_to_ollama_format(list(mcp_tools.values()))

    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": question}]
    trace: list[dict] = []
    call_history: dict[str, int] = {}
    retrieved_sources: set[str] = set()
    tool_calls_made = 0
    nudged = False

    def log(text: str = "") -> None:
        if verbose:
            print(text)

    log(f"\nQUESTION: {question}\nTools: {sorted(mcp_tools)} | max steps: {max_steps}")

    for step in range(1, max_steps + 1):
        t0 = time.time()
        decision = ask_llm(messages, llm_tools)                       # ---- REASON
        entry = {"iteration": step, "thought": decision["thinking"], "actions": []}
        log(f"\n{'-' * 30} Iteration {step} {'-' * 30}")
        if decision["thinking"]:
            log(f"Thought    : {shorten(decision['thinking'], 600)}")

        # ---- Final answer (no tool requested) -------------------------------------
        if not decision["tool_calls"]:
            if tool_calls_made == 0 and not nudged:
                nudged = True
                entry["decision"] = "answered without any evidence -> application nudges it to use tools"
                log(f"Decision   : {entry['decision']}")
                messages += [{"role": "assistant", "content": decision["content"]},
                             {"role": "user", "content": NUDGE}]
                trace.append(entry)
                continue
            entry["decision"] = "final_answer"
            entry["seconds"] = round(time.time() - t0, 1)
            trace.append(entry)
            answer = decision["content"]
            cited = set(re.findall(r"[\w-]+\.txt", answer))
            unsupported = sorted(cited - retrieved_sources)
            log("Decision   : FINAL ANSWER (enough evidence, stop looping)")
            if unsupported:
                answer += ("\n\n[Application check] This answer cites file(s) that were never "
                           f"retrieved: {unsupported}. Treat those statements as unverified.")
            return {"question": question, "answer": answer, "stopped": "final_answer",
                    "iterations": step, "tool_calls": tool_calls_made,
                    "sources": sorted(retrieved_sources), "trace": trace}

        # ---- One or more tool calls ------------------------------------------------
        messages.append({"role": "assistant", "content": decision["content"],
                         "tool_calls": [{"function": {"name": n, "arguments": a}}
                                        for n, a in decision["tool_calls"]]})
        for name, raw_args in decision["tool_calls"]:
            log(f"Action     : {name}({json.dumps(raw_args, ensure_ascii=False)})")
            observation, status, args = await execute_tool(               # ---- ACT
                session, mcp_tools, name, raw_args, call_history)
            if status == "ok":
                tool_calls_made += 1
                call_history[f"{name}:{json.dumps(args, sort_keys=True)}"] = step
                retrieved_sources.update(re.findall(r"source: ([\w-]+\.txt)", observation))
                if name == "get_document":
                    retrieved_sources.add(args.get("name", ""))
            messages.append({"role": "tool", "tool_name": name, "content": observation})  # ---- OBSERVE
            log(f"Observation: [{status}] {shorten(observation, 500)}")
            entry["actions"].append({"tool": name, "arguments": raw_args, "status": status,
                                     "observation": observation})
        entry["decision"] = "call tool(s), then reason again"
        entry["seconds"] = round(time.time() - t0, 1)
        trace.append(entry)

    # ---- Iteration limit reached --------------------------------------------------
    safe = (f"I could not finish researching this within {max_steps} steps, so I won't guess. "
            f"Sources I consulted: {sorted(retrieved_sources) or 'none'}. "
            "Please ask the cafe staff directly for anything not covered above.")
    log(f"\nStopped: max steps ({max_steps}) reached -> safe stop message")
    return {"question": question, "answer": safe, "stopped": "max_steps", "iterations": max_steps,
            "tool_calls": tool_calls_made, "sources": sorted(retrieved_sources), "trace": trace}


def shorten(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit] + f" ...[{len(text) - limit} more chars]"


def save_trace(result: dict, stem: str) -> None:
    """Write the trace as JSON and as a Markdown table for the report."""
    (RESULTS / f"{stem}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = ["| # | Thought (summary) | Selected tool | Arguments | Result (summary) | Next decision |",
            "|---|---|---|---|---|---|"]
    trace = result["trace"]
    for i, it in enumerate(trace):
        nxt = trace[i + 1] if i + 1 < len(trace) else None
        if nxt is None:
            next_decision = "stop: " + result["stopped"]
        elif nxt["actions"]:
            next_decision = "call " + ", ".join(a["tool"] for a in nxt["actions"])
        else:
            next_decision = nxt["decision"]
        thought = shorten(it["thought"], 220).replace("|", "/") or "-"
        if not it["actions"]:
            rows.append(f"| {it['iteration']} | {thought} | - | - | {it['decision']} | {next_decision} |")
        for a in it["actions"]:
            rows.append(f"| {it['iteration']} | {thought} | `{a['tool']}` | `{json.dumps(a['arguments'], ensure_ascii=False)}` | "
                        f"[{a['status']}] {shorten(a['observation'], 160).replace('|', '/')} | {next_decision} |")
    md = (f"# ReAct trace\n\n**Question:** {result['question']}\n\n"
          f"**Stopped by:** {result['stopped']} after {result['iterations']} iteration(s), "
          f"{result['tool_calls']} successful tool call(s). **Sources:** {', '.join(result['sources'])}\n\n"
          + "\n".join(rows) + f"\n\n## Final answer\n\n{result['answer']}\n")
    (RESULTS / f"{stem}.md").write_text(md, encoding="utf-8")
    print(f"\nsaved -> {RESULTS / (stem + '.json')} and .md")


async def main() -> None:
    parser = argparse.ArgumentParser(description="ReAct agent over the cafe MCP tools")
    parser.add_argument("question", nargs="?", default=CHALLENGE)
    parser.add_argument("--max-steps", type=int, default=MAX_STEPS)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--no-think", action="store_true", help="disable the model's visible reasoning")
    parser.add_argument("--out", default="part_d_trace_challenge")
    a = parser.parse_args()

    print(f"model: {a.model} | thinking: {not a.no_think}")
    async with stdio_client(SERVER, errlog=subprocess.DEVNULL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await run_agent(session, a.question, make_ollama_llm(a.model, not a.no_think), a.max_steps)

    print("\n" + "=" * 72 + "\nFINAL ANSWER\n" + "=" * 72)
    print(result["answer"])
    print(f"\n(stopped by {result['stopped']}; {result['iterations']} iteration(s); "
          f"{result['tool_calls']} tool call(s); sources: {result['sources']})")
    save_trace(result, a.out)


if __name__ == "__main__":
    asyncio.run(main())
