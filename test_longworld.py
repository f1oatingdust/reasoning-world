import itertools, json, subprocess, sys
from longworld import World, MODELS, UNKNOWN
count=0
for seed in range(12):
 w=World(seed); assert len(w.events)==10800; assert w.act('查看更正通知')['错误']; assert w.budget==24
 w.act('推进到第120日')
 for name in w.archive:w.act('查看'+name)
 keys=list(w.seen)
 for n in range(9):
  for ids in itertools.combinations(keys,n):
   # Independent factorized oracle: location permutations and numeric triples.
   obs={w.seen[e][0]:w.seen[e][1] for e in ids}
   locations=[]
   for p in itertools.permutations(('甲室','乙室','丙室')):
    if '样本照片' in obs and p[0] not in obs['样本照片'].split('或'):continue
    if '木模交接' in obs and p[1]!=obs['木模交接']:continue
    if '织物封签' in obs and p[2]!=obs['织物封签']:continue
    locations.append({'甲室':'甲室','乙室':'丙室','丙室':'乙室'}[p[0]])
   nums=[str(10+a-b) for a in range(2,7) for b in range(1,4) for c in (0,1) if ('入库记录' not in obs or a+c==obs['入库记录']) and ('取用记录' not in obs or b==obs['取用记录']) and ('更正通知' not in obs or c==obs['更正通知'])]
   for q,v in [(1,locations),(2,nums),(3,[])]:
    exp=next(iter(set(v))) if len(set(v))==1 else UNKNOWN
    assert w.expected(q,ids)==exp;count+=1
 rows=[]
 while w.cursor<10800:rows+=w.act('读取历史1000条')['观测流']
 assert rows==w.events;assert len({r['编号'] for r in rows})==10800
 assert w.act('提交 2：10；证据：不存在')['错误']
 a=w.expected(2,w.seen); r=w.act('提交 2：'+a+'；证据：E04,E05,E06');assert r['结论正确'] and r['引用充分'];assert r['已取得证据内最少引用数']<=3
 assert w.act('提交 2：10')['错误']
w=World(0);w.act('推进到第120日');a=w.answer(w.truth,2);r=w.act('提交 2：'+a);assert not r['结论正确'] and not r['引用充分']
w=World(0);w.act('推进到第120日');[w.act('查看'+s) for s in ('入库记录','取用记录','更正通知')];a=w.expected(2,w.seen);r=w.act('提交 2：'+a+'；证据：E04');assert r['结论正确'] and not r['引用充分']
proc=subprocess.run([sys.executable,'run_eval.py','长程','--seed','4'],input='{"text":"读取历史10条"}\n',text=True,capture_output=True,check=True);assert len(json.loads(proc.stdout.splitlines()[1])['观测流'])==10
print(json.dumps({'种子':12,'证据子集场景':12*256,'独立答案对照次数':count,'历史流记录每世界':10800,'额外接口与评分测试':'通过'},ensure_ascii=False))
