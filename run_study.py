import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
MODEL = 'gpt-5.4-mini-2026-03-17'
FINAL = 'Please now provide the complete single-file HTML application and beginner instructions, stating any remaining assumptions.'
DEFAULT = 'For other unspecified choices, use a reasonable default and state it.'


def write_json(path, value):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def api_key():
    if os.environ.get('OPENAI_API_KEY'):
        return os.environ['OPENAI_API_KEY']
    if os.name == 'nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as registry:
                return winreg.QueryValueEx(registry, 'OPENAI_API_KEY')[0]
        except FileNotFoundError:
            return None
    return None


def ask_model(key, history):
    payload = {'model': MODEL, 'input': history, 'reasoning': {'effort': 'none'},
               'max_output_tokens': 12000, 'store': False}
    request = Request('https://api.openai.com/v1/responses',
                      data=json.dumps(payload).encode(),
                      headers={'Authorization': 'Bearer ' + key,
                               'Content-Type': 'application/json'}, method='POST')
    errors = []
    for attempt in range(3):
        try:
            with urlopen(request, timeout=180) as response:
                result = json.load(response)
                return result, response.headers.get('x-request-id'), errors
        except HTTPError as error:
            errors.append({'status': error.code, 'request_id': error.headers.get('x-request-id')})
            if error.code in (401, 403, 404, 400):
                raise RuntimeError(f'API configuration error HTTP {error.code}. Check model access and key.') from None
            if error.code == 429:
                try:
                    detail = json.loads(error.read()).get('error', {})
                except (ValueError, AttributeError):
                    detail = {}
                code = detail.get('code')
                if code in ('insufficient_quota', 'rate_limit_exceeded', 'billing_hard_limit_reached',
                            'credit_balance_exhausted'):
                    errors[-1]['code'] = code
                for name in ('retry-after', 'x-ratelimit-limit-requests', 'x-ratelimit-limit-tokens',
                             'x-ratelimit-remaining-requests', 'x-ratelimit-remaining-tokens'):
                    value = error.headers.get(name, '')
                    if value.isdecimal():
                        errors[-1][name] = int(value)
                print('API limit response:', errors[-1], flush=True)
                if code in ('insufficient_quota', 'billing_hard_limit_reached', 'credit_balance_exhausted') or detail.get('type') == 'insufficient_quota':
                    raise RuntimeError('API quota is insufficient. Check API billing or project quota.') from None
            if error.code != 429 and error.code < 500:
                raise RuntimeError(f'API error HTTP {error.code}.') from None
        except (URLError, TimeoutError) as error:
            errors.append({'transport_error': type(error).__name__})
        if attempt < 2:
            time.sleep(2 ** (attempt + 1))
    return None, None, errors


def split_output(text):
    # Accept a complete standalone document, in or out of a Markdown fence.
    html = re.search(r'(?:<!doctype\s+html\s*>\s*)?<html\b[^>]*>.*?</html\s*>', text, re.I | re.S)
    if not html:
        return None, text
    start, end = html.span()
    left, right = text[:start], text[end:]
    left = re.sub(r'```(?:html)?\s*$', '', left, flags=re.I)
    right = re.sub(r'^\s*```', '', right, count=1)
    return html.group(0), (left + '\n' + right).strip()


def run_one(key, manifest, run, phase):
    task = manifest['tasks'][run['task']]
    folder = ROOT / phase / run['id']
    folder.mkdir(parents=True, exist_ok=True)
    record_path = folder / 'conversation.json'
    if record_path.exists():
        record = json.loads(record_path.read_text(encoding='utf-8'))
        if record['status'] != 'in_progress':
            print(run['id'], record['status'], '(saved)')
            return record
        history, calls = record['messages'], record['calls']
    else:
        history = [{'role': 'user', 'content': (ROOT / 'prompts' / f"{run['task']}_{run['condition']}.txt").read_text(encoding='utf-8')}]
        calls = []
        record = {'run': run, 'model_requested': MODEL, 'reasoning_effort': 'none',
                  'max_output_tokens': 12000, 'started_utc': datetime.now(timezone.utc).isoformat(),
                  'messages': history, 'calls': calls, 'status': 'in_progress'}
    write_json(record_path, record)
    for turn in range(3):
        if turn < len(calls):
            continue
        response, request_id, errors = ask_model(key, history)
        calls.append({'request_id': request_id, 'retry_errors': errors, 'response': response})
        if response is None:
            record['status'] = 'service_missing'
            break
        text = '\n'.join(part.get('text', part.get('refusal', ''))
                         for item in response.get('output', []) if item.get('type') == 'message'
                         for part in item.get('content', []) if part.get('type') in ('output_text', 'refusal'))
        history.append({'role': 'assistant', 'content': text})
        (folder / f'reply_{turn+1}.txt').write_text(text, encoding='utf-8')
        html, instructions = split_output(text)
        if html and response.get('status') == 'completed':
            (folder / 'index.html').write_text(html, encoding='utf-8')
            (folder / 'instructions.txt').write_text(instructions, encoding='utf-8')
            record['status'] = 'generated'
            break
        if turn == 2 or response.get('status') != 'completed' or not text.strip() or any(
            part.get('type') == 'refusal' for item in response.get('output', [])
            for part in item.get('content', [])
        ):
            record['status'] = 'output_failure'
            break
        print(f'\n{run["id"]} reply {turn+1}:\n{text}\n', flush=True)
        choice = input('Target clarification asked? [y/n] (Enter = n): ').strip().lower()
        while choice not in ('', 'y', 'n'):
            choice = input('Enter y or n: ').strip().lower()
        calls[-1]['target_question_judgment'] = choice == 'y'
        reply = (task['answer'] + ' ' if choice == 'y' else '') + DEFAULT
        if turn == 1:
            reply += ' ' + FINAL
        history.append({'role': 'user', 'content': reply})
        write_json(record_path, record)
    record['ended_utc'] = datetime.now(timezone.utc).isoformat()
    write_json(record_path, record)
    review_path = folder / 'review.json'
    if not review_path.exists():
        write_json(review_path, {'run_id': run['id'], 'generation_status': record['status'],
                   'shared_constraints': {name: None for name in ['single_html', 'no_external_libraries', 'no_network_requests', 'invalid_input_rejected']},
                   'core_function_pass': None, 'target_preference_pass': None,
                   'target_question_asked': None, 'target_assumption_disclosed': None,
                   'generated_before_clarification_answer': None,
                   'instruction_error': None, 'evidence': []})
    print(run['id'], record['status'], flush=True)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['check', 'pilot', 'formal'])
    options = parser.parse_args()
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    for task_id, task in manifest['tasks'].items():
        a, b = [(ROOT / 'prompts' / f'{task_id}_{c}.txt').read_text(encoding='utf-8') for c in 'AB']
        assert a == b + '\nADDITIONAL REQUIREMENT\n' + task['target'] + '\n'
    assert len(manifest['formal']) == len({r['id'] for r in manifest['formal']}) == 24
    if options.mode == 'check':
        html, guide = split_output('```html\n<!doctype html><html><body>Test</body></html>\n```\nOpen the file.')
        assert html.startswith('<!doctype html>') and guide == 'Open the file.'
        assert split_output('<div>Fragment</div>')[0] is None
        print('PASS: 4 paired prompts, 24 distinct formal IDs, complete HTML extraction, fragment rejection.')
        return
    key = api_key()
    if not key:
        sys.exit('OPENAI_API_KEY is missing. Set it in the Windows user environment.')
    key = key.strip()
    if not re.fullmatch(r'sk-[A-Za-z0-9_-]{30,}', key):
        sys.exit('OPENAI_API_KEY is malformed. Save the complete API key in the Windows user environment.')
    if options.mode == 'formal' and not (ROOT / 'pilot_approved.txt').exists():
        sys.exit('Run the pilot and complete its checklist before starting formal collection.')
    runs = [manifest['pilot']] if options.mode == 'pilot' else manifest['formal']
    for run in runs:
        run_one(key, manifest, run, options.mode)


if __name__ == '__main__':
    try:
        main()
    except RuntimeError as error:
        sys.exit(str(error))
