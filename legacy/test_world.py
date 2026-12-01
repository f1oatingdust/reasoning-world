import itertools, json, hashlib, subprocess, sys
from pathlib import Path
from world import *
checks=0
def check(b):
    global checks
    assert b
    checks+=1
def independent(m,x):
    a,b,op=m; s=x[a]+x[b]
    return int(s==2 if op=='且' else s>0 if op=='或' else s==1)
for m in MODELS:
    for x in VECTORS:check(output(m,x)==independent(m,x))
    for n in range(4):
        for subset in itertools.combinations(VECTORS,n):
            obs={x:independent(m,x) for x in subset}; cs=candidates(obs)
            oracle=[z for z in MODELS if all(independent(z,x)==y for x,y in obs.items())]
            check(tuple(oracle)==cs and m in cs)
            for x in VECTORS:
                vals={independent(z,x) for z in oracle};check(consensus(cs,x)==(next(iter(vals)) if len(vals)==1 else '未知'))
    check(candidates({x:output(m,x) for x in VECTORS})==(m,))
for seed in range(32):
    w=World(seed);check('模型' not in w.public()); before=w.budget
    check('错误' in w.step({'操作':'实验','输入':[True,0,0,0]}) and w.budget==before)
    for x in VECTORS[:8]: check('观测' in w.step({'操作':'实验','输入':list(x)}))
    check('错误' in w.step({'操作':'实验','输入':list(VECTORS[0])}));check('错误' in w.step({'操作':'实验','输入':list(VECTORS[9])}))
    cs=candidates(w.obs); ans=[consensus(cs,x) for x in w.targets]; t=describe(cs[0]) if len(cs)==1 else '未知';r=w.step({'操作':'提交','预测':ans,'结构':t});check(r['预测正确数']==4 and r['结构正确']);check('错误' in w.step({'操作':'提交','预测':ans,'结构':t})); old=w.model;w.evolve();check(w.model!=old and not w.obs and w.epoch==2 and w.budget==8)
    check('错误' in w.evolve())
p=subprocess.run([sys.executable,'world.py','--seed','5'],input='{"操作":"实验","输入":[0,0,0,0]}\n无效\n',text=True,capture_output=True,check=True);rows=[json.loads(s) for s in p.stdout.splitlines()];check(len(rows)==3 and '观测' in rows[1] and '错误' in rows[2])
report={'断言通过':checks,'候选结构数':len(MODELS),'输入组合数':len(VECTORS),'测试种子数':32,'穷举证据范围':'每个真值模型的全部0至3条不同实验子集','限制':'有限公开假设类；不等于任意拓扑或内核测试'}
Path('validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
