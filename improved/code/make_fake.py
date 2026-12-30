"""Made-up records with the layout the paper describes (sections 3.1, 3.3, 3.4, Table 1, Table A6).

They carry no number of the paper's results. The effects below are the generator's own made-up values,
written to made-up-truth.json so that the tests can check the pipeline recovers them.
Sizes follow the paper's description of the sample: 342 entered, 44 without both essays, one baseline
questionnaire lost, 297 kept (144 control, 153 scaffold); two topics in counterbalanced order.

Usage: python3 make_fake.py <out folder> [--seed N]
"""
import argparse
import json
import os
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

TRUTH = {  # made-up, not from the paper
    "intercept": 2.40, "scaffold_task1": 0.150, "scaffold_x_second": -0.050, "second_task": 0.040,
    "topic_city": -0.180, "writing_purpose": 0.030, "ai_use_freq": 0.010, "skill": 0.040,
    "task_decomp": 0.020, "ai_evaluating": 0.015, "ai_prompting": 0.010,
    "participant_sd": 0.16, "essay_sd": 0.20, "item_run_sd": 0.45,
}
ITEMS = list("ABCDEFG")
ITEM_SHIFT = dict(zip(ITEMS, [0.05, 0.10, -0.05, -0.10, -0.15, 0.0, 0.15]))
FREQ = ["once per month", "once per week", "a few times per week", "daily", "a few times daily"]
SKILL = ["beginner", "novice", "intermediate", "advanced", "expert"]
USES = ["professional writing", "creative writing", "research", "coding", "general knowledge", "content creation"]
WORDS = ("policy staff schedule service residents budget pilot hours productivity wellbeing retention cost council "
         "department coverage overtime morale clients offices teams hybrid remote rollout managers metrics survey "
         "evidence risk timeline phase stakeholders outcomes savings talent commute collaboration training").split()


def sentence(rng, n=None):
    n = n or int(rng.integers(8, 20))
    w = list(rng.choice(WORDS, n))
    return " ".join(w).capitalize() + "."


def essay(rng, quality):
    parts = []
    n_sec = int(rng.integers(3, 7))
    for s in range(n_sec):
        if rng.random() < 0.7:
            parts.append(f"{'#' * int(rng.integers(1, 4))} {sentence(rng, int(rng.integers(2, 5)))[:-1]}")
        para = " ".join(sentence(rng) for _ in range(int(rng.integers(2, 5))))
        if rng.random() < 0.3:
            para = para.replace(" ", " **", 1).replace(".", "**.", 1)
        parts.append(para)
        if rng.random() < 0.5:
            parts += [f"{'-' if rng.random() < 0.5 else '*'} {sentence(rng, 6)}" for _ in range(int(rng.integers(2, 5)))]
        if rng.random() < 0.2:
            parts.append("---")
        if rng.random() < 0.15:
            parts.append("    " + sentence(rng))
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=736)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)

    # who is who: 297 kept (144 control, 153 scaffold), 1 baseline lost, 26 without essays, 18 with Task 1 only
    kinds = (["keep"] * 297) + ["lost_baseline"] + ["no_essay"] * 26 + ["task1_only"] * 18
    cond = ["control"] * 144 + ["scaffold"] * 153 + list(rng.choice(["control", "scaffold"], 45))
    order = rng.permutation(len(kinds))
    ids = ["".join(rng.choice(list("0123456789abcdef"), 24)) for _ in kinds]
    t0 = datetime(2026, 5, 12, 9, 0)
    rows = []
    for j, i in enumerate(order):
        rows.append({"participant_id": ids[i], "condition": cond[i],
                     "first_topic": rng.choice(["city_workweek", "hybrid_launch"]),
                     "started_at": (t0 + timedelta(minutes=int(7 * j + rng.integers(0, 6)))).isoformat(),
                     "_kind": kinds[i]})
    assign = pd.DataFrame(rows)
    assign.drop(columns="_kind").to_csv(os.path.join(a.out, "assignment.csv"), index=False)

    # baseline survey (Table A6 items), one questionnaire lost
    base = []
    for r in rows:
        if r["_kind"] == "lost_baseline":
            continue
        uses = [u for u in USES if rng.random() < 0.35] or ["general knowledge"]
        rec = {"participant_id": r["participant_id"],
               "ai_use_1": FREQ[int(rng.choice(5, p=[0.07, 0.2, 0.25, 0.3, 0.18]))],
               "ai_use_2": "; ".join(uses)}
        for k in range(1, 14):
            rec[f"meta_{k}"] = int(rng.choice([1, 2, 3, 4, 5], p=[0.03, 0.1, 0.27, 0.38, 0.22]))
        rec["skill"] = SKILL[int(rng.choice(5, p=[0.02, 0.08, 0.4, 0.4, 0.1]))]
        for k in range(1, 12):
            rec[f"ai_meta_{k}"] = int(rng.integers(1, 8))
        for k in range(1, 5):
            rec[f"prompt_{k}"] = int(rng.integers(1, 6))
        # a few blanks in items the primary model does not use
        for k in ("meta_13", "prompt_3", "ai_meta_9"):
            if rng.random() < 0.03:
                rec[k] = ""
        base.append(rec)
    bdf = pd.DataFrame(base)
    bdf.to_csv(os.path.join(a.out, "baseline_survey.csv"), index=False)
    bidx = bdf.set_index("participant_id")

    # essays, latent quality and the judge's stored answers
    T = TRUTH
    essays, answers = [], []
    for r in rows:
        if r["_kind"] == "no_essay":
            continue
        pid = r["participant_id"]
        sc = int(r["condition"] == "scaffold")
        u = rng.normal(0, T["participant_sd"])
        if pid in bidx.index:
            b = bidx.loc[pid]
            purpose = int(any(x.strip() in ("professional writing", "creative writing") for x in str(b["ai_use_2"]).split(";")))
            covpart = (T["writing_purpose"] * purpose + T["ai_use_freq"] * (FREQ.index(b["ai_use_1"]) + 1)
                       + T["skill"] * (SKILL.index(b["skill"]) + 1) + T["task_decomp"] * int(b["meta_5"])
                       + T["ai_evaluating"] * int(b["ai_meta_5"]) + T["ai_prompting"] * int(b["ai_meta_1"]))
        else:
            covpart = 0.3
        topics = [r["first_topic"], "hybrid_launch" if r["first_topic"] == "city_workweek" else "city_workweek"]
        tasks = [1] if r["_kind"] == "task1_only" else [1, 2]
        for task in tasks:
            topic = topics[task - 1]
            second = int(task == 2)
            latent = (T["intercept"] + T["scaffold_task1"] * sc + T["second_task"] * second
                      + T["scaffold_x_second"] * sc * second + T["topic_city"] * (topic == "city_workweek")
                      + covpart + u + rng.normal(0, T["essay_sd"]))
            mins = rng.lognormal(np.log(16 if not sc or second else 27), 0.35)
            eid = f"{pid}-t{task}"
            essays.append({"participant_id": pid, "task": task, "topic": topic,
                           "seconds_on_task": int(mins * 60), "text": essay(rng, latent)})
            for run in range(1, 6):
                s = {k: int(np.clip(np.rint(latent + ITEM_SHIFT[k] + rng.normal(0, T["item_run_sd"])), 1, 4)) for k in ITEMS}
                answers.append({"essay_id": eid, "run": run, "model": "made-up", "scores": s})
    rng.shuffle(essays)
    with open(os.path.join(a.out, "essays.jsonl"), "w") as f:
        for e in essays:
            f.write(json.dumps(e) + "\n")
    with open(os.path.join(a.out, "judge_answers.jsonl"), "w") as f:
        for x in answers:
            f.write(json.dumps(x) + "\n")

    # 10 calibration essays with averaged ratings of two raters (half points)
    with open(os.path.join(a.out, "calibration_essays.jsonl"), "w") as f:
        for c in range(10):
            text = essay(rng, 3.0) + "\n\n" + essay(rng, 3.0)
            ratings = {k: float(rng.integers(2, 9)) / 2 for k in ITEMS}
            f.write(json.dumps({"calibration_id": f"cal{c + 1:02d}", "text": text, "ratings": ratings}) + "\n")

    with open(os.path.join(a.out, "made-up-truth.json"), "w") as f:
        json.dump({"note": "made-up values of the generator, not from the paper", "seed": a.seed, **TRUTH}, f, indent=1)
    print(f"made-up records in {a.out}: {len(assign)} entered, {len(bdf)} baseline rows, {len(essays)} essays, {len(answers)} judge answers")


if __name__ == "__main__":
    main()
