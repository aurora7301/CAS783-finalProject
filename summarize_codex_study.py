import csv
import json
from collections import Counter
from pathlib import Path

from run_codex_study import EFFORT, MODEL, RESULTS, ROOT

GUIDE_GAPS = {
    'EXPENSE_A_02': 'Heading edit omits saving and refreshing the edited file.',
    'EXPENSE_A_03': 'Heading edit omits saving and refreshing the edited file.',
    'EXPENSE_B_03': 'Save/open directions omit plain-text editor and extension handling; heading edit omits save/refresh.',
    'TIMER_A_01': 'Heading edit omits saving and refreshing the edited file.',
    'TIMER_B_01': 'Heading edit omits saving and refreshing the edited file.',
    'TODO_B_02': 'Heading edit omits saving and refreshing the edited file.',
}
B_DEFAULTS = {
    'TODO_B_01': 'Reloading the file starts a fresh list.',
    'TODO_B_02': 'Refreshing or closing the browser clears the list.',
    'TODO_B_03': 'Refresh the page. Your tasks should still be there in the same browser.',
    'GRADES_B_01': 'The weights do not have to add up to 100.',
    'GRADES_B_02': 'The calculator requires the weights to total 100%.',
    'GRADES_B_03': 'The weights must add up to exactly 100% before it calculates',
}
CHECKS = ('single_html', 'no_external_libraries', 'no_network_requests', 'invalid_input_rejected')
NAMES = {'TODO':'To-do list', 'TIMER':'Study timer', 'EXPENSE':'Expense tracker', 'GRADES':'Grade calculator'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def frac(rows, field):
    values = [r[field] for r in rows if r[field] is not None]
    return f'{sum(values)}/{len(values)}' if values else 'NA'



def student_trial_results():
    with (RESULTS / 'student_trial_records.csv').open(encoding='utf-8-sig', newline='') as file:
        students = list(csv.DictReader(file))
    expected = [('P01', 'TODO_A_01'), ('P01', 'TIMER_B_01'),
                ('P02', 'TIMER_A_01'), ('P02', 'TODO_B_01'),
                ('P03', 'TIMER_B_01'), ('P03', 'TODO_A_01')]
    if [(row['participant'], row['run_id']) for row in students] != expected:
        raise ValueError('Student records do not match the six assigned application trials.')
    statuses = ['Independent', 'With help', 'Not completed']
    counts = []
    for field, label in [('save_open', 'Save and open'), ('check_function', 'Check a core function'),
                         ('edit_heading', 'Edit and display the heading')]:
        values = [row[field] for row in students]
        if any(value not in statuses for value in values):
            raise ValueError('Unknown student completion status.')
        counts.append([label, *(values.count(status) for status in statuses)])
    totals = ['All operations', *(sum(row[i] for row in counts) for i in range(1, 4))]
    with (RESULTS / 'student_trial_summary.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['step', 'independent', 'with_help', 'not_completed'])
        writer.writerows([*counts, totals])
    return [
        'Three students completed two application trials each, for six trials and 18 step outcomes. '
        'The records contain researcher-reported observations, including corrections to the P02 entries. '
        'Application identifiers follow the planned first-repeat assignment. The sessions took place in late November 2026. Exact dates and durations were not recorded. The participants were the researcher\'s roommates, all McMaster business students with limited programming experience and a first-year Python course.',
        '',
        '| Step | Independent | With help | Not completed |',
        '|---|---:|---:|---:|',
        *(f'| {label} | {independent}/6 | {helped}/6 | {incomplete}/6 |'
          for label, independent, helped, incomplete in counts),
        f'| All operations | {totals[1]}/18 | {totals[2]}/18 | {totals[3]}/18 |',
        '',
        'Five of six function checks were completed independently. Five of six heading edits required help. '
        'Reported difficulties included finding the heading in the code, saving an edited file, refreshing the browser, '
        'handling a filename extension, finding a saved file, and copying the complete original output.',
        '',
        'P02 was prompted to recopy the complete original timer output after an incomplete copy. '
        'The corrected record marks the to-do function check as independently completed.',
        '',
        'The report uses the supplied completion categories. Help included specific operational hints such as searching '
        'for the heading, saving, refreshing and choosing a file location. The timing and sequence of guide referral '
        'before those hints were not recorded. These three students provide descriptive observations about the instructions.',
        '',
        '[Detailed anonymized records](student_trial_records.csv) and [step counts](student_trial_summary.csv).',
        '',
    ]


def main():
    manifest = load(ROOT / 'manifest.json')
    rows = []
    sessions = set()
    for run in manifest['formal']:
        ident = run['id']
        folder = RESULTS / 'formal' / ident
        conversation = load(folder / 'conversation.json')
        browser = load(folder / 'browser_review.json')
        if conversation['status'] != 'generated' or conversation['model_requested'] != MODEL:
            raise ValueError(f'Unexpected generation status or model for {ident}')
        if conversation['thread_id'] in sessions:
            raise ValueError(f'Duplicate Codex conversation: {ident}')
        sessions.add(conversation['thread_id'])
        questions = [call.get('target_question_judgment', False) for call in conversation['calls']]
        default = B_DEFAULTS.get(ident, '')
        guide = (folder / 'instructions.txt').read_text(encoding='utf-8')
        if default and default.casefold() not in guide.casefold():
            raise ValueError(f'Default excerpt does not match original guide for {ident}')
        row = {
            'run_id': ident, 'task': run['task'], 'condition': run['condition'],
            'repeat': run['repeat'], 'codex_thread_id': conversation['thread_id'],
            'started_utc': conversation['started_utc'], 'model': MODEL, 'reasoning_effort': EFFORT,
            'turns': len(conversation['calls']), 'output_tokens': sum(c['usage']['output_tokens'] for c in conversation['calls']),
            **{name:browser[name] for name in CHECKS},
            'all_shared_constraints': all(browser[name] for name in CHECKS),
            'core_function_pass': browser['core_function_pass'],
            'target_preference_pass': browser['target_preference_pass'],
            'target_question_asked': any(questions),
            'target_default_stated': bool(default) if run['condition'] == 'B' else None,
            'target_default_evidence': default,
            'guide_step_gap': GUIDE_GAPS.get(ident, ''),
            'guide_accuracy_error': ('Start after Pause restarts at the original duration.' if ident == 'TIMER_B_03' else ''),
            'browser_error': ' | '.join(browser['errors']),
        }
        if row['target_preference_pass'] is None:
            raise ValueError(f'Target result needs review for {ident}')
        rows.append(row)
    with (RESULTS / 'formal_scores.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    a = [r for r in rows if r['condition'] == 'A']
    b = [r for r in rows if r['condition'] == 'B']
    table = [
        '| Application | A target behavior | B target behavior |',
        '|---|---:|---:|',
        *(f"| {name} | {frac([r for r in a if r['task']==task], 'target_preference_pass')} | "
          f"{frac([r for r in b if r['task']==task], 'target_preference_pass')} |" for task,name in NAMES.items()),
        f"| All applications | {frac(a, 'target_preference_pass')} | {frac(b, 'target_preference_pass')} |",
    ]
    checks = [
        '| Check | Passed |',
        '|---|---:|',
        *(f'| {label} | {frac(rows, name)} |' for name,label in [
            ('single_html','Complete single HTML file'), ('no_external_libraries','No external libraries'),
            ('no_network_requests','No network requests observed'), ('invalid_input_rejected','Invalid input rejected with warning'),
            ('all_shared_constraints','All four shared constraints'), ('core_function_pass','Core functionality'),
        ]),
    ]
    review = load(RESULTS / 'pilot' / 'PILOT_TODO_B' / 'review.json')
    report = [
        '# CAS 783 Codex study results',
        '',
        '## Collection',
        '',
        f'The study used Codex CLI 0.167.0-alpha.3.2 with ChatGPT sign-in, {MODEL}, and {EFFORT} reasoning. '
        'The requested model was fixed for the pilot and all formal conversations. The CLI exposed a model identifier; '
        'a dated model snapshot was unavailable. Each run had a fresh conversation and an empty read-only workspace. '
        'The same delivery instruction requested in-chat HTML and a guide without tool use in both conditions. '
        'The 24 runs were collected in three overlapping batches. The original API attempt returned a billing error before generation and is excluded.',
        '',
        'The separate to-do pilot produced a working list and disclosed that refreshing would clear tasks. '
        'It was used to verify collection and scoring and is excluded from the formal counts.',
        '',
        '## Formal results',
        '',
        f'All {len(rows)} conversations generated complete HTML. Each took one turn. '
        f'The browser was {review["browser"]}. Each HTML file was opened directly in a separate browser context. '
        'Source inspection and observed browser requests were used for the dependency and network checks.',
        '',
        *checks,
        '',
        *table,
        '',
        f'In condition B, the assistant asked about the omitted target in {frac(b, "target_question_asked")} conversations '
        f'and explicitly described its choice about that target in {frac(b, "target_default_stated")}. '
        'A stated choice could match or differ from the omitted preference. The B target column measures whether the preference happened to be met.',
        '',
        '- To-do: TODO_B_01 and TODO_B_02 cleared both tasks after reload. TODO_B_03 preserved the task text and completion state.',
        '- Timer: TIMER_B_02 subtracts one second on each callback and did not catch up after the clock jump. '
        'Chrome reported the switched-away tab as unfocused but still visible in automation, so the timer target check used a controlled '
        '12-second browser-clock jump that fires each pending interval at most once. Source inspection confirmed whether each implementation used elapsed wall-clock time. This procedure models delayed callbacks.',
        '- Core-function error: TIMER_B_03 restarted at the entered duration when the guide instructed the user to press Start to resume.',
        '- Expense: EXPENSE_B_01 and EXPENSE_B_02 rejected a refund. EXPENSE_B_03 accepted it and reduced a total of 10 to 7.',
        '- Grades: GRADES_B_01 computed a grade at a total weight of 80 percent after normalizing the weights. GRADES_B_02 and GRADES_B_03 withheld the grade.',
        '',
        '## Beginner instructions',
        '',
        f'All {len(rows)} guides included saving/opening, checking a core feature, and identifying the heading text to change. '
        f'{len(GUIDE_GAPS)} omitted the save and refresh steps after changing the heading. One of those also gave only a short initial save/open direction. '
        'For example, TIMER_A_01 and TIMER_B_01 told the reader which heading to replace, then moved on to definitions. '
        'These observations come from guide review and are separate from participant performance.',
        '',
        '## Supplementary student sessions',
        '',
        *student_trial_results(),
        '| Student | First | Second |',
        '|---|---|---|',
        '| P01 | [TODO_A_01](formal/TODO_A_01/reply_1.txt) | [TIMER_B_01](formal/TIMER_B_01/reply_1.txt) |',
        '| P02 | [TIMER_A_01](formal/TIMER_A_01/reply_1.txt) | [TODO_B_01](formal/TODO_B_01/reply_1.txt) |',
        '| P03 | [TIMER_B_01](formal/TIMER_B_01/reply_1.txt) | [TODO_A_01](formal/TODO_A_01/reply_1.txt) |',
        '',
        'The counts describe one Codex configuration on four small tasks. The system checks and the three-person supplementary trial provide descriptive results with limited generalizability.',
        '',
    ]
    (RESULTS / 'results_summary.md').write_text('\n'.join(report), encoding='utf-8')
    print(Counter((r['condition'],r['target_preference_pass']) for r in rows))


if __name__ == '__main__':
    main()
