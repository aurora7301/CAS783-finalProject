# CAS 783 Final Project

Deyang Zang, McMaster University

This project looks at how Codex handles a coding request with one requirement missing. I tested four small web apps: a to-do list, a timer, an expense tracker, and a grade calculator. For each app, prompt A includes the selected requirement and prompt B leaves it out. Each version was run three times, giving 24 conversations.

Three McMaster business students also tried a to-do app and a timer. They followed the supplied instructions to save and open each file, check a function, and change the page heading by editing the HTML. They were my roommates and had taken a first-year Python course. The sessions took place in late November 2026. Exact dates and durations were not recorded.

## Where to find things

| File or folder | Contents |
|---|---|
| `prompts/` | The eight A/B prompts |
| `manifest.json` | Run order, requirements, clarification answers, and planned checks |
| `run_codex_study.py` | Script used to collect the Codex responses |
| `review_codex_browser.cjs` | Browser tests for the saved apps |
| `summarize_codex_study.py` | Produces the scores and result summary |
| `codex_results/formal/` | The 24 conversations, replies, HTML files, instructions, and browser reviews |
| `codex_results/pilot/` | The separate pilot, excluded from the formal results |
| `codex_results/formal_scores.csv` | Scores for each formal output |
| `codex_results/student_trial_records.csv` | Anonymized student observations |
| `codex_results/student_trial_summary.csv` | Student completion counts |
| `codex_results/results_summary.md` | Summary of the findings |

The remaining scripts are supporting files. `check_codex_pilot.cjs` checks the pilot, and `inspect_codex_controls.cjs` checks browser focus and visibility. `run_study.py` contains the earlier API runner and helper functions used by the Codex runner. The API attempts failed before producing an app, so the records in `pilot/` are excluded. `prepare_study.py` was used to prepare the materials from an older task pack that is not included here. It is not needed to review or test the saved outputs.

## Check the results

Run these commands from this folder. Python 3 is required, with no additional Python packages.

```powershell
python summarize_codex_study.py
```

This rebuilds `formal_scores.csv`, `student_trial_summary.csv`, and `results_summary.md` using the saved records. It does not generate new responses or rerun the browser tests. The guide observations are listed in the script and can be checked against the original replies.

To try an app yourself, open `codex_results/formal/<run_id>/index.html` in a browser. In the same folder, `reply_1.txt` contains the original reply and `instructions.txt` contains its guide.

## Run the browser tests

You need Node.js 20 or later and Google Chrome. Install the dependency, then check one app:

```powershell
npm install
node review_codex_browser.cjs TODO_A_01
python summarize_codex_study.py
```

Passing a run ID reruns its tests and replaces its `browser_review.json`. Without a run ID, the script only checks apps that have no saved browser review. To check all 24 apps in PowerShell:

```powershell
$runIds = (Get-Content manifest.json -Raw | ConvertFrom-Json).formal.id
node review_codex_browser.cjs @runIds
python summarize_codex_study.py
```

Make a copy of the results before rerunning. The original tests used Chrome 157.0.8103.38. The review dependency is Playwright 1.62.1; the Playwright version used during the original collection was not recorded.

For the timer target check, the script advances the browser clock by 12 seconds and fires each pending interval at most once. This checks how the timer handles delayed updates. It does not reproduce every background-tab policy. The manifest describes the original tab-switch plan; the test script and saved browser reviews show the procedure actually used.

## Collect new responses

The saved collection used Codex CLI 0.167.0-alpha.3.2 with ChatGPT sign-in, model `gpt-6-luna`, and low reasoning effort. Each run started a new conversation in an empty read-only workspace. The delivery instruction asked for an HTML code block and a guide in the reply, without tool use. Collection took place on November 9, 2026, Eastern time (November 10 in the UTC timestamps).

To collect another set, use your own Codex login and a separate copy with a new results location:

```powershell
python run_codex_study.py pilot
# Review the new pilot before approving formal collection.
python run_codex_study.py formal
```

Formal collection requires `codex_results/pilot_approved.txt`. The existing approval belongs to this saved study; check your own pilot for a new collection. Completed conversations are skipped, and incomplete saved conversations require inspection before retrying. CLI flags may need updating for a different version.

The model alias was fixed, but a dated snapshot was unavailable. New runs may produce different outputs. Reviewing the saved apps and recalculating the counts does not require a model account or API key.

## Results

- Shared constraints: 24/24 passed all four checks.
- Core functions: 23/24 passed.
- Selected target behavior: A 12/12, B 6/12.
- In B, 0/12 replies asked about the missing requirement and 6/12 explained the related choice.
- Students completed save/open independently in 3/6 trials, function checking in 5/6, and heading editing in 1/6. The remaining steps were completed with help.

The student trial describes difficulties with the supplied instructions. With three students and uneven assignments, it does not establish an A/B usability effect.

## Record notes

The original prompts, replies, and HTML files are unchanged. Task descriptions and student notes were translated into English without changing the assignments or completion outcomes. P02 recopied the complete original timer output after an incomplete copy. The corrected record marks P02's to-do function check as independent.

`.gitignore` excludes credentials, dependency folders, Python caches, empty workspaces, and local stderr logs.
