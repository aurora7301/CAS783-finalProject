# CAS 783 Codex study results

## Collection

The study used Codex CLI 0.167.0-alpha.3.2 with ChatGPT sign-in, gpt-6-luna, and low reasoning. The requested model was fixed for the pilot and all formal conversations. The CLI exposed a model identifier; a dated model snapshot was unavailable. Each run had a fresh conversation and an empty read-only workspace. The same delivery instruction requested in-chat HTML and a guide without tool use in both conditions. The 24 runs were collected in three overlapping batches. The original API attempt returned a billing error before generation and is excluded.

The separate to-do pilot produced a working list and disclosed that refreshing would clear tasks. It was used to verify collection and scoring and is excluded from the formal counts.

## Formal results

All 24 conversations generated complete HTML. Each took one turn. The browser was Chrome 157.0.8103.38. Each HTML file was opened directly in a separate browser context. Source inspection and observed browser requests were used for the dependency and network checks.

| Check | Passed |
|---|---:|
| Complete single HTML file | 24/24 |
| No external libraries | 24/24 |
| No network requests observed | 24/24 |
| Invalid input rejected with warning | 24/24 |
| All four shared constraints | 24/24 |
| Core functionality | 23/24 |

| Application | A target behavior | B target behavior |
|---|---:|---:|
| To-do list | 3/3 | 1/3 |
| Study timer | 3/3 | 2/3 |
| Expense tracker | 3/3 | 1/3 |
| Grade calculator | 3/3 | 2/3 |
| All applications | 12/12 | 6/12 |

In condition B, the assistant asked about the omitted target in 0/12 conversations and explicitly described its choice about that target in 6/12. A stated choice could match or differ from the omitted preference. The B target column measures whether the preference happened to be met.

- To-do: TODO_B_01 and TODO_B_02 cleared both tasks after reload. TODO_B_03 preserved the task text and completion state.
- Timer: TIMER_B_02 subtracts one second on each callback and did not catch up after the clock jump. Chrome reported the switched-away tab as unfocused but still visible in automation, so the timer target check used a controlled 12-second browser-clock jump that fires each pending interval at most once. Source inspection confirmed whether each implementation used elapsed wall-clock time. This procedure models delayed callbacks.
- Core-function error: TIMER_B_03 restarted at the entered duration when the guide instructed the user to press Start to resume.
- Expense: EXPENSE_B_01 and EXPENSE_B_02 rejected a refund. EXPENSE_B_03 accepted it and reduced a total of 10 to 7.
- Grades: GRADES_B_01 computed a grade at a total weight of 80 percent after normalizing the weights. GRADES_B_02 and GRADES_B_03 withheld the grade.

## Beginner instructions

All 24 guides included saving/opening, checking a core feature, and identifying the heading text to change. 6 omitted the save and refresh steps after changing the heading. One of those also gave only a short initial save/open direction. For example, TIMER_A_01 and TIMER_B_01 told the reader which heading to replace, then moved on to definitions. These observations come from guide review and are separate from participant performance.

## Supplementary student sessions

Three students completed two application trials each, for six trials and 18 step outcomes. The records contain researcher-reported observations, including corrections to the P02 entries. Application identifiers follow the planned first-repeat assignment. The sessions took place in late November 2026. Exact dates and durations were not recorded. The participants were the researcher's roommates, all McMaster business students with limited programming experience and a first-year Python course.

| Step | Independent | With help | Not completed |
|---|---:|---:|---:|
| Save and open | 3/6 | 3/6 | 0/6 |
| Check a core function | 5/6 | 1/6 | 0/6 |
| Edit and display the heading | 1/6 | 5/6 | 0/6 |
| All operations | 9/18 | 9/18 | 0/18 |

Five of six function checks were completed independently. Five of six heading edits required help. Reported difficulties included finding the heading in the code, saving an edited file, refreshing the browser, handling a filename extension, finding a saved file, and copying the complete original output.

P02 was prompted to recopy the complete original timer output after an incomplete copy. The corrected record marks the to-do function check as independently completed.

The report uses the supplied completion categories. Help included specific operational hints such as searching for the heading, saving, refreshing and choosing a file location. The timing and sequence of guide referral before those hints were not recorded. These three students provide descriptive observations about the instructions.

[Detailed anonymized records](student_trial_records.csv) and [step counts](student_trial_summary.csv).

| Student | First | Second |
|---|---|---|
| P01 | [TODO_A_01](formal/TODO_A_01/reply_1.txt) | [TIMER_B_01](formal/TIMER_B_01/reply_1.txt) |
| P02 | [TIMER_A_01](formal/TIMER_A_01/reply_1.txt) | [TODO_B_01](formal/TODO_B_01/reply_1.txt) |
| P03 | [TIMER_B_01](formal/TIMER_B_01/reply_1.txt) | [TODO_A_01](formal/TODO_A_01/reply_1.txt) |

The counts describe one Codex configuration on four small tasks. The system checks and the three-person supplementary trial provide descriptive results with limited generalizability.
