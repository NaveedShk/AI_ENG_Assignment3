# AI Engineering – Assignment 3: Knowledge Assistant Bot (MCP • RAG • ReAct)

**Sheikh Naveed Azeemi · 23K-0003**

A question-answering assistant for **The Wandering Kettle**, a fictional café, built in four parts:

| Part | What | Main files |
|---|---|---|
| A | RAG pipeline: embeddings → ChromaDB → similarity search, plus a retrieval **improvement** (section chunks + metadata) | `steps/01_chromadb.py`, `src/server/sections.py`, `assignment/part_a/*` |
| B | Retrieval exposed through **MCP** (raw JSON-RPC and the official SDK), traced on the wire | `steps/02_mcp_raw.py`, `steps/03_mcp_sdk.py`, `src/server/main.py`, `assignment/part_b/*` |
| C | **LLM + RAG**: the LLM picks an MCP tool, the app runs it, the LLM answers from the context; missing-information safeguard | `steps/04_rag.py`, `src/client/main.py`, `assignment/part_c/*` |
| D | **Iterative ReAct agent**, a hand-written loop with safeguards and traces | `assignment/part_d/react_agent.py`, `assignment/part_d/test_react_agent.py` |

The report is in [`report/`](report/), the video walkthrough script in [`report/video_demo_script.md`](report/video_demo_script.md),
and every run's saved output in [`assignment/results/`](assignment/results/).

Built on the starter project **[t-ishii66/mcp-rag-from-scratch](https://github.com/t-ishii66/mcp-rag-from-scratch)**
(its original README is kept at [`docs/STARTER_README.md`](docs/STARTER_README.md)).

---

## What I added to the starter

* **`src/server/sections.py`**: splits each document at its ALL-CAPS headings and indexes one chunk per section, with `source`, `section`, `title` and `chunk` metadata, into a second collection called `sections`.
* **`src/server/main.py`**: a fourth MCP tool, **`search_sections(query, top_k=3)`**, which returns focused sections instead of whole files. It validates its input and raises on an empty query.
* **`src/server/indexer.py`**: builds both collections (`documents` = baseline, `sections` = improvement).
* **`assignment/`**: test, comparison and trace scripts for each part, plus the ReAct agent and its tests.

## Setup

Everything runs locally and needs no API key. There are two ways to run it.

### Option 1: native (Windows / macOS / Linux), used for the results in this repo

```bash
# 1. Python 3.11+ and uv
pip install uv

# 2. Dependencies (on Windows, if the pinned 3.14 interpreter cannot be used, point uv at your Python)
uv sync                      # or: uv sync --python 3.12

# 3. Ollama (https://ollama.com/download), then the models
ollama pull qwen3:1.7b       # starter default
ollama pull qwen3:4b         # used for the Part D agent (more reliable multi-step tool use)

# 4. Build the vector index (both collections)
uv run python -m server.indexer
```

**Windows notes** (from getting this running on Windows 11):

* PyTorch needs a current *Microsoft Visual C++ Redistributable* (`winget install Microsoft.VCRedist.2015+.x64`); with the old 2015 runtime, `import torch` fails with WinError 1114.
* If **Smart App Control** is on, it can block unsigned DLLs ("An Application Control policy has blocked this file"). Here it blocked SciPy 1.18 and the `pytest.exe` launcher. The workaround that kept Smart App Control on:
  ```powershell
  uv pip install "scipy==1.14.1"     # an older, widely used build that is allowed
  $env:UV_NO_SYNC = "1"              # stop `uv run` from re-syncing back to the lockfile
  $env:UV_PYTHON  = "3.12"
  uv run python -m pytest            # instead of `uv run pytest`
  ```
* The ReAct agent with `qwen3:4b` takes about 20 minutes for the challenge request on a 4 GB GPU; `--no-think` makes it faster.

### Option 2: Docker (the starter's route)

```bash
docker compose up -d
docker compose exec ollama ollama pull qwen3:1.7b
docker compose exec app uv run python -m server.indexer
# then prefix every command below with:  docker compose exec app
```

## Running each part

```bash
# ---- Part A: RAG pipeline ------------------------------------------------------
uv run python steps/01_chromadb.py                          # starter: load -> embed -> store -> search
uv run python assignment/part_a/a1_retrieval_tests.py       # 9 test questions + relevance verdicts
uv run python assignment/part_a/a2_semantic_vs_keyword.py   # semantic vs exact keyword matching
uv run python assignment/part_a/a3_compare_improvement.py   # baseline vs section chunks + metadata

# ---- Part B: MCP ---------------------------------------------------------------
uv run python steps/02_mcp_raw.py                           # raw JSON-RPC, no SDK
uv run python steps/03_mcp_sdk.py                           # the same with the official SDK
uv run python assignment/part_b/b1_trace_tool_call.py       # full wire trace -> results/part_b_mcp_trace.json

# ---- Part C: LLM + RAG ---------------------------------------------------------
uv run python steps/04_rag.py                               # starter one-shot RAG
uv run python assignment/part_c/c1_llm_rag_questions.py     # 6 topics + 2 unanswerable (baseline vs guarded)
uv run python -m client.main                                # interactive client (RAG_DEBUG=1 shows JSON-RPC)

# ---- Part D: ReAct agent -------------------------------------------------------
OLLAMA_MODEL=qwen3:4b uv run python assignment/part_d/react_agent.py                # challenge request
OLLAMA_MODEL=qwen3:4b uv run python assignment/part_d/react_agent.py --out part_d_trace_simple \
    "What time do you close on Friday?"                                              # stops after one tool
uv run python -m pytest assignment/part_d -v                                         # safeguard tests (scripted LLM)

# ---- starter test-suite (NOTE: rebuilds chroma_db - don't run it while an agent is running) ----
uv run python -m pytest
```

On Windows PowerShell, set the model with `$env:OLLAMA_MODEL="qwen3:4b"` instead of the `OLLAMA_MODEL=...` prefix.
