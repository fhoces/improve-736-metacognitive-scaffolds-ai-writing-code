"""Plant one error at a time in a copy of code/, run the chain and the tests, and show that the tests fail.

Usage: python3 test/planted_errors.py <inputs folder> <made-up records folder> <out file>
Each error is a text replacement in a copy; the original code is not touched.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

ERRORS = [
    ("P1 wrong condition coding (scaffold and control swapped)", "settings.json",
     '{"scaffold": 1, "control": 0}', '{"scaffold": 0, "control": 1}'),
    ("P2 exclusion applied after the model (incomplete participants kept in the model)", "pipeline.py",
     'keep = assign[assign["participant_id"].isin(both) & assign["participant_id"].isin(has_base)].copy()',
     'keep = assign[assign["participant_id"].isin(has_base)].copy()'),
    ("P3 random intercept on the wrong grouping (topic instead of participant)", "pipeline.py",
     'groups=df["participant_id"]', 'groups=df["topic"]'),
    ("P4 score on the wrong scale (sum of the seven items, not the mean)", "pipeline.py",
     'comp = item_means[items].mean(axis=1)', 'comp = item_means[items].sum(axis=1)'),
    ("P5 wrong merge key (task position ignored: both essays get the Task 1 answers)", "pipeline.py",
     'runs = judge.ask_judge(judge_model, prompt, e.essay_id,', 'runs = judge.ask_judge(judge_model, prompt, e.participant_id + "-t1",'),
    ("P6 wrong covariate item (AI prompting read from AI-meta 2)", "settings.json",
     '"ai_prompting_item": {"value": "ai_meta_1"', '"ai_prompting_item": {"value": "ai_meta_2"'),
    ("P7 calibration essays not cut at 1,800 characters", "judge.py",
     'text = (deformat(c["text"]) if deformat_first else c["text"])[:cap]', 'text = (deformat(c["text"]) if deformat_first else c["text"])'),
    # added by the second check (29 December 2026)
    ("Q1 wrong merge of the two tasks (topic taken from the first topic for both essays)", "pipeline.py",
     'df["topic_city"] = df["topic"].map(tc)', 'df["topic_city"] = df.merge(keep[["participant_id", "first_topic"]], on="participant_id", how="left")["first_topic"].map(tc).values'),
    ("Q2 wrong merge key (covariates attached by row position, not participant id)", "pipeline.py",
     'keep = keep.merge(cov, left_on="participant_id", right_index=True, how="left")',
     'keep = pd.concat([keep.reset_index(drop=True), cov.sample(frac=1, random_state=1).reset_index(drop=True)], axis=1)'),
    ("Q3 wrong aggregation (composite from the first judge run only)", "pipeline.py",
     'item_means = long.groupby(["essay_id", "item"])["score"].mean().unstack("item")',
     'item_means = long[long["run"] == 1].groupby(["essay_id", "item"])["score"].mean().unstack("item")'),
    ("Q4 wrong filter (participants with any blank baseline item dropped, also items the model does not use)", "pipeline.py",
     'has_base = set(base["participant_id"])', 'has_base = set(base.dropna()["participant_id"])'),
    ("Q5 wrong Task 2 standard error (covariance of the two terms ignored)", "pipeline.py",
     't2_se = math.sqrt(float(g @ cov @ g))', 't2_se = math.sqrt(cov.loc["scaffold", "scaffold"] + cov.loc["scaffold:second_task", "scaffold:second_task"])'),
    ("Q6 wrong filter (Task 1 essays of participants without both essays kept)", "pipeline.py",
     'ess = essays[essays["participant_id"].isin(keep["participant_id"])].copy()',
     'ess = essays[essays["participant_id"].isin(keep["participant_id"]) | (essays["task"] == 1)].copy()'),
    ("Q7 robustness model with time on task in raw seconds, not log seconds", "pipeline.py",
     'df["log_seconds"] = np.log(df["seconds_on_task"].astype(float))', 'df["log_seconds"] = df["seconds_on_task"].astype(float)'),
    ("Q8 robustness model with Task 1 time given to both essays (wrong merge of the two tasks)", "pipeline.py",
     'df["log_seconds"] = np.log(df["seconds_on_task"].astype(float))', 'df["log_seconds"] = np.log(df.groupby("participant_id")["seconds_on_task"].transform(lambda s: s[df.loc[s.index, "task"] == 1].iloc[0]).astype(float))'),
]


def main():
    inputs, records, outfile = (os.path.abspath(x) for x in sys.argv[1:4])
    lines = ["planted error\tchain exit code\ttests failed\tcaught"]
    all_caught = True
    for name, fname, old, new in ERRORS:
        os.makedirs(os.path.join(ROOT, "scratch"), exist_ok=True)
        tmp = tempfile.mkdtemp(prefix="p736-", dir=os.path.join(ROOT, "scratch"))
        try:
            shutil.copytree(os.path.join(ROOT, "code"), os.path.join(tmp, "code"))
            shutil.copytree(os.path.join(ROOT, "test"), os.path.join(tmp, "test"))
            path = os.path.join(tmp, "code", fname)
            src = open(path).read()
            if src.count(old) != 1:
                sys.exit(f"STOP: patch text for {name} found {src.count(old)} times")
            open(path, "w").write(src.replace(old, new))
            r = subprocess.run([sys.executable, "-I", os.path.join(tmp, "code", "run_all.py"), inputs, "--records", records,
                                "--judge", "none", "--out", os.path.join(tmp, "out")], capture_output=True, text=True)
            failed = [l.strip()[8:] for l in r.stdout.splitlines() if l.strip().startswith("FAILED:")]
            if r.returncode != 0 and not failed:
                failed = ["chain stopped: " + (r.stderr.strip().splitlines() or ["?"])[-1][:120]]
            caught = r.returncode != 0
            all_caught &= caught
            lines.append(f"{name}\t{r.returncode}\t{' | '.join(failed)}\t{'yes' if caught else 'NO'}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    open(outfile, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(0 if all_caught else 1)


if __name__ == "__main__":
    main()
