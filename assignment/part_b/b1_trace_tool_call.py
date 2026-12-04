"""
Part B, items 7 and 10: trace an MCP session at the JSON-RPC level.

    uv run python assignment/part_b/b1_trace_tool_call.py

Like steps/02_mcp_raw.py, no SDK is used: the client writes newline-delimited
JSON-RPC 2.0 to the server's stdin and reads replies from its stdout. Every
message is recorded with its direction, then saved (sanitised: long texts
shortened) to assignment/results/part_b_mcp_trace.json so it can be quoted in
the report.

Exchanges performed:
    1. initialize                 (request,      id=1)  -> server info + capabilities
    2. notifications/initialized  (notification, no id) -> nothing comes back
    3. tools/list                 (request,      id=2)  -> tool names + inputSchema
    4. tools/call search_sections (request,      id=3)  -> retrieved passages
    5. tools/call unknown tool    (request,      id=4)  -> how MCP reports an error
"""

import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
RESULTS = Path(__file__).parents[1] / "results"
RESULTS.mkdir(exist_ok=True)

trace: list[dict] = []


def shorten(obj, limit: int = 300):
    """Sanitise for the report: cut long strings, keep structure intact."""
    if isinstance(obj, str) and len(obj) > limit:
        return obj[:limit] + f"... [{len(obj) - limit} more chars]"
    if isinstance(obj, dict):
        return {k: shorten(v, limit) for k, v in obj.items()}
    if isinstance(obj, list):
        return [shorten(v, limit) for v in obj]
    return obj


def send(proc: subprocess.Popen, msg: dict) -> None:
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    trace.append({"direction": "client -> server", "message": msg})
    print(f"\n>>> client -> server\n{json.dumps(shorten(msg, 160), indent=2)}")


def receive(proc: subprocess.Popen) -> dict:
    msg = json.loads(proc.stdout.readline())
    trace.append({"direction": "server -> client", "message": msg})
    print(f"\n<<< server -> client\n{json.dumps(shorten(msg, 160), indent=2)}")
    return msg


def main() -> None:
    proc = subprocess.Popen(
        ["uv", "run", "python", "-m", "server.main"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, encoding="utf-8",
    )
    try:
        print("=" * 70 + "\n[1] initialize handshake\n" + "=" * 70)
        send(proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "assignment-trace-client", "version": "1.0"}}})
        receive(proc)
        send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})

        print("\n" + "=" * 70 + "\n[2] tools/list - discovery\n" + "=" * 70)
        send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = receive(proc)["result"]["tools"]
        print("\n   discovered tools:", [t["name"] for t in tools])

        print("\n" + "=" * 70 + "\n[3] tools/call - invoke search_sections\n" + "=" * 70)
        send(proc, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "search_sections", "arguments": {"query": "can I bring my dog", "top_k": 2}}})
        result = receive(proc)
        print("\n   full text returned by the tool:\n")
        print("   " + result["result"]["content"][0]["text"].replace("\n", "\n   "))

        print("\n" + "=" * 70 + "\n[4] tools/call with a tool that does not exist\n" + "=" * 70)
        send(proc, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
            "name": "book_table", "arguments": {"people": 2}}})
        receive(proc)
    finally:
        proc.stdin.close()
        proc.wait(timeout=30)

    out = RESULTS / "part_b_mcp_trace.json"
    out.write_text(json.dumps(shorten(trace), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nsaved sanitised trace -> {out}")


if __name__ == "__main__":
    main()
