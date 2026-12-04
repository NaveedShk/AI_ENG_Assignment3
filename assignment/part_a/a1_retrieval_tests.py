"""
Part A, item 3: test the retrieval with several questions and judge relevance.

    uv run python assignment/part_a/a1_retrieval_tests.py

For every question the baseline collection (one file = one vector, the
starter's design) is queried with top_k=3. The script prints the ranked files,
their cosine distances, a short evidence snippet, and a relevance verdict
against the file a human expects to hold the answer:

    RELEVANT      expected file is ranked 1st
    PARTIAL       expected file is in the top 3, but not 1st
    NOT RELEVANT  expected file is not in the top 3

The same output is saved to assignment/results/part_a_retrieval_tests.md.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from rag_common import RESULTS_DIR, open_collections, query  # noqa: E402

TOP_K = 3

# (question, files that a human would accept as the right source)
QUESTIONS = [
    ("What time do you close on Friday?", {"hours_access.txt"}),
    ("Can I bring my dog?", {"faq.txt"}),
    ("Do you have oat milk?", {"allergens.txt"}),
    ("How much does a flat white cost?", {"menu_drinks.txt"}),
    ("Is there anything vegan I can eat?", {"allergens.txt", "menu_food.txt"}),
    ("Who started the cafe and when?", {"story.txt"}),
    ("What must staff do before the cafe opens?", {"staff_handbook.txt"}),
    ("Where can I plug in my laptop?", {"faq.txt"}),
    ("支払い方法は何がありますか？", {"faq.txt"}),  # Japanese: "What payment methods are there?"
]


def evidence(sections, source: str, question: str) -> str:
    """Show which part of the top file matches: the closest section *within* that file."""
    r = sections.query(query_texts=["query: " + question], n_results=1, where={"source": source})
    meta, text = r["metadatas"][0][0], r["documents"][0][0]
    body = " ".join(text.split("\n", 2)[-1].split())  # drop the title and heading lines
    return f"[{meta['section']}] {body[:120]}..."


def main() -> None:
    documents, sections = open_collections()
    out: list[str] = ["# Part A - retrieval tests (baseline: one file = one vector, top_k=3)\n"]
    tally = {"RELEVANT": 0, "PARTIAL": 0, "NOT RELEVANT": 0}

    for n, (question, expected) in enumerate(QUESTIONS, 1):
        hits = query(documents, question, TOP_K)
        ranked = [h["id"] for h in hits]
        if ranked[0] in expected:
            verdict = "RELEVANT"
        elif expected & set(ranked):
            verdict = "PARTIAL"
        else:
            verdict = "NOT RELEVANT"
        tally[verdict] += 1

        block = [f"Q{n}: {question}", f"    expected source: {', '.join(sorted(expected))}"]
        for rank, h in enumerate(hits, 1):
            block.append(f"    #{rank} {h['id']:<20} distance={h['distance']:.4f}")
        block.append(f"    evidence in top file: {evidence(sections, hits[0]['id'], question)}")
        block.append(f"    verdict: {verdict}")
        print("\n".join(block) + "\n")
        out.append("```\n" + "\n".join(block) + "\n```\n")

    summary = f"Summary: {tally['RELEVANT']} relevant, {tally['PARTIAL']} partial, {tally['NOT RELEVANT']} not relevant out of {len(QUESTIONS)}"
    print(summary)
    out.append(f"**{summary}**\n")
    (RESULTS_DIR / "part_a_retrieval_tests.md").write_text("\n".join(out), encoding="utf-8")
    print(f"saved -> {RESULTS_DIR / 'part_a_retrieval_tests.md'}")


if __name__ == "__main__":
    main()
