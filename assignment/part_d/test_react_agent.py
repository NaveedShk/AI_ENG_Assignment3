"""
Deterministic tests for the ReAct loop's safeguards (Part D, requirement 19).

    uv run pytest assignment/part_d -v

A real LLM rarely makes the mistakes we need to prove we handle, so here the
LLM is replaced by a *scripted* one that returns pre-written decisions. The MCP
server, the tool execution and the loop itself are the real ones.
"""

import os
import subprocess
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, str(Path(__file__).parent))
from react_agent import run_agent, validate_arguments  # noqa: E402

SERVER = StdioServerParameters(command="uv", args=["run", "python", "-m", "server.main"], env=dict(os.environ))


def scripted_llm(decisions: list[dict]):
    """A fake ask_llm that replays decisions and records what it was shown."""
    seen: list[list[dict]] = []

    def ask_llm(messages, tools):
        seen.append([dict(m) for m in messages])
        d = decisions[min(len(seen) - 1, len(decisions) - 1)]
        return {"thinking": d.get("thinking", ""), "content": d.get("content", ""),
                "tool_calls": d.get("tool_calls", [])}
    ask_llm.seen = seen
    return ask_llm


def call(name, args):
    return {"tool_calls": [(name, args)]}


FINAL = {"content": "Confirmed by the cafe documents:\n- Dogs may use the terrace [faq.txt / ANIMALS]"}


async def run(decisions, max_steps=6):
    llm = scripted_llm(decisions)
    async with stdio_client(SERVER, errlog=subprocess.DEVNULL) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await run_agent(session, "test question", llm, max_steps=max_steps, verbose=False)
    return result, llm


# --- pure validation (no server needed) -----------------------------------------

SCHEMA = {"type": "object", "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},
          "required": ["query"]}


def test_validate_accepts_json_string_and_coerces_types():
    args, err = validate_arguments(SCHEMA, '{"query": "dogs", "top_k": "2"}')
    assert err is None and args == {"query": "dogs", "top_k": 2}


def test_validate_rejects_bad_json_missing_and_wrong_type():
    assert "not valid JSON" in validate_arguments(SCHEMA, "{query: dogs")[1]
    assert "missing required" in validate_arguments(SCHEMA, {"top_k": 3})[1]
    assert "must be of type integer" in validate_arguments(SCHEMA, {"query": "x", "top_k": "two"})[1]


def test_validate_drops_unknown_keys():
    args, err = validate_arguments(SCHEMA, {"query": "x", "colour": "red"})
    assert err is None and args == {"query": "x"}


# --- the loop against the real MCP server -----------------------------------------

async def test_multi_step_then_final_answer():
    result, _ = await run([call("search_sections", {"query": "pets on the terrace"}),
                           call("search_sections", {"query": "nut allergy"}), FINAL])
    assert result["stopped"] == "final_answer"
    assert result["tool_calls"] == 2
    assert {"faq.txt", "allergens.txt"} <= set(result["sources"])


async def test_invalid_tool_name_is_reported_back_to_llm():
    result, llm = await run([call("book_table", {"people": 2}), call("search", {"query": "dog"}), FINAL])
    first_obs = result["trace"][0]["actions"][0]
    assert first_obs["status"] == "invalid_tool"
    assert "no tool named 'book_table'" in first_obs["observation"]
    # the error really was put into the history the LLM saw next
    assert any(m["role"] == "tool" and "book_table" in m["content"] for m in llm.seen[1])
    assert result["stopped"] == "final_answer"


async def test_malformed_arguments_are_rejected_not_executed():
    result, _ = await run([call("search_sections", "{query: oops"),
                           call("get_document", {}),
                           call("search_sections", {"query": "x", "top_k": "lots"}), FINAL])
    statuses = [it["actions"][0]["status"] for it in result["trace"][:3]]
    assert statuses == ["invalid_args"] * 3
    assert result["tool_calls"] == 0


async def test_tool_error_is_caught():
    # an all-space query passes the schema check but the server tool raises
    result, _ = await run([call("search_sections", {"query": "   "}), call("search", {"query": "dog"}), FINAL])
    assert result["trace"][0]["actions"][0]["status"] == "tool_error"
    assert result["stopped"] == "final_answer"


async def test_repeated_call_is_not_reexecuted():
    same = call("search_sections", {"query": "dogs"})
    result, _ = await run([same, same, FINAL])
    assert [it["actions"][0]["status"] for it in result["trace"][:2]] == ["ok", "repeated"]
    assert result["tool_calls"] == 1


async def test_max_steps_gives_safe_stop():
    queries = [call("search_sections", {"query": f"question {i}"}) for i in range(10)]
    result, _ = await run(queries, max_steps=3)
    assert result["stopped"] == "max_steps"
    assert "won't guess" in result["answer"]


async def test_answer_without_evidence_is_nudged_once():
    result, llm = await run([{"content": "Sure, cats are fine!"}, call("search", {"query": "cat"}), FINAL])
    assert "nudges" in result["trace"][0]["decision"]
    assert result["tool_calls"] == 1 and result["stopped"] == "final_answer"


async def test_citation_of_unretrieved_file_is_flagged():
    bogus = {"content": "Dogs are fine [faq.txt]. Cats get free milk [cats_policy.txt]."}
    result, _ = await run([call("search_sections", {"query": "dogs"}), bogus])
    assert "never retrieved: ['cats_policy.txt']" in result["answer"]
