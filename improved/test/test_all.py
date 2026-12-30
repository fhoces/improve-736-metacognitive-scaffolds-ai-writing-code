"""Checks of the chain of study 736. Writes <out>/checks.txt; exit code 1 when any check fails.

Usage: python3 test/test_all.py <out folder> <records folder>

Printed numbers of the paper live here only (sample sizes of section 3.1 and Table A7). The main
coefficient of the paper is not tested on made-up records: no match is possible there.
"""
import json
import os
import subprocess
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "code"))
import judge  # noqa: E402

PRINTED = {"n_essays": 594, "n_participants": 297, "control": 144, "scaffold": 153, "entered": 342}  # section 3.1, Table A7


def main():
    out, records = sys.argv[1], sys.argv[2]
    res = json.load(open(os.path.join(out, "results.json")))
    p = res["primary"]
    log = dict((k, v) for k, v in res["sample_log"])
    checks = []

    def chk(name, a, b, ok):
        checks.append((name, a, b, "passed" if ok else "FAILED"))

    # 1. sample sizes (printed)
    chk("entered participants", log.get("entered"), PRINTED["entered"], log.get("entered") == PRINTED["entered"])
    chk("essays in the model", p["n_essays"], PRINTED["n_essays"], p["n_essays"] == PRINTED["n_essays"])
    chk("participant groups in the model", p["n_participants"], PRINTED["n_participants"], p["n_participants"] == PRINTED["n_participants"])
    chk("control participants", log.get("analytic sample, control"), PRINTED["control"], log.get("analytic sample, control") == PRINTED["control"])
    chk("scaffold participants", log.get("analytic sample, scaffold"), PRINTED["scaffold"], log.get("analytic sample, scaffold") == PRINTED["scaffold"])

    # 2. score scale: composite inside 1-4 and equal to the mean of the seven item means
    af = pd.read_csv(os.path.join(out, "analysis-file.csv"))
    items = [c for c in af.columns if c.startswith("item_")]
    chk("number of rubric items in the analysis file", len(items), 7, len(items) == 7)
    chk("composite minimum >= 1", round(af["quality"].min(), 4), 1, af["quality"].min() >= 1)
    chk("composite maximum <= 4", round(af["quality"].max(), 4), 4, af["quality"].max() <= 4)
    dev = float((af["quality"] - af[items].mean(axis=1)).abs().max())
    chk("composite equals mean of item means (max gap)", dev, 0, dev < 1e-12)
    import numpy as np
    gap = float((af["log_seconds"] - np.log(af["seconds_on_task"].astype(float))).abs().max())
    chk("log time equals log of each essay's own seconds (max gap)", gap, 0, gap < 1e-12)
    sizes = sorted(set(af.groupby("participant_id").size()))
    chk("essays per participant (set of counts)", sizes, [2], sizes == [2])

    # 3. independent version in R from the raw records
    env = dict(os.environ)
    r = subprocess.run(["Rscript", os.path.join(HERE, "independent.R"), records], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        chk("independent R version ran", r.stderr[-300:], "", False)
    else:
        ind = json.loads(r.stdout)
        for ours, theirs, lab in [("task1_scaffold_vs_control", "task1", "Task 1 contrast"), ("task1_se", "task1_se", "Task 1 s.e."),
                                  ("task2_prev_scaffold_vs_unscaffolded", "task2", "Task 2 contrast"), ("task2_se", "task2_se", "Task 2 s.e.")]:
            a, b = p[ours], ind[theirs]
            chk(f"{lab}: ours vs independent R (lme4)", round(a, 6), round(b, 6), abs(a - b) < 1e-4)
        chk("essays: ours vs independent R", p["n_essays"], ind["n_essays"], p["n_essays"] == ind["n_essays"])
        # robustness model (+ log time on task), added by the second check of 29 December 2026
        rb = res.get("plus_log_time")
        if rb is not None:
            for a, b, lab in [(rb["task1_scaffold_vs_control"], ind["rob_task1"], "robustness Task 1 contrast"),
                              (rb["fixed_effects"].get("log_seconds", float("nan")), ind["rob_logsec"], "robustness log time coefficient")]:
                chk(f"{lab}: ours vs independent R (lme4)", round(a, 6), round(b, 6), abs(a - b) < 1e-4)

    # 4. recovery of the generator's own made-up effects (made-up records only)
    tpath = os.path.join(records, "made-up-truth.json")
    if os.path.exists(tpath):
        t = json.load(open(tpath))
        b, se = p["task1_scaffold_vs_control"], p["task1_se"]
        chk("made-up Task 1 effect recovered within 3 s.e.", round(b, 4), t["scaffold_task1"], abs(b - t["scaffold_task1"]) < 3 * se)
        b2, se2 = p["task2_prev_scaffold_vs_unscaffolded"], p["task2_se"]
        tt2 = t["scaffold_task1"] + t["scaffold_x_second"]
        chk("made-up Task 2 effect recovered within 3 s.e.", round(b2, 4), round(tt2, 4), abs(b2 - tt2) < 3 * se2)
        bt, set_ = p["topic_city_vs_hybrid"], p["standard_errors"]["topic_city"]
        chk("made-up topic effect recovered within 3 s.e.", round(bt, 4), t["topic_city"], abs(bt - t["topic_city"]) < 3 * set_)
        v = p["random_intercept_variance"]
        chk("made-up participant variance recovered (within half to double)", round(v, 4), round(t["participant_sd"] ** 2, 4),
            0.5 * t["participant_sd"] ** 2 < v < 2 * t["participant_sd"] ** 2)
    chk("model converged", p["converged"], True, p["converged"])

    # 5. rubric read from the paper: seven criteria, four levels each
    rub = open(os.path.join(out, "rubric-read.txt")).read().splitlines()
    crit = [l for l in rub if not l.startswith(" ")]
    lev = [l for l in rub if l.startswith("  Score ")]
    chk("rubric criteria read from the PDF", len(crit), 7, len(crit) == 7 and [c[0] for c in crit] == list("ABCDEFG"))
    chk("rubric score descriptions read from the PDF", len(lev), 28, len(lev) == 28)
    prompt = open(os.path.join(out, "sample-prompt.txt")).read()
    chk("prompt holds every rubric line", sum(l.strip() in prompt for l in rub), len(rub), all(l.strip() in prompt for l in rub))

    # 6. de-formatting (section 3.4.1)
    src = "# Title here\n\n  **Bold** and *it* text   with  spaces.\n\n- item one\n1. item two\n\n---\n\n\n\nEnd."
    got = judge.deformat(src)
    want = "Title here\n\nBold and it text with spaces.\n\nitem one\nitem two\n\nEnd."
    chk("de-format: markup stripped, words and order kept", repr(got), repr(want), got == want)

    # 7. calibration essays cut at 1,800 characters
    cal = [json.loads(l) for l in open(os.path.join(records, "calibration_essays.jsonl")) if l.strip()]
    block = judge.calibration_block(cal, 1800, list("ABCDEFG"))
    import re
    bodies = re.findall(r"Calibration essay \d+:\n(.*?)\nHuman ratings:", block, flags=re.S)
    longest = max(len(b) for b in bodies)
    raw_longest = max(len(judge.deformat(c["text"])) for c in cal)
    chk("calibration essays cut at 1,800 characters (longest; longest before the cut)", longest, f"1800; {raw_longest}",
        len(bodies) == 10 and longest <= 1800 and raw_longest > 1800)
    chk("ten calibration essays", len(cal), 10, len(cal) == 10)

    # 8. one prompt per essay
    ph = pd.read_csv(os.path.join(out, "prompt-hashes.tsv"), sep="\t")
    chk("one distinct prompt per essay", ph["prompt_sha256_16"].nunique(), p["n_essays"], ph["prompt_sha256_16"].nunique() == p["n_essays"] == len(ph))

    with open(os.path.join(out, "checks.txt"), "w") as f:
        f.write("check\tours\tcompared with\tresult\n")
        for c in checks:
            f.write("\t".join(str(x) for x in c) + "\n")
    failed = [c for c in checks if c[3] != "passed"]
    print(f"checks: {len(checks) - len(failed)} passed, {len(failed)} failed")
    for c in failed:
        print("  FAILED:", c[0], c[1], "vs", c[2])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
