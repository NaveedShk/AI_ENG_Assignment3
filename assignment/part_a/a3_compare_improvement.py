"""
Part A, item 5: measure the effect of the retrieval improvement.

    uv run python assignment/part_a/a3_compare_improvement.py

Baseline    : "documents" collection - one whole file per vector (starter design),
              queried with the starter's default top_k=5.
Improvement : "sections" collection - one heading-section per vector, with
              source/section metadata (src/server/sections.py), top_k=3.

For a labelled set of questions (each with the file AND section that a human
says answers it), the script reports:

    file hit@1      - the right file is ranked first
    section hit@1   - the right section is ranked first (only measurable with chunks)
    section hit@3   - the right section is in the top 3
    context chars   - how much text would be handed to the LLM (smaller = cheaper,
                      less distraction, less room to hallucinate from unrelated text)
    noise share     - share of that context that is NOT the answering section
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from rag_common import RESULTS_DIR, open_collections, query  # noqa: E402

# (question, expected source file, expected section heading)
EVAL_SET = [
    ("What time do you close on Friday?", "hours_access.txt", "WHEN WE ARE OPEN"),
    ("Can I bring my dog?", "faq.txt", "ANIMALS"),
    ("Is there wifi?", "faq.txt", "IS THERE WIRELESS INTERNET?"),
    ("Can I pay by card?", "faq.txt", "PAYMENT"),
    ("Do you take bookings for a big group?", "faq.txt", "DO YOU TAKE RESERVATIONS?"),
    ("Is there a car park nearby?", "hours_access.txt", "PARKING AND BICYCLES"),
    ("How do I get there from the station?", "hours_access.txt", "GETTING HERE"),
    ("Do you have oat milk?", "allergens.txt", "WITHOUT MILK"),
    ("I have a severe nut allergy, is the almond croissant safe?", "allergens.txt", "NUTS"),
    ("Is there gluten free bread?", "allergens.txt", "WITHOUT WHEAT"),
    ("How much is a flat white?", "menu_drinks.txt", "ESPRESSO BAR"),
    ("Which teas are caffeine free?", "menu_drinks.txt", "TEA AND OTHER THINGS"),
    ("What sandwiches do you sell?", "menu_food.txt", "SANDWICHES"),
    ("Are pastries cheaper late in the day?", "menu_food.txt", "PASTRY CASE"),
    ("How long are staff breaks?", "staff_handbook.txt", "SHIFTS"),
    ("Why is the cafe called The Wandering Kettle?", "story.txt", "THE NAME"),
]


def section_length(sections, source: str, section: str) -> int:
    got = sections.get(where={"$and": [{"source": source}, {"section": section}]})
    return len(got["documents"][0]) if got["documents"] else 0


def main() -> None:
    documents, sections = open_collections()
    rows = []
    totals = {"b_file1": 0, "s_file1": 0, "s_sec1": 0, "s_sec3": 0, "b_ctx": 0, "s_ctx": 0, "b_noise": 0.0, "s_noise": 0.0}

    for question, src, sec in EVAL_SET:
        base = query(documents, question, 5)
        chunk = query(sections, question, 3)
        answer_len = section_length(sections, src, sec)

        b_ctx = sum(len(h["text"]) for h in base)
        s_ctx = sum(len(h["text"]) for h in chunk)
        s_sections = [(h["meta"]["source"], h["meta"]["section"]) for h in chunk]

        r = {
            "q": question,
            "expected": f"{src} / {sec}",
            "b_top": f"{base[0]['id']} ({base[0]['distance']:.3f})",
            "s_top": f"{chunk[0]['meta']['source']} / {chunk[0]['meta']['section']} ({chunk[0]['distance']:.3f})",
            "b_file1": base[0]["id"] == src,
            "s_file1": chunk[0]["meta"]["source"] == src,
            "s_sec1": s_sections[0] == (src, sec),
            "s_sec3": (src, sec) in s_sections,
        }
        rows.append(r)
        for k in ("b_file1", "s_file1", "s_sec1", "s_sec3"):
            totals[k] += r[k]
        totals["b_ctx"] += b_ctx
        totals["s_ctx"] += s_ctx
        totals["b_noise"] += 1 - min(answer_len, b_ctx) / b_ctx
        totals["s_noise"] += 1 - (min(answer_len, s_ctx) / s_ctx if r["s_sec3"] else 0)

    n = len(EVAL_SET)
    ok = lambda b: "ok " if b else "MISS"  # noqa: E731
    lines = ["Per-question results", "-" * 110]
    for r in rows:
        lines.append(f"Q: {r['q']}")
        lines.append(f"   expected : {r['expected']}")
        lines.append(f"   baseline : [{ok(r['b_file1'])}] {r['b_top']}")
        lines.append(f"   sections : [{ok(r['s_sec1'])}] {r['s_top']}   (in top-3: {r['s_sec3']})")
    lines += [
        "",
        "Summary",
        "-" * 110,
        f"{'metric':<34}{'baseline (files, k=5)':>24}{'sections (k=3)':>20}",
        f"{'file hit@1':<34}{totals['b_file1']:>18}/{n:<5}{totals['s_file1']:>14}/{n:<5}",
        f"{'section hit@1':<34}{'n/a':>24}{totals['s_sec1']:>14}/{n:<5}",
        f"{'section hit@3':<34}{'n/a':>24}{totals['s_sec3']:>14}/{n:<5}",
        f"{'avg context chars sent to LLM':<34}{totals['b_ctx'] / n:>24.0f}{totals['s_ctx'] / n:>20.0f}",
        f"{'avg share of context that is noise':<34}{totals['b_noise'] / n:>24.0%}{totals['s_noise'] / n:>20.0%}",
    ]
    text = "\n".join(lines)
    print(text)
    (RESULTS_DIR / "part_a_improvement.md").write_text(
        "# Part A - improvement: section chunks + metadata vs whole files\n\n```\n" + text + "\n```\n",
        encoding="utf-8",
    )
    print(f"\nsaved -> {RESULTS_DIR / 'part_a_improvement.md'}")


if __name__ == "__main__":
    main()
