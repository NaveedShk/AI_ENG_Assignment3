"""
Small helpers shared by the assignment scripts.

Opens the two ChromaDB collections (building them first if they are missing):

    documents  - the starter's baseline: one whole file = one vector
    sections   - the improvement: one heading-section = one vector, with metadata
"""

import os
import sys

os.environ["TQDM_DISABLE"] = "1"

from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from server.config import CONFIG
from server.indexer import index_documents
from server.sections import index_sections

# Windows consoles default to cp1252; make sure arrows / Japanese text print.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

QUERY_PREFIX = "query: "
DOC_PREFIX = "passage: "
RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)

EMBEDDING_FUNCTION = SentenceTransformerEmbeddingFunction(model_name=CONFIG["embedding_model"])


def open_collections() -> tuple:
    """Return (documents, sections), indexing the cafe files if needed."""
    client = chromadb.PersistentClient(path=str(CONFIG["chroma_path"]))
    names = [c.name for c in client.list_collections()]
    if "documents" not in names:
        index_documents(CONFIG["documents_path"], CONFIG["chroma_path"])
    if "sections" not in names:
        index_sections(CONFIG["documents_path"], CONFIG["chroma_path"])
    documents = client.get_collection("documents", embedding_function=EMBEDDING_FUNCTION)
    sections = client.get_collection("sections", embedding_function=EMBEDDING_FUNCTION)
    return documents, sections


def query(collection, question: str, top_k: int) -> list[dict]:
    """Run one query and flatten ChromaDB's nested result into a list of hits."""
    r = collection.query(query_texts=[QUERY_PREFIX + question], n_results=top_k)
    return [
        {"id": i, "text": d.removeprefix(DOC_PREFIX), "meta": m, "distance": dist}
        for i, d, m, dist in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])
    ]
