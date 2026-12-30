"""Essay scoring step (section 3.4.1 of the paper).

1. De-format the essay: strip markup, keep heading text as ordinary lines, normalize paragraph breaks,
   keep every word in order.
2. Build the judge prompt: the rubric read from the paper (rubric.py), the calibration essays cut to
   the character cap with their averaged human ratings, and the de-formatted essay.
3. Ask the judge. The model sits behind one argument. This build calls no model and uses no key:
   with judge="none" the stored answers of a run are read from a file.
"""
import hashlib
import json
import re
import sys


def deformat(text):
    lines = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        s = raw.strip()  # indentation
        if re.fullmatch(r"([-*_=]\s*){3,}", s):  # horizontal rules
            continue
        s = re.sub(r"^#{1,6}\s*", "", s)  # heading marks; heading text kept as a line
        s = re.sub(r"^>\s*", "", s)  # block quotes
        s = re.sub(r"^([-*+]|\d+[.)])\s+", "", s)  # list markers
        s = re.sub(r"(\*\*|__)(.+?)\1", r"\2", s)  # bold
        s = re.sub(r"(?<![\w*])([*_])(?!\s)(.+?)(?<!\s)\1(?![\w*])", r"\2", s)  # italics
        s = re.sub(r"`([^`]*)`", r"\1", s)
        s = re.sub(r"[ \t]+", " ", s)  # repeated whitespace
        lines.append(s)
    out = "\n".join(lines)
    out = re.sub(r"\n{3,}", "\n\n", out).strip()  # paragraph breaks normalized
    return out


def calibration_block(calib, cap, items, deformat_first=True):
    parts = []
    for i, c in enumerate(calib, 1):
        text = (deformat(c["text"]) if deformat_first else c["text"])[:cap]
        ratings = ", ".join(f"{k}={c['ratings'][k]}" for k in items)
        parts.append(f"Calibration essay {i}:\n{text}\nHuman ratings: {ratings}")
    return "\n\n".join(parts)


def build_prompt(rubric_text, calib_text, essay_text, items):
    # Our own wording (choice C12): the exact prompt of the authors is not printed.
    return (
        "Score the essay below on each rubric criterion with an integer from 1 to 4.\n\n"
        f"RUBRIC\n{rubric_text}\n\n"
        f"CALIBRATION EXAMPLES (rated by humans)\n{calib_text}\n\n"
        f"ESSAY\n{essay_text}\n\n"
        "Answer with JSON only: {" + ", ".join(f'"{k}": <1-4>' for k in items) + "}"
    )


def prompt_hash(prompt):
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]


def ask_judge(model, prompt, essay_id, n_runs, stored):
    """Return a list of n_runs dicts item -> score."""
    if model != "none":
        sys.exit("STOP: this build calls no language model and uses no key. Run with --judge none and a file of "
                 "stored judge answers (judge_answers.jsonl).")
    runs = stored.get(essay_id)
    if runs is None:
        sys.exit(f"STOP: no stored judge answers for essay {essay_id}")
    if len(runs) != n_runs:
        sys.exit(f"STOP: essay {essay_id} has {len(runs)} stored runs, expected {n_runs}")
    return [runs[r] for r in sorted(runs)]


def load_stored(path):
    stored = {}
    with open(path) as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                stored.setdefault(rec["essay_id"], {})[rec["run"]] = rec["scores"]
    return stored
