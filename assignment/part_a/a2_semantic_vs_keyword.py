"""
Part A, item 4: where semantic search beats exact keyword matching.

    uv run python assignment/part_a/a2_semantic_vs_keyword.py

A naive keyword search ranks files by how many of the question's words occur
in them. Semantic search ranks them by the cosine distance between embedding
vectors. The questions below are phrased with words that do NOT appear in the
answering document, which is what real users do.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from rag_common import RESULTS_DIR, open_collections, query  # noqa: E402
from server.config import CONFIG  # noqa: E402

STOPWORDS = set("a an the i im i'm my me you your do does is are can to of in on for and or what how when where who there any it be because something".split())

CASES = [
    # (question, file that really answers it, why)
    ("Is the cafe shut midweek?", "hours_access.txt", "document says 'closed every Wednesday'"),
    ("I'm vegan - is there anything I can eat?", "allergens.txt", "document says 'fully plant based', never 'vegan'"),
    ("I want something warm to drink because it is freezing outside", "menu_drinks.txt", "document says 'steaming', 'temperature drops below ten degrees'"),
]


def tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOPWORDS}


def keyword_search(files: dict[str, str], question: str) -> list[tuple[str, int]]:
    """Rank files by the number of distinct question words they contain."""
    q = tokens(question)
    scores = [(name, len(q & tokens(text))) for name, text in files.items()]
    return sorted(scores, key=lambda s: -s[1])


def main() -> None:
    documents, _ = open_collections()
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(CONFIG["documents_path"].glob("*.txt"))}
    out = ["# Part A - semantic search vs keyword matching\n"]

    for question, truth, why in CASES:
        kw = keyword_search(files, question)
        sem = query(documents, question, 3)
        q_words = sorted(tokens(question))
        in_truth = [w for w in q_words if w in tokens(files[truth])]
        lines = [
            f"Question       : {question}",
            f"Correct source : {truth} ({why})",
            f"Query words    : {q_words}",
            f"  ...found in {truth}: {in_truth or 'none'}",
            f"Keyword top-3  : {[f'{n} ({s} words)' for n, s in kw[:3]]}",
            f"Semantic top-3 : {[f'{h['id']} ({h['distance']:.3f})' for h in sem]}",
            f"Keyword correct? {'yes' if kw[0][0] == truth and kw[0][1] > 0 else 'NO'}   "
            f"Semantic correct? {'yes' if sem[0]['id'] == truth else 'NO'}",
        ]
        print("\n".join(lines) + "\n")
        out.append("```\n" + "\n".join(lines) + "\n```\n")

    (RESULTS_DIR / "part_a_semantic_vs_keyword.md").write_text("\n".join(out), encoding="utf-8")
    print(f"saved -> {RESULTS_DIR / 'part_a_semantic_vs_keyword.md'}")


if __name__ == "__main__":
    main()
