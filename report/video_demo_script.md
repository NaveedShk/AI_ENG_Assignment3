# Video demo script (≈12–15 min)

Run every command from the project folder. Before recording:
`ollama list` (qwen3:1.7b and qwen3:4b present), `uv run python -m server.indexer` (index built).
Windows PowerShell: set `$env:UV_NO_SYNC="1"; $env:UV_PYTHON="3.12"` if you use the Smart-App-Control workaround from the README.

Tip: the LLM steps are slow on a laptop GPU. Record them in advance, or cut the waiting time while editing.

---

## 0. Intro (30 s)
- "This is a question-answering assistant for the fictional café *The Wandering Kettle*, in four parts: RAG, MCP, LLM + RAG, and a ReAct agent."
- Show the repo tree: `data/documents` (7 café files), `src/server` (MCP server + indexer), `src/client`, `steps/`, `assignment/`.

## Part A: RAG pipeline (3 min)

**Item 1: run the vector database example**
```
uv run python steps/01_chromadb.py
```
**Item 2: explain the pipeline** (open `src/server/indexer.py` and `steps/01_chromadb.py`):
- *Load*: `glob("*.txt")` + `read_text()`, one file = one document.
- *Embed*: `SentenceTransformerEmbeddingFunction("intfloat/multilingual-e5-small")` turns text into a 384-dim vector; prefix `passage: ` on documents, `query: ` on queries (an E5 convention).
- *Store*: `collection.add(ids, documents, metadatas)`; ChromaDB calls the embedding function and stores vector + text + metadata (persistent mode → `chroma_db/`).
- *Search*: `collection.query(query_texts, n_results=k)` embeds the question and returns the k nearest vectors by **cosine distance** (smaller = closer). Point at section [5] of the output: the distance computed by hand with numpy equals ChromaDB's.

**Item 3: five or more test questions**
```
uv run python assignment/part_a/a1_retrieval_tests.py
```
For each question, read out the top file, its distance, the evidence section and the verdict. Note: 8/9 relevant. The Japanese question ranks faq.txt only 2nd (0.2331 vs 0.2324), so it counts as partial.

**Item 4: concepts + semantic vs keyword**
```
uv run python assignment/part_a/a2_semantic_vs_keyword.py
```
"Is the café shut midweek?": none of the words *shut / midweek* appear in hours_access.txt (it says *closed every Wednesday*). Keyword search fails, semantic search finds it. The same happens for *vegan* vs *plant based*.

**Item 5: improvement**
```
uv run python assignment/part_a/a3_compare_improvement.py
```
Show `src/server/sections.py`: it splits files at ALL-CAPS headings and adds `source / section / title / chunk` metadata.
Result: section hit@1 15/16, and context sent to the LLM drops from about 7,300 to about 1,050 characters (−86%).
The one miss ("Why is it called…" → THE OWNER instead of THE NAME) is still in the top 3.

## Part B: MCP (3 min)

**Items 6–7: raw JSON-RPC**
```
uv run python steps/02_mcp_raw.py
```
Point out: `initialize` (id=1) → the server replies with capabilities + protocol version; `notifications/initialized` has **no id**, so it is a notification and nothing comes back; `tools/list` = discovery (names, descriptions, `inputSchema`); `tools/call` = invocation by name + arguments.

**Items 8–9: SDK version**
```
uv run python steps/03_mcp_sdk.py
```
Server = `src/server/main.py` (`MCPServer("rag-search-server")`, tools registered with `@mcp.tool()`), run as a child process over stdio.
Client = `ClientSession` in `steps/03_mcp_sdk.py` / `src/client/main.py`.
Tools: `search`, `search_sections` (my addition), `list_documents`, `get_document`.

**Item 10: trace one call**
```
uv run python assignment/part_b/b1_trace_tool_call.py
```
Follow request id=3 (`tools/call search_sections {"query": "can I bring my dog", "top_k": 2}`) → the server embeds the query, queries ChromaDB, formats the text → the response with the same id=3, `content[0].text`, `isError: false`.
Also show id=4: an unknown tool comes back as `isError: true`.

**Item 11: MCP vs functionality**: say in your own words: "MCP is the contract and the transport: how the client *discovers* tools (tools/list) and *invokes* them (tools/call) as JSON-RPC over stdio. The search itself is ordinary Python code (`collection.query`) inside the server. I could swap ChromaDB for another engine without changing the client, or call the same tool from any MCP client."

## Part C: LLM + RAG (2.5 min)

**Item 12**
```
uv run python steps/04_rag.py
```
**Items 13–14**
```
uv run python assignment/part_c/c1_llm_rag_questions.py
```
Narrate the stages printed for each question: [1] question → [2] the LLM returns a *tool call* (name + args), not an answer → [3] **the application** sends `tools/call` over MCP → [4] retrieved context (sources + distances) → [5] the second LLM call answers from that context.
Topics: hours, prices/milk, dairy, directions, wifi/working, staff breaks.

**Item 15: missing information**
- "Do you offer a student discount?": the **baseline** prompt fabricates "No, we do not offer a student discount" (an invented policy).
- **Guarded** (explicit refusal rule + cite sources + application distance gate): "I'm sorry, the café's documents don't contain that information… ask the staff."
- The same pattern holds for Uber Eats.

## Part D: ReAct agent (4 min)

Open `assignment/part_d/react_agent.py` and show the loop: `ask_llm` (Reason) → `execute_tool` (Act, done by the app) → `messages.append(role=tool)` (Observe), with `MAX_STEPS`.

**Challenge request (multi-tool case)**
```
uv run python assignment/part_d/react_agent.py
```
Walk through 3+ iterations: the Thought, the tool chosen, the arguments, the observation, and what it decides next. Show the final answer split into *Confirmed* vs *Not found*. Cats are not mentioned in the documents; only dogs (terrace) and assistance animals are.
Then show `assignment/results/part_d_trace_challenge.md`.

**Stops-and-answers case**
```
uv run python assignment/part_d/react_agent.py --out part_d_trace_simple "What time do you close on Friday?"
```
One tool call → enough evidence → final answer.

**Safeguards**
```
uv run python -m pytest assignment/part_d -v
```
Invalid tool name, malformed JSON, missing/wrong-type args, tool error, repeated call, max-steps safe stop, nudge when answering without evidence, citation check.

**Explain**
- One-shot (Part C): exactly one decision, then a fixed second call; it cannot notice that the evidence for "allergies" is still missing.
- ReAct: decision → action → observation repeats; each observation goes into the history and the next decision is made with it.
- Limitation + fix: a small local model sometimes re-queries or stops early. The repeated-call guard, step limit and nudge mitigate this; next steps would be a planner that checks each sub-question is covered, plus history summarisation for context growth.

## Close (20 s)
"The vector DB finds by meaning; MCP standardises discovery and invocation; the LLM only *chooses* tools; and the ReAct loop feeds observations back so it can decide its next action."
