import json, os, re, sys, urllib.request, tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = '/logs/verifier'
os.makedirs(OUT, exist_ok=True)
gt = json.load(open(os.path.join(HERE, 'ground_truth.json'), encoding='utf-8'))
quality = tomllib.load(open(os.path.join(HERE, 'quality.toml'), 'rb'))
level = gt['level']
crit = [c for c in quality['criterion'] if level in c.get('only_levels', [level])]
fine = gt['reference'].get('answer_fine') or {}
ref_ms = fine.get('key_moments') or []


def finish(rewards, details):
    json.dump(rewards, open(os.path.join(OUT, 'reward.json'), 'w'))
    json.dump(details, open(os.path.join(OUT, 'details.json'), 'w'), ensure_ascii=False, indent=2)
    sys.exit(0)


def zero(err):
    r = {'main': 0, 'evidence_recall': 0, 'evidence_precision': 0}
    for c in crit:
        r[c['name']] = 0
    finish(r, {'error': err, 'needs_review': True})


try:
    pred = json.load(open('/app/output/answer.json', encoding='utf-8'))
    assert isinstance(pred, dict)
except Exception as e:
    zero('no valid answer.json: %s' % type(e).__name__)
pred_ms = pred.get('key_moments') if isinstance(pred.get('key_moments'), list) else []

base = os.environ.get('MB_JUDGE_BASE')
key = os.environ.get('MB_JUDGE_KEY')
model = os.environ.get('MB_JUDGE_MODEL')
if not (base and key and model) or base.startswith('${') or key.startswith('${'):
    zero('judge env MB_JUDGE_BASE / MB_JUDGE_KEY / MB_JUDGE_MODEL not provided')

ref_list = [dict(m, index=i) for i, m in enumerate(ref_ms)]
pred_list = [dict(m, index=i) for i, m in enumerate(pred_ms) if isinstance(m, dict)]
lines = [quality['judge']['instructions'], '原题：' + gt['question'],
         '参考标注：' + json.dumps(gt['reference'], ensure_ascii=False),
         '模型回答：' + json.dumps(pred, ensure_ascii=False), '',
         '参考关键时刻（带序号）：' + json.dumps(ref_list, ensure_ascii=False),
         '模型关键时刻（带序号）：' + json.dumps(pred_list, ensure_ascii=False), '', '请按以下维度打分：']
for c in crit:
    lines.append('- %s（取值 %s）：%s' % (c['name'], c['scale'], c['description']))
lines.append('- evidence：' + quality['evidence']['description'])
example = {c['name']: {'score': c['scale'][-1], 'note': '一句话理由'} for c in crit}
example['evidence'] = {'matched': [[0, 0]], 'note': '一句话理由'}
lines.append('只输出一个 JSON 对象，格式如下（score 必须取该维度允许的值）：' + json.dumps(example, ensure_ascii=False))
body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': '\n'.join(lines)}]}).encode()
req = urllib.request.Request(base.rstrip('/') + '/chat/completions', data=body,
                             headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
try:
    text = json.load(urllib.request.urlopen(req, timeout=240))['choices'][0]['message']['content']
    j = json.loads(re.search(r'\{.*\}', text, re.S).group(0))
    scores = {}
    for c in crit:
        s = float(j[c['name']]['score'])
        scores[c['name']] = s if s in [float(x) for x in c['scale']] else 0.0
    pairs, used_r, used_p = [], set(), set()
    for p in (j.get('evidence') or {}).get('matched') or []:
        r, q = int(p[0]), int(p[1])
        if 0 <= r < len(ref_ms) and 0 <= q < len(pred_ms) and r not in used_r and q not in used_p:
            pairs.append([r, q]); used_r.add(r); used_p.add(q)
except Exception as e:
    zero('judge call/parse failed: %s' % type(e).__name__)

rewards = dict(scores)
rewards['evidence_recall'] = round(len(pairs) / len(ref_ms), 4) if ref_ms else 0.0
rewards['evidence_precision'] = round(len(pairs) / len(pred_list), 4) if pred_list else 0.0
main = 1 if scores.get('answer') == 1 else 0
if level == 'L3':
    main = 1 if (scores.get('answer') == 1 and scores.get('mechanism') == 1) else 0
rewards['main'] = main
finish(rewards, {'judge': j, 'matched_pairs': pairs, 'ref_moments': len(ref_ms), 'pred_moments': len(pred_list), 'level': level,
                 'needs_review': False})
