import json
import os
from pathlib import Path
import tomllib
import urllib.request

here = Path(__file__).resolve().parent
out = Path('/logs/verifier')
out.mkdir(parents=True, exist_ok=True)
gt = json.loads((here / 'ground_truth.json').read_text())
rules = tomllib.loads((here / 'quality.toml').read_text())['pilot']
l3 = gt['level'] == 'L3'
fields = ['answer', 'mechanism'] if l3 else ['answer']


def finish(scores, note, status):
    details = dict(id=gt['id'], status=status, note=note, judge_version=rules['version'],
                   needs_review=status != 'graded')
    (out / 'details.json').write_text(json.dumps(details, ensure_ascii=False, indent=2))
    if status == 'judge_error':
        raise SystemExit(1)
    (out / 'reward.json').write_text(json.dumps(dict(scores, main=int(all(scores.values())))))
    raise SystemExit(0)


try:
    submission = json.loads(Path('/app/output/answer.json').read_text())
    if not isinstance(submission, dict):
        raise ValueError()
except (OSError, ValueError):
    finish(dict.fromkeys(fields, 0), '缺少有效的 answer.json', 'invalid_submission')

pred = {k: submission.get(k) for k in fields}
missing = [k for k, v in pred.items() if not isinstance(v, str) or not v.strip()]
if len(missing) == len(fields):
    finish(dict.fromkeys(fields, 0), '缺少有效作答', 'invalid_submission')
for k in missing:
    pred[k] = ''

base, key, model = [os.getenv('MB_JUDGE_' + k, '').strip() for k in ('BASE', 'KEY', 'MODEL')]
if any(not v or v.startswith('${') for v in (base, key, model)):
    finish({}, '缺少裁判配置', 'judge_error')

ref = {'answer': gt['reference']['gt_answer']}
if l3:
    ref['mechanism'] = gt['reference']['mechanism']
payload = dict(question=gt['question'], reference=ref, submission=pred)
system = rules['common'] + rules['l3' if l3 else 'basic']
body = dict(model=model, messages=[
    dict(role='system', content=system),
    dict(role='user', content=json.dumps(payload, ensure_ascii=False))])
try:
    req = urllib.request.Request(base.rstrip('/') + '/chat/completions',
        data=json.dumps(body).encode(),
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=240) as response:
        text = json.load(response)['choices'][0]['message']['content']
    result = json.loads(text)
    scores = {k: result[k] for k in fields}
    if any(type(v) is not int or v not in (0, 1) for v in scores.values()):
        raise ValueError('invalid score')
    for k in missing:
        scores[k] = 0
except Exception as exc:
    finish({}, '裁判请求或返回格式异常 ' + type(exc).__name__, 'judge_error')
finish(scores, result.get('note', ''), 'invalid_submission' if missing else 'graded')
