import json
from pathlib import Path
import random

root = Path(__file__).resolve().parent
source = root.parent / 'CAS783_Study_Materials' / 'build' / 'materials.json'
data = json.loads(source.read_text(encoding='utf-8'))
tasks = {}
runs = []
prompts = root / 'prompts'
prompts.mkdir(exist_ok=True)
for task in data['tasks']:
    task_id = task['id']
    if task_id not in ('TODO', 'TIMER', 'EXPENSE', 'GRADES'):
        continue
    # The latest proposal has four shared constraints. The earlier task pack had five.
    common = task['promptB'].replace(
        ' All core controls must be reachable with Tab, work with the keyboard, and show visible focus.', ''
    ).rstrip()
    target = task['target']
    (prompts / f'{task_id}_B.txt').write_text(common + '\n', encoding='utf-8')
    (prompts / f'{task_id}_A.txt').write_text(common + '\n\nADDITIONAL REQUIREMENT\n' + target + '\n', encoding='utf-8')
    tasks[task_id] = {field: task[field] for field in ('name', 'target', 'answer', 'core', 'invalid', 'test')}
    for condition in ('A', 'B'):
        for repeat in range(1, 4):
            runs.append({'id': f'{task_id}_{condition}_{repeat:02}', 'task': task_id,
                         'condition': condition, 'repeat': repeat})
random.Random(783).shuffle(runs)
manifest = {'tasks': tasks, 'pilot': {'id': 'PILOT_TODO_B', 'task': 'TODO', 'condition': 'B'}, 'formal': runs}
(root / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
