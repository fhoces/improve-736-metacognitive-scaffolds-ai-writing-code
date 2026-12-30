# Improvement report: Metacognitive scaffolds and essay quality

| | |
|---|---|
| Study | Metacognitive Scaffolds Create Productive Friction for AI-Assisted Knowledge Work |
| Authors | Viktor Kewenig, Lev Tankelevitch, Sean Rintel, Advait Sarkar and Abigail Sellen, 2026 |
| Version used | arXiv 2610.30945, version 1, 22 October 2026, https://arxiv.org/abs/2610.30945 |
| Census score before | 3 of 7: method described in detail (an online experiment with 297 workers, essays scored by a language model on a printed rubric, and a mixed model with its covariates); no code or data published |
| Census score after | 4 of 7: code written from the paper, from the participant records to the mixed model of Table A7, tested on made-up records; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 4.70 dollars at API list prices: 2.45 for the searches, the code and its checks and 2.25 for the second check and this repository |

## 1. Summary
The authors published no code and no data, so no step from their records to the main result could be run. This repository adds code, written from the paper, that goes from the participant records the paper describes to the treatment coefficient of the essay-quality model (0.089 points on the 1 to 4 scale in Task 1, Table 2 and Table A7). It has never run on the authors' records, which are private; it was tested on made-up records of the same layout, so the score rises to 4 and not higher.

## 2. What the authors published
The paper only: no code, no data, no supplement. The arXiv source holds Figure 3 as a drawing of essay scores, which lacks the topics, participant links and covariates that the model needs, so it is not counted as published data. Places searched by the census project: the arXiv page and its source files, the Microsoft Research pages of the paper and of its project, the first author's web page and GitHub account, the Promptions repository of Microsoft, GitHub, Zenodo, Hugging Face and a search of OSF (26 December 2026; OSF and Harvard Dataverse refused the script that day). On 29 December 2026: three GitHub repository searches (title words, the first author's account, the first author's name), a DataCite search by title, and the arXiv page again (still only version 1, no extra files). Nothing new was found.

## 3. What was improved
`code/` holds the chain, run by one command.
- Sample (section 3.1): from the 342 entered participants, keep those with a recovered essay for both tasks and a saved baseline questionnaire, before any model is fitted. The paper gives 297 kept, 144 control and 153 scaffold.
- Essay scoring (section 3.4.1): each essay is stripped of markup as the paper describes, and the judge prompt is built from the seven-criterion rubric of Table A1, read from the paper's PDF at run time, the ten calibration essays cut to 1,800 characters with their human ratings, and the essay. The language model sits behind one argument and is never called; the chain reads stored judge answers (five runs per essay, items A to G on 1 to 4). The essay score is the mean over runs of each item, then the mean over the seven items.
- Covariates (section 3.4.6, Table A6): the six baseline indicators, each from a named survey item.
- Model (section 3.5.1, Table A7): linear mixed model with a participant random intercept, task position, condition, their interaction, topic and the six covariates. The Task 1 contrast is the condition coefficient; the Task 2 contrast adds the interaction, with its standard error from the covariance matrix. A second model adds log time on task, as in the right column of Table A7.
- `code/make_fake.py` writes made-up records with the layout the paper describes (342 entered, 44 without both essays, one lost baseline questionnaire, 297 kept; two topics in balanced order; survey items on their printed scales; essays with headings and lists; five judge runs per essay). Its effects are its own made-up values, not the paper's.

## 4. How it was checked
On made-up records (checks listed in `out/checks.txt`, 30 checks, all passed; 27 written by the builder, 3 added by the second check):
- sample counts at each step (342, 297, 144, 153, 594 essays);
- the composite stays on the 1 to 4 scale and equals the mean of the item means;
- a second version of the sample, scores and model, written apart in R with lme4 from the raw records, gives the same Task 1 and Task 2 contrasts and standard errors to six decimals;
- the model recovers the generator's own made-up effects within three standard errors;
- the rubric read from the PDF has seven criteria and four levels each, and every line of it is in the prompt;
- de-formatting and the 1,800-character cut behave as described;
- the model with log time on task gives the same Task 1 contrast and time coefficient as the R version, and the log time is that of each essay (added by the second check).
Seven planted errors were each shown to fail these checks (`out/planted-errors.txt`): conditions swapped, the exclusion applied after the model, the random intercept on topic instead of participant, the sum of the items in place of the mean, both essays given the Task 1 judge answers, a wrong survey item for one covariate, and calibration essays not cut. The last two were added after the first run on made-up records. After that run the spread of the made-up participant effects was also raised (standard deviation 0.13 to 0.16), so that the made-up variance would not sit close to the printed one by chance; no step of the chain changed. A run from a clean copy gave identical files.

Second check, by a new agent that did not build it (29 December 2026). It wrote its own version of the sample step and the mixed model from the paper and the frozen note alone, before opening this code, and ran it on the same made-up records: the Task 1 contrast and its standard error agree with this code to six decimals. It planted eight more errors (the topic of the first task given to both essays, covariates attached by row position, the first judge run only, participants dropped for blanks in unused items, the Task 2 standard error without the covariance term, Task 1 essays of incomplete participants kept, and two errors in the model with time on task). The two in the time model passed the builder's checks; the R version and a check now cover that model, and all fifteen planted errors fail the checks. The second check also made one unstated choice a named setting (calibration essays de-formatted before the cut). Neither change moved any result.

## 5. What it does not do
It does not reproduce 0.089. It has never run on the authors' records, and made-up records cannot test whether the result holds. It does not score essays with a language model: the exact prompt of the authors and their ten calibration essays are not printed, so a new scoring run with this code would use our own wording around the printed rubric. It does not cover the other analyses of the paper (topic recall, prompt coding, surveys, the 107-essay human benchmark).

## 6. Choices the paper does not state
Each choice is a named setting in `code/settings.json`, listed with its place in the paper in `out/choices.tsv`. The ones that could move the number on real records: REML estimation (not stated); "using AI for writing" read as ticking professional or creative writing among the uses of AI; AI-use frequency and writing skill entered as numbers 1 to 5; task decomposition, AI prompting and AI evaluating each taken from the single survey item that matches the paper's wording (a mean of the subscale is the other reading); covariates not centred (moves only the intercept). The prompt wording around the rubric is ours, and so is the choice to de-format the calibration essays before cutting them to 1,800 characters (it matters only for a new scoring run).

## 7. How to get the data
The paper (arXiv 2610.30945 version 1) is public. Everything else is held by the authors and is not public: the assignment of the 342 entered participants, the baseline survey, the essays with time on task, the stored judge answers, and the ten calibration essays with their human ratings. `inputs/SOURCES.tsv` lists the file names and layout the code expects. The repository holds no data.

## 8. How to run it
Python 3.11 with pandas 2.2, numpy 1.26, statsmodels 0.14 and PyMuPDF 1.27; R 4.4 with lme4 1.1 and jsonlite for the second version.
From the folder `improved/`, with the paper's PDF placed at `inputs/paper/2610.30945v1.pdf` (arXiv 2610.30945 version 1):
- Made-up records: `python3 code/run_all.py inputs --made-up --judge none` (writes the made-up records to `out/made-up-records/`, then runs the chain and the checks)
- The authors' records, placed in `inputs/records/`: `python3 code/run_all.py inputs --judge none`
- Planted errors: `python3 test/planted_errors.py inputs out/made-up-records out/planted-errors.txt`

## 9. Files
- `improved/code/`: settings, rubric reader, de-formatting and judge step, sample and model, generator of made-up records, the one command.
- `improved/test/`: the checks, the second version in R, the planted errors.
- `improved/out/`: results on made-up records, checks, choices, planted errors and prompt hashes. The made-up records, the rubric as read from the paper and a sample prompt are written by a run and not kept here, since the last two hold the paper's text.
- `improved/log/frozen.txt`: the note written before any run.
- `improved/inputs/SOURCES.tsv`: the paper's address and hash, and the layout of the private records.
