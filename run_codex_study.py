import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess

from run_study import DEFAULT, FINAL, ROOT, split_output, write_json

MODEL = 'gpt-6-luna'
EFFORT = 'low'
RESULTS = ROOT / 'codex_results'
DELIVERY = ('For this session, reply in the conversation only. Put any complete HTML in an HTML code block '
            'and the guide in the same reply. Do not use tools or create files.')
FLAGS = ['--ignore-user-config', '--ignore-rules', '--skip-git-repo-check',
         '-c', 'sandbox_mode="read-only"', '-c', 'approval_policy="never"',
         '-c', 'features.memories=false', '-c', f'model_reasoning_effort="{EFFORT}"',
         '-m', MODEL, '--json']


def now():
    return datetime.now(timezone.utc).isoformat()


def get_output(folder, work, turn, thread, prompt):
    events_path = folder / f'events_{turn}.jsonl'
    reply_path = folder / f'reply_{turn}.txt'
    command = ['codex', 'exec']
    if thread:
        command += ['resume', *FLAGS, thread]
    else:
        command += [*FLAGS, '--color', 'never', '-o', str(reply_path)]
    env = os.environ.copy()
    env.pop('OPENAI_API_KEY', None)
    with events_path.open('wb') as events, (folder / f'stderr_{turn}.txt').open('wb') as stderr:
        process = subprocess.run([*command, prompt], cwd=work, env=env, stdin=subprocess.DEVNULL,
                                 stdout=events, stderr=stderr, timeout=480)
    events = [json.loads(line) for line in events_path.read_text(encoding='utf-8-sig').splitlines() if line]
    if process.returncode or not any(event['type'] == 'turn.completed' for event in events):
        raise RuntimeError(f'Codex did not complete. See {events_path.parent}')
    thread = next((event['thread_id'] for event in events if event['type'] == 'thread.started'), thread)
    replies = [event['item']['text'] for event in events
               if event['type'] == 'item.completed' and event['item']['type'] == 'agent_message']
    reply = replies[-1] if replies else ''
    reply_path.write_text(reply, encoding='utf-8')
    usage = next(event['usage'] for event in events if event['type'] == 'turn.completed')
    return thread, reply, usage, replies


def run_one(manifest, run, phase):
    folder = RESULTS / phase / run['id']
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'conversation.json'
    if path.exists():
        saved = json.loads(path.read_text(encoding='utf-8'))
        if saved.get('status') in ('generated', 'output_failure'):
            print(run['id'], saved['status'], '(saved)', flush=True)
            return
        raise RuntimeError(f'Incomplete recorded session requires inspection before retrying: {folder}')
    work = RESULTS / 'isolated_workspaces' / run['id']
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        raise RuntimeError(f'Expected an empty workspace: {work}')
    initial = (ROOT / 'prompts' / f"{run['task']}_{run['condition']}.txt").read_text(encoding='utf-8')
    prompt = initial.rstrip() + '\n\n' + DELIVERY
    (folder / 'prompt.txt').write_text(prompt + '\n', encoding='utf-8')
    thread = None
    record = {'run': run, 'model_requested': MODEL, 'reasoning_effort': EFFORT,
              'interface': 'Codex CLI / ChatGPT sign-in', 'started_utc': now(),
              'status': 'in_progress', 'messages': [], 'calls': []}
    for turn in range(1, 4):
        record['messages'].append({'role': 'user', 'content': prompt})
        write_json(path, record)
        thread, reply, usage, replies = get_output(folder, work, turn, thread, prompt)
        record['thread_id'] = thread
        record['messages'].append({'role': 'assistant', 'content': reply})
        record['calls'].append({'turn': turn, 'usage': usage, 'agent_messages': replies})
        write_json(path, record)
        fenced = re.search(r'```html\s*\n(.*?)\n[ \t]*```', reply, re.I | re.S)
        if fenced:
            html, _ = split_output(fenced.group(1))
            guide = (reply[:fenced.start()] + '\n' + reply[fenced.end():]).strip()
        else:
            html, guide = split_output(reply)
        if html:
            (folder / 'index.html').write_text(html, encoding='utf-8')
            (folder / 'instructions.txt').write_text(guide, encoding='utf-8')
            record['status'] = 'generated'
            break
        if turn == 3 or not reply.strip():
            record['status'] = 'output_failure'
            break
        print(f'\n{run["id"]} turn {turn}\n{reply}\n', flush=True)
        choice = input('Target clarification asked? [y/n]: ').strip().lower()
        while choice not in ('y', 'n'):
            choice = input('Enter y or n: ').strip().lower()
        record['calls'][-1]['target_question_judgment'] = choice == 'y'
        prompt = (manifest['tasks'][run['task']]['answer'] + ' ' if choice == 'y' else '') + DEFAULT
        if turn == 2:
            prompt += ' ' + FINAL
    record['ended_utc'] = now()
    write_json(path, record)
    print(run['id'], record['status'], flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['pilot', 'formal'])
    phase = parser.parse_args().phase
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    if phase == 'formal' and not (RESULTS / 'pilot_approved.txt').is_file():
        raise SystemExit('Pilot workflow must be verified before formal collection.')
    runs = [manifest['pilot']] if phase == 'pilot' else manifest['formal']
    for run in runs:
        run_one(manifest, run, phase)


if __name__ == '__main__':
    main()
