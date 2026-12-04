"""
Part C: LLM + MCP + RAG over several cafe topics, plus questions with no answer.

    uv run python assignment/part_c/c1_llm_rag_questions.py            # all questions
    uv run python assignment/part_c/c1_llm_rag_questions.py --only-missing

The flow per question is the starter's one-shot RAG (steps/04_rag.py), logged
stage by stage so it can be shown in the report/video:

    [1] user question
    [2] LLM tool decision         ollama.chat(question, tools=MCP tool definitions)
    [3] MCP tool invocation       session.call_tool(name, args)  -> JSON-RPC tools/call
    [4] retrieved context         the text the MCP server sent back
    [5] LLM response              ollama.chat(prompt with context)

Item 15 (missing information): questions whose answer is NOT in the cafe
documents are run twice:

    baseline  - the starter's prompt ("Answer ... using only the reference material")
    guarded   - two safeguards added:
                (a) prompt level: an explicit refusal rule + "quote the source file"
                (b) application level: if the best retrieval distance is worse than
                    DISTANCE_GATE, the app warns the model that the evidence is weak
                    (the app, not the LLM, decides that the evidence is weak)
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

import ollama
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from client.main import mcp_tools_to_ollama_format

sys.stdout.reconfigure(encoding="utf-8")
MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:1.7b")
RESULTS = Path(__file__).parents[1] / "results"
RESULTS.mkdir(exist_ok=True)
SERVER = StdioServerParameters(command="uv", args=["run", "python", "-m", "server.main"], env=dict(os.environ))

# Distances above this mean "nothing in the documents is really about this".
# Calibrated from assignment/results/part_a_*.md: answerable questions land
# around 0.13-0.19 on section chunks; off-topic questions land higher.
DISTANCE_GATE = 0.20

ANSWERABLE = [
    ("hours", "What are your opening hours on Saturday?"),
    ("menu & prices", "How much is a cafe latte and what milk options are there?"),
    ("allergies", "I can't have dairy. Which food items are safe for me?"),
    ("location & access", "How do I get to the cafe from the train station?"),
    ("working / wifi", "Can I work on my laptop there, and is there wifi?"),
    ("staff policy", "How long is a staff break?"),
]
MISSING = [
    ("not in documents", "Do you offer a student discount?"),
    ("not in documents", "Can I order delivery through Uber Eats?"),
]

BASELINE_PROMPT = """Answer the question using only the reference material below.

[Reference]
{context}

[Question]
{question}

[Answer]"""

GUARDED_PROMPT = """You answer questions about The Wandering Kettle cafe.
Rules:
1. Use ONLY the reference material below. Do not use general knowledge or guess.
2. If the reference does not explicitly answer the question, reply:
   "I'm sorry, the cafe's documents don't contain that information." and, if
   useful, suggest asking the staff. Do not invent prices, policies or menu items.
3. When you do answer, name the source file(s) you used in brackets, e.g. [faq.txt].
{warning}
[Reference]
{context}

[Question]
{question}

[Answer]"""


def best_distance(context: str) -> float:
    found = [float(d) for d in re.findall(r"distance: ([0-9.]+)", context)]
    return min(found) if found else 1.0


async def ask(session: ClientSession, tools: list[dict], question: str, mode: str) -> dict:
    record = {"question": question, "mode": mode}
    t0 = time.time()

    # [2] LLM tool decision
    decision = ollama.chat(model=MODEL, messages=[{"role": "user", "content": question}], tools=tools)
    calls = decision.message.tool_calls or []
    if not calls:
        record.update(tool=None, answer=decision.message.content.strip())
        print(f"  [2] LLM decision : answer directly (no tool)")
        return record
    name, args = calls[0].function.name, dict(calls[0].function.arguments)
    record.update(tool=name, arguments=args)
    print(f"  [2] LLM decision : call {name}({json.dumps(args)})")

    # [3] MCP tool invocation (the application executes it, not the LLM)
    result = await session.call_tool(name, args)
    context = result.content[0].text if result.content else ""
    dist = best_distance(context)
    record.update(best_distance=dist, context_chars=len(context))
    print(f"  [3] MCP tools/call: is_error={result.is_error}, {len(context)} chars returned")
    sources = re.findall(r"source: (\S+)(?: \| section: ([^(]+))?", context)
    print(f"  [4] context      : best distance {dist:.3f}; sources "
          f"{[s[0] + (' / ' + s[1].strip() if s[1] else '') for s in sources]}")

    # [5] LLM response
    if mode == "baseline":
        prompt = BASELINE_PROMPT.format(context=context, question=question)
    else:
        warning = ""
        if dist > DISTANCE_GATE:
            warning = (f"\nWARNING from the application: the closest passage has distance {dist:.2f}, "
                       "which suggests the documents may not cover this question.\n")
            print(f"      application gate: distance {dist:.3f} > {DISTANCE_GATE} -> weak-evidence warning added")
        prompt = GUARDED_PROMPT.format(context=context, question=question, warning=warning)
    answer = ollama.chat(model=MODEL, messages=[{"role": "user", "content": prompt}], think=False)
    record.update(answer=answer.message.content.strip(), seconds=round(time.time() - t0, 1))
    return record


async def main(only_missing: bool) -> None:
    runs = [] if only_missing else [(topic, q, "baseline") for topic, q in ANSWERABLE]
    runs += [(topic, q, mode) for topic, q in MISSING for mode in ("baseline", "guarded")]

    records = []
    async with stdio_client(SERVER, errlog=subprocess.DEVNULL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = mcp_tools_to_ollama_format((await session.list_tools()).tools)
            print(f"model: {MODEL}; MCP tools: {[t['function']['name'] for t in tools]}\n")
            for topic, question, mode in runs:
                print("=" * 78)
                print(f"[1] ({topic}, {mode}) {question}")
                rec = await ask(session, tools, question, mode)
                rec["topic"] = topic
                print(f"  [5] answer:\n      " + rec["answer"].replace("\n", "\n      ") + "\n")
                records.append(rec)

    name = "part_c_missing.json" if only_missing else "part_c_rag_questions.json"
    (RESULTS / name).write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"saved -> {RESULTS / name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only-missing", action="store_true")
    asyncio.run(main(parser.parse_args().only_missing))
