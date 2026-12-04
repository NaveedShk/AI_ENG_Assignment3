"""
Retrieval improvement (Assignment Part A, item 5): section-level chunks + metadata

The starter project stores one whole file as one ChromaDB document. That works,
but a hit always returns the *entire* file (e.g. all of faq.txt for a question
about dogs), so the LLM receives a lot of unrelated text and the distance score
describes the whole file rather than the part that actually answers.

Every cafe document is organised under short ALL-CAPS headings
("ANIMALS", "PAYMENT", "WITHOUT MILK", ...). This module splits each file at
those headings, so one heading + its paragraphs becomes one chunk, and attaches
metadata to every chunk:

    source   - the file the chunk came from       (e.g. "faq.txt")
    section  - the heading of the chunk           (e.g. "ANIMALS")
    title    - the document title line            (e.g. "The Wandering Kettle - Questions We Get Asked")
    chunk    - position of the chunk in its file  (0, 1, 2, ...)

The document title is prepended to the chunk text before embedding, so a short
chunk such as "NUTS / We do not use peanuts..." still carries the context
"this is about ingredients and dietary notes".

The result lives in a second collection, "sections", next to the starter's
"documents" collection, so both can be compared side by side.
"""

import os

os.environ["TQDM_DISABLE"] = "1"

from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from server.config import CONFIG

SECTIONS_COLLECTION = "sections"
E5_DOCUMENT_PREFIX = "passage: "


def is_heading(line: str) -> bool:
    """A heading is a short line written entirely in capitals, e.g. "ANIMALS"."""
    stripped = line.strip()
    return (
        bool(stripped)
        and stripped == stripped.upper()
        and any(ch.isalpha() for ch in stripped)
        and len(stripped) < 40
    )


def split_into_sections(filename: str, text: str) -> list[dict]:
    """
    Split one cafe document into heading-based chunks.

    Returns:
        [{"id": "faq.txt#9", "text": "...", "metadata": {...}}, ...]
    """
    lines = text.strip().splitlines()
    title = lines[0].strip()          # "The Wandering Kettle - ..."
    chunks: list[dict] = []
    section = None
    body: list[str] = []

    def flush() -> None:
        content = "\n".join(body).strip()
        if section and content:
            chunks.append({
                "id": f"{filename}#{len(chunks)}",
                "text": f"{title}\n{section}\n{content}",
                "metadata": {
                    "source": filename,
                    "section": section,
                    "title": title,
                    "chunk": len(chunks),
                },
            })

    for line in lines[1:]:
        if is_heading(line):
            flush()
            section, body = line.strip(), []
        else:
            body.append(line)
    flush()
    return chunks


def load_sections(documents_path: Path) -> list[dict]:
    """Split every .txt file in the folder into sections."""
    chunks: list[dict] = []
    for txt_file in sorted(documents_path.glob("*.txt")):
        chunks.extend(split_into_sections(txt_file.name, txt_file.read_text(encoding="utf-8")))
    return chunks


def index_sections(documents_path: Path, chroma_path: Path) -> int:
    """Build (or rebuild) the "sections" collection. Returns the chunk count."""
    print("\n=== Indexing sections (improvement: chunking + metadata) ===")
    chunks = load_sections(documents_path)

    client = chromadb.PersistentClient(path=str(chroma_path))
    if SECTIONS_COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(SECTIONS_COLLECTION)

    collection = client.create_collection(
        name=SECTIONS_COLLECTION,
        embedding_function=SentenceTransformerEmbeddingFunction(model_name=CONFIG["embedding_model"]),
    )
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[E5_DOCUMENT_PREFIX + c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    per_file: dict[str, int] = {}
    for c in chunks:
        per_file[c["metadata"]["source"]] = per_file.get(c["metadata"]["source"], 0) + 1
    for name, n in per_file.items():
        print(f"  {name}: {n} sections")
    print(f"=== Done: {len(chunks)} sections indexed ===")
    return len(chunks)


if __name__ == "__main__":
    index_sections(CONFIG["documents_path"], CONFIG["chroma_path"])
