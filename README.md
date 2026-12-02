# Inside the Spec: Replication Package

Code, hand labels and results for the MSR 2027 Mining Challenge paper
"Inside the Spec: What Spec-Driven Development Specs Contain and How Their Content Relates to Later Fixes".
The study classifies the requirement lines and headings of SpecMine specs and relates them to later fixes.

## Requirements

The results were produced with Python 3.14.3 and these package versions:

```
python3 -m venv ~/msr2027-work/.venv
~/msr2027-work/.venv/bin/pip install duckdb==1.5.6 pandas==3.0.6 numpy==2.5.4 scikit-learn==1.9.1 matplotlib==3.11.2 pyarrow==26.0.0
```

Disk: about 5 GB for SpecMine and 4.6 GB for the working files.

## Data

SpecMine v1.0, Zenodo DOI 10.5281/zenodo.22102779. Unzip it as `specmine-zenodo/` next to `pipeline/`.
The scripts write their working files to `~/msr2027-work/data`.

## Run

```
cd pipeline
~/msr2027-work/.venv/bin/python step1_load.py
~/msr2027-work/.venv/bin/python step2_split.py
~/msr2027-work/.venv/bin/python step3_sample.py
~/msr2027-work/.venv/bin/python step4_lines.py
~/msr2027-work/.venv/bin/python step5_headings.py
~/msr2027-work/.venv/bin/python step6_hypotheses.py
~/msr2027-work/.venv/bin/python step7_stress.py
~/msr2027-work/.venv/bin/python step8_validation.py
~/msr2027-work/.venv/bin/python step9_figures.py
```

| Step | What it does | Main output | Time |
|---|---|---|---|
| step1_load | loads SpecMine into DuckDB and builds the specs, outcomes and pull request tables | `specmine.duckdb` | 2 s |
| step2_split | splits every spec into requirement lines and headings | `lines/`, `headings/` | 2 min |
| step3_sample | rebuilds the label sheets from the key files | `sheets/` | 3 s |
| step4_lines | compares the line classifiers, tests the best one and labels every line | `line_features.parquet` | 2 min |
| step5_headings | compares the heading classifiers and labels every heading | `heading_features.parquet` | 30 s |
| step6_hypotheses | fits one logistic regression per hypothesis with bootstrap intervals | `analysis.parquet`, `results/hypotheses.csv` | 11 min |
| step7_stress | repeats every hypothesis under the stress tests | `results/stress_tests.csv` | 28 min |
| step8_validation | measures the fix detectors and the agreement between labelers | `results/detectors.csv`, `results/agreement.csv` | 1 s |
| step9_figures | draws the figures and saves the tables behind them | `figures/` | 1 s |

Times were measured on an Apple M4 Pro laptop. Step 1 took 2 s because the spec text table already existed; the first run also loads the 470,795 spec texts from `specs.jsonl.gz`.

## Method details

The paper describes the method in short. This section gives the settings it leaves out.

### Specs and outcomes (step 1)

- A spec is kept when its commit history and its content were both fetched (`commit_history_status`
  and `content_fetch_status` are `done`) and it has at least 30 words.
  This removes 2,632 specs that were not fetched and 1,188 specs under 30 words, leaving 466,975 specs.
- A spec is copied when a file with the same content hash exists in another repository and was first
  committed earlier.
- Fix commit: a commit after the first one whose message contains a word starting with
  fix, bug, correct, wrong, mistake or broken (case ignored).
- Strict fix commit: a fix commit whose message contains none of typo, spell, format, lint, whitespace,
  prettier, style, link, grammar, wording, indent, markdown, cosmetic, rename, emoji, heading.
- Edited later: any commit after the first one.
- Implementing pull request: the earliest merged pull request that changes the spec file and code files.
- Later fix PR: a merged pull request in the same repository, merged after the implementing one, that
  changes at least one of the same code files and has one of the whole words fix, fixes, fixed, bug,
  bugfix, hotfix, patch, revert, regression or broken in its title (case ignored).
- Days at risk: days from the first commit of the spec to 11 July 2026, the snapshot date.

### Lines and headings (step 2)

- Skipped: lines inside code blocks and HTML comments, table rows (`|`), quotes (`>`), divider lines
  and empty lines.
- Headings: lines starting with one to six `#`. Each requirement line keeps the last heading above it
  as its section.
- Removed from each line: list bullets, numbers, check boxes, and bold, code and strike-through marks.
- A requirement line has at least four words after cleaning.
- Stored lengths: 400 characters per line, 120 per section, 200 per heading.
- Structural headings (`Requirement:`, `Scenario:`, and `ADDED`, `MODIFIED`, `REMOVED` or `RENAMED
  Requirements`) are kept as sections for lines and are not classified.

### Hand labels (step 3)

Labeling was done by people, so this step cannot be rerun by code. The labeled files are in
`pipeline/labels/`. `CODEBOOK.md` gives the rules, the procedure and the list of label files.
`step3_sample.py` rebuilds the blank sheets: the targeted rows are drawn again by the SQL in the
script, and the random rows are read from the `key_` files, where their ids are fixed.

| Sample | Rows | How the rows were drawn |
|---|---|---|
| Lines 1 | 500 | 200 random lines, plus 60 English lines from each of five word-pattern groups: "as a ... I want", a first word of Given/When/Then/And/But, "shall", a modal verb (must, should, will, need to), none of these |
| Lines 2 | 200 | random lines |
| Headings 1 | 300 | 150 random headings, plus 150 distinct English heading texts of 2 to 120 characters |
| Headings 2 | 150 | distinct English heading texts not in Headings 1: 30 from each keyword group (edge, corner, boundary, limit; accept, success, done, criteria, outcome, metric; test, verif, valid, qa, check; secur, auth, permission, privacy, threat, secret) and 30 from the rest |
| Commits | 150 | later commits of English specs with messages of 5 to 600 characters: 75 flagged by the fix detector and 75 not flagged |
| PR titles | 100 | later pull requests on implemented code: 50 flagged and 50 not flagged |

A second labeler labeled the first 50 rows of Lines 2, Headings 2 and Commits without seeing the first
labels. The labelers then met and settled the disagreements (see `CODEBOOK.md`).

### Classifiers (steps 4 and 5)

- Features: TF-IDF with default settings. A line's input is its section heading followed by its text.
  A heading's input is the heading text.
- Classifiers (scikit-learn defaults unless listed): logistic regression (`C=1`, `max_iter=1000`),
  multinomial naive Bayes, linear SVM (`random_state=0`), decision tree (`random_state=0`),
  random forest (`random_state=0`).
- Lines: the 700 labeled lines are split 60/20/20 (420 train, 140 validation, 140 test), stratified
  by form, seed 2027. The classifier with the highest macro F1 on the validation lines is refit on
  train and validation (560 lines) and scored once on the test lines.
  `results/lines_by_sample.csv` gives the share of each form and the test accuracy for the random
  and the targeted lines.
- Headings: one yes/no classifier per type (edge cases, acceptance criteria, testing, security).
  Each is scored with stratified 5-fold cross-validation (shuffled, seed 2027), with TF-IDF fitted
  inside each fold. The classifier with the highest F1 for the yes class is refit on all 450 headings.
  On a tie, the first classifier in the list above is kept. The words "mandatory", "optional" and
  "required" are removed as stop words.
- Spec features: number of requirement lines, the share of lines in each form, and for each type
  whether at least one heading has that type.

### Hypotheses (step 6)

- Specs: the 451,822 specs with at least five requirement lines (15,153 specs have fewer).
- Model: scikit-learn logistic regression with `C=1e6` (a negligible penalty) and `max_iter=2000`.
- Inputs: the tested feature, log(words), log(stars + 1), log(days at risk + 1), and indicators for
  framework and creation month. Frameworks with fewer than 200 specs and months with fewer than 500
  specs are grouped as "other". The alphabetically first group of each is the baseline.
- Shares enter in steps of 10 percentage points.
- Odds ratio: exp of the coefficient of the tested feature.
- Change in points: the average predicted probability with the feature set to 1 minus with it set
  to 0. For shares, the share is moved 5 points up and 5 points down.
- 95% interval: 100 bootstrap rounds (seed 2027). Each round draws as many repositories as the data
  has, with replacement, and refits the model with each spec weighted by how often its repository was
  drawn. The interval runs from the 2.5th to the 97.5th percentile of the odds ratios.
- A hypothesis is supported when the whole interval is below 1.

### Stress tests (step 7)

- Strict fix outcome, for the hypotheses on fix commits.
- Held-out repositories: a third of the sorted repository list, split at random with seed 2027.
- Each of the three largest frameworks alone: OpenSpec, Spec Kit and the ad hoc path group.
- A check is skipped when fewer than 50 repositories have the feature in that subset.

### Fix detectors and agreement (step 8)

- Precision: the share of flagged rows labeled `correction`.
- Recall: each sample is half flagged and half not, so the two halves are weighted by how common
  flagged items are in the population: recall = ps / (ps + m(1 - s)), where p is the precision,
  m is the share of `correction` among unflagged rows, and s is the flagged share
  (`flagged_share` in `results/detectors.csv`).
- Agreement: percent agreement and Cohen's kappa on the 50 rows labeled by two people, before the
  meeting (blind labels) and after it (final labels).

## Results

| File | Content | Paper part |
|---|---|---|
| `results/lines_comparison.csv` | five line classifiers on the validation lines | Classifier validation |
| `results/lines_test.csv` | the chosen line classifier on the test lines | Classifier validation |
| `results/lines_confusion_matrix.csv` | test confusion matrix | Classifier validation |
| `results/lines_by_sample.csv` | form shares and test accuracy, random vs targeted lines | Hand labeling |
| `results/headings_comparison.csv` | five classifiers per heading type, cross-validated | Classifier validation |
| `results/detectors.csv` | precision and recall of the fix detectors | Classifier validation |
| `results/agreement.csv` | agreement and kappa before and after the meetings | Hand labeling |
| `results/forms_by_framework.csv` | share of each line form by framework | RQ1, `fig2_forms_by_framework` |
| `results/sections_by_framework.csv` | share of specs with each section type by framework | RQ1, `fig3_sections_by_framework` |
| `results/hypotheses.csv` | odds ratios, intervals and point changes for H1 to H7 | RQ2, RQ3, `fig1_hypotheses` |
| `results/stress_tests.csv` | every hypothesis under every stress test | RQ2, RQ3, `fig5_stress_tests` |
| `results/copies.csv` | share of original and copied specs edited later | RQ3, `fig4_copies` |

## Intermediate data

Steps 1 to 5 take most of the run time. Their outputs will be included in the archived replication
package, so steps 6 to 9 can be rerun from them without SpecMine.

| File in `~/msr2027-work/data` | Size | Made by | Content |
|---|---|---|---|
| `specmine.duckdb` | 3.2 GB | step 1 | tables `specs`, `outcomes`, `copies`, `prs`, `implementing_pr`, `implemented_code`, `pr_outcomes`, `spec_text`, and views over the SpecMine Parquet files |
| `lines/` | 1.2 GB | step 2 | 20,608,667 requirement lines in 24 Parquet parts (spec id, line number, section, text) |
| `headings/` | 150 MB | step 2 | 7,293,475 headings in 24 Parquet parts (spec id, heading, structural flag) |
| `line_model.pkl` | 88 KB | step 4 | the fitted TF-IDF and line classifier |
| `line_features.parquet` | 10 MB | step 4 | per spec: number of lines and share of each form |
| `heading_models.pkl` | 112 KB | step 5 | the four fitted heading pipelines |
| `heading_features.parquet` | 4.6 MB | step 5 | per spec: one yes/no column per section type and the number of headings |
| `analysis.parquet` | 39 MB | step 6 | the 451,822 analyzed specs with outcomes, features and controls |

## Methods sources

Classifiers, splits, cross-validation, confusion matrices and logistic regression follow
A. Artasanchez and P. Joshi, *Artificial Intelligence with Python*, 2nd ed., Packt, 2020.
Inter-rater reliability follows P. Ralph et al., *Empirical Standards for Software Engineering Research*,
arXiv:2010.03525, 2020.
