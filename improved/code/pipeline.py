"""From participant records to the mixed model of Table A7 (sections 3.1, 3.4.1, 3.4.6, 3.5.1)."""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

import judge
import rubric as rubric_mod

RECORDS = ["assignment.csv", "baseline_survey.csv", "essays.jsonl", "judge_answers.jsonl", "calibration_essays.jsonl"]
COVS = ["cov_writing_purpose", "cov_ai_use_freq", "cov_skill", "cov_task_decomp", "cov_ai_evaluating", "cov_ai_prompting"]


def S(settings, key):
    return settings[key]["value"]


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def check_inputs(records_dir, pdf):
    missing = [r for r in RECORDS if not os.path.exists(os.path.join(records_dir, r))]
    if not os.path.exists(pdf):
        missing.append(pdf)
    if missing:
        sys.exit("STOP: missing inputs: " + ", ".join(missing))


def build_sample(records_dir, settings, log):
    assign = pd.read_csv(os.path.join(records_dir, "assignment.csv"), dtype=str)
    base = pd.read_csv(os.path.join(records_dir, "baseline_survey.csv"), dtype=str)
    essays = pd.DataFrame(read_jsonl(os.path.join(records_dir, "essays.jsonl")))
    log.append(("entered", len(assign)))
    essays["task"] = essays["task"].astype(int)
    n_tasks = essays.groupby("participant_id")["task"].nunique()
    both = set(n_tasks[n_tasks == 2].index)
    has_base = set(base["participant_id"])
    log.append(("no essay for both tasks", int((~assign["participant_id"].isin(both)).sum())))
    log.append(("both essays, baseline not saved", int((assign["participant_id"].isin(both) & ~assign["participant_id"].isin(has_base)).sum())))
    keep = assign[assign["participant_id"].isin(both) & assign["participant_id"].isin(has_base)].copy()
    log.append(("analytic sample", len(keep)))
    # condition coding (choice C2)
    cc = S(settings, "condition_coding")
    if not set(keep["condition"]).issubset(cc):
        sys.exit(f"STOP: unknown condition labels {set(keep['condition']) - set(cc)}")
    keep["scaffold"] = keep["condition"].map(cc).astype(int)
    for lab, n in keep["condition"].value_counts().sort_index().items():
        log.append((f"analytic sample, {lab}", int(n)))
    # covariates (section 3.4.6, choices C5 to C10)
    b = base.set_index("participant_id").loc[keep["participant_id"]]
    purposes = [p.lower() for p in S(settings, "writing_purpose_options")]
    cov = pd.DataFrame(index=b.index)
    cov["cov_writing_purpose"] = b["ai_use_2"].fillna("").str.lower().apply(
        lambda s: int(any(p in [x.strip() for x in s.split(";")] for p in purposes)))
    freq = {v: i + 1 for i, v in enumerate(S(settings, "ai_use_frequency_levels"))}
    cov["cov_ai_use_freq"] = b["ai_use_1"].str.lower().map(freq)
    skill = {v: i + 1 for i, v in enumerate(S(settings, "skill_levels"))}
    cov["cov_skill"] = b["skill"].str.lower().map(skill)
    cov["cov_task_decomp"] = pd.to_numeric(b[S(settings, "task_decomposition_item")])
    cov["cov_ai_evaluating"] = pd.to_numeric(b[S(settings, "ai_evaluating_item")])
    cov["cov_ai_prompting"] = pd.to_numeric(b[S(settings, "ai_prompting_item")])
    if cov.isna().any().any():
        bad = cov.columns[cov.isna().any()].tolist()
        sys.exit(f"STOP: covariates with blanks or unknown labels in the analytic sample: {bad}")
    if S(settings, "centre_covariates"):
        cov = cov - cov.mean()
    keep = keep.merge(cov, left_on="participant_id", right_index=True, how="left")
    ess = essays[essays["participant_id"].isin(keep["participant_id"])].copy()
    ess["essay_id"] = ess["participant_id"] + "-t" + ess["task"].astype(str)
    return keep, ess


def score_essays(ess, records_dir, pdf, settings, judge_model, out_dir, log):
    items = S(settings, "rubric_items")
    rub = rubric_mod.read_rubric(pdf, S(settings, "rubric_table_caption"), items)
    rubric_text = rubric_mod.rubric_as_text(rub)
    calib = read_jsonl(os.path.join(records_dir, "calibration_essays.jsonl"))
    if len(calib) != S(settings, "calibration_essays"):
        sys.exit(f"STOP: {len(calib)} calibration essays, expected {S(settings, 'calibration_essays')}")
    calib_text = judge.calibration_block(calib, S(settings, "calibration_char_cap"), items, S(settings, "calibration_deformatted"))
    stored = judge.load_stored(os.path.join(records_dir, "judge_answers.jsonl")) if judge_model == "none" else {}
    lo, hi = S(settings, "score_min"), S(settings, "score_max")
    rows, hashes = [], []
    for i, e in enumerate(ess.itertuples(index=False)):
        text = judge.deformat(e.text)
        prompt = judge.build_prompt(rubric_text, calib_text, text, items)
        if i == 0:
            with open(os.path.join(out_dir, "sample-prompt.txt"), "w") as f:
                f.write(prompt)
        hashes.append((e.essay_id, judge.prompt_hash(prompt), len(prompt)))
        runs = judge.ask_judge(judge_model, prompt, e.essay_id, S(settings, "judge_runs"), stored)
        for r, sc in enumerate(runs, 1):
            for k in items:
                v = sc.get(k)
                if v is None:
                    sys.exit(f"STOP: essay {e.essay_id} run {r} lacks item {k}")
                if not (lo <= v <= hi) or int(v) != v:
                    sys.exit(f"STOP: essay {e.essay_id} run {r} item {k} = {v}, outside the integer scale {lo}-{hi}")
                rows.append((e.essay_id, r, k, v))
    pd.DataFrame(hashes, columns=["essay_id", "prompt_sha256_16", "prompt_chars"]).to_csv(
        os.path.join(out_dir, "prompt-hashes.tsv"), sep="\t", index=False)
    long = pd.DataFrame(rows, columns=["essay_id", "run", "item", "score"])
    item_means = long.groupby(["essay_id", "item"])["score"].mean().unstack("item")  # mean over runs
    comp = item_means[items].mean(axis=1).rename("quality")  # mean over the seven items
    item_means.columns = [f"item_{c}" for c in item_means.columns]
    scores = pd.concat([item_means, comp], axis=1).reset_index()
    log.append(("essays scored", len(scores)))
    with open(os.path.join(out_dir, "rubric-read.txt"), "w") as f:
        f.write(rubric_text + "\n")
    return scores


def analysis_file(keep, ess, scores, settings):
    df = ess.merge(scores, on="essay_id", how="left", validate="one_to_one")
    if df["quality"].isna().any():
        sys.exit("STOP: essays without a score")
    df = df.merge(keep[["participant_id", "condition", "scaffold"] + COVS], on="participant_id", how="left", validate="many_to_one")
    sc = S(settings, "second_task_coding")
    df["second_task"] = df["task"].astype(str).map(sc).astype(int)
    tc = S(settings, "topic_coding")
    df["topic_city"] = df["topic"].map(tc)
    if df["topic_city"].isna().any():
        sys.exit("STOP: unknown topic label")
    df["log_seconds"] = np.log(df["seconds_on_task"].astype(float))
    return df


def fit(df, settings, extra=""):
    formula = "quality ~ scaffold * second_task + topic_city + " + " + ".join(COVS) + extra
    reml = S(settings, "estimation") == "REML"
    m = smf.mixedlm(formula, df, groups=df["participant_id"]).fit(reml=reml, method=["lbfgs", "powell"])
    fe = m.fe_params
    cov = m.cov_params().loc[fe.index, fe.index]
    t1 = fe["scaffold"]
    t1_se = math.sqrt(cov.loc["scaffold", "scaffold"])
    g = pd.Series(0.0, index=fe.index)
    g["scaffold"] = 1.0
    g["scaffold:second_task"] = 1.0
    t2 = float(g @ fe)
    t2_se = math.sqrt(float(g @ cov @ g))
    res = {
        "formula": formula,
        "n_essays": int(m.nobs),
        "n_participants": int(len(m.random_effects)),
        "task1_scaffold_vs_control": float(t1), "task1_se": t1_se,
        "task2_prev_scaffold_vs_unscaffolded": t2, "task2_se": t2_se,
        "interaction": float(fe["scaffold:second_task"]), "interaction_se": math.sqrt(cov.loc["scaffold:second_task", "scaffold:second_task"]),
        "second_vs_first_control": float(fe["second_task"]),
        "topic_city_vs_hybrid": float(fe["topic_city"]),
        "random_intercept_variance": float(m.cov_re.iloc[0, 0]),
        "residual_variance": float(m.scale),
        "converged": bool(m.converged),
        "fixed_effects": {k: float(v) for k, v in fe.items()},
        "standard_errors": {k: float(math.sqrt(cov.loc[k, k])) for k in fe.index},
    }
    return res
