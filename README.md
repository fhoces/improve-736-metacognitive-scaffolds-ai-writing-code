# Improvement of "Metacognitive Scaffolds Create Productive Friction for AI-Assisted Knowledge Work" (Kewenig, Tankelevitch, Rintel, Sarkar and Sellen)

arXiv 2610.30945, version 1, 22 October 2026.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, for the chain from the participant records the paper describes to the essay-quality mixed model of Table A7 (the Task 1
scaffold contrast), with a second version in R and tests on made-up records. Everything is in `improved/`. It holds none of the authors'
materials and no input data. It has never run on the authors' records.

## Where to get the original materials

- **The paper**: https://arxiv.org/abs/2610.30945 (PDF: https://arxiv.org/pdf/2610.30945v1). The essay-scoring rubric of its Table A1 is read
  from this PDF at run time. The authors published no code and no data for it. Section 2 of the report lists the places searched.
- **Participant records** (assignment and topic order, baseline survey, essays with time on task, the scoring model's stored answers, the ten
  human-rated calibration essays): held by the authors, not public. `improved/inputs/SOURCES.tsv` gives the layout the code expects.

## Running

Python 3 with pandas, numpy, statsmodels and PyMuPDF; R with lme4 and jsonlite for the second version. From `improved/`, with the paper's PDF at
`inputs/paper/2610.30945v1.pdf`:

    python3 code/run_all.py inputs --made-up --judge none     # made-up records, the chain and 30 checks
    python3 test/planted_errors.py inputs out/made-up-records out/planted-errors.txt   # 15 planted errors, each must fail

The scoring model sits behind the `--judge` argument and is never called: the chain reads stored answers.
