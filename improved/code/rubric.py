"""Read the essay-scoring rubric (Table A1, Appendix B.1) from the paper's PDF at run time.

Nothing of the rubric is typed here: the criteria and the four score descriptions come from the
word positions on the page that carries the table caption.
"""
import re
import sys

import fitz  # PyMuPDF


def read_rubric(pdf_path, caption, items):
    doc = fitz.open(pdf_path)
    page = None
    for p in doc:
        if caption in p.get_text():
            page = p
            break
    if page is None:
        sys.exit(f"STOP: caption '{caption}' not found in {pdf_path}")
    words = page.get_text("words")  # x0, y0, x1, y1, word, block, line, wordno
    # caption position: the table starts below it
    cap_y = min(w[1] for w in words if w[4] == "Table" and _line_text(words, w).startswith(caption.split(".")[0]))
    heads = sorted([w for w in words if w[4] == "Score" and w[1] > cap_y], key=lambda w: w[0])
    if len(heads) != 4:
        sys.exit(f"STOP: expected 4 score columns in the rubric table, found {len(heads)}")
    head_y = heads[0][3]
    col_x = [h[0] - 2 for h in heads]  # left edges of the score columns
    first_col_right = col_x[0]
    # criterion rows: a label "A." to "G." in the first column
    starts = []
    for w in words:
        m = re.fullmatch(r"([A-G])\.", w[4])
        if m and w[1] > head_y and w[0] < first_col_right:
            starts.append((w[1] - 1, m.group(1)))
    starts.sort()
    labels = [s[1] for s in starts]
    if labels != list(items):
        sys.exit(f"STOP: rubric criteria read {labels}, expected {list(items)}")
    bottoms = [s[0] for s in starts[1:]] + [page.rect.height - 40]
    rubric = []
    for (top, lab), bot in zip(starts, bottoms):
        cells = [[] for _ in range(5)]
        for w in sorted(words, key=lambda w: (round(w[1], 0), w[0])):
            if top <= w[1] < bot:
                col = sum(w[0] >= x for x in col_x)  # 0 = criterion name, 1..4 = scores
                cells[col].append(w[4])
        name = " ".join(cells[0])
        name = re.sub(r"^[A-G]\.\s*", "", name)
        levels = {k: " ".join(cells[k]) for k in range(1, 5)}
        if any(not v for v in levels.values()):
            sys.exit(f"STOP: criterion {lab} has an empty score description")
        rubric.append({"item": lab, "name": name, "levels": levels})
    return rubric


def _line_text(words, w):
    same = [x for x in words if x[5] == w[5] and x[6] == w[6]]
    return " ".join(x[4] for x in sorted(same, key=lambda x: x[7]))


def rubric_as_text(rubric):
    out = []
    for r in rubric:
        out.append(f"{r['item']}. {r['name']}")
        for k in range(1, 5):
            out.append(f"  Score {k}: {r['levels'][k]}")
    return "\n".join(out)
