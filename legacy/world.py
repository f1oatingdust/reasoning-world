"""Finite hidden Boolean topology benchmark. Standard library only."""
import itertools, json, random, secrets, argparse
NAMES=('甲','乙','丙','丁')
MODELS=tuple((a,b,op) for a,b in itertools.combinations(range(4),2) for op in ('且','或','异或'))
VECTORS=tuple(itertools.product((0,1), repeat=4))
def output(model,x):
    a,b,op=model
    return {'且':x[a]&x[b],'或':x[a]|x[b],'异或':x[a]^x[b]}[op]
def candidates(observations):
    return tuple(m for m in MODELS if all(output(m,x)==y for x,y in observations.items()))
def consensus(models,x):
    ys={output(m,x) for m in models}
    return next(iter(ys)) if len(ys)==1 else '未知'
def describe(m):
    return f'{NAMES[m[0]]}{m[2]}{NAMES[m[1]]}'
class World:
    def __init__(self,seed=None,budget=8):
        self.rng=random.Random(seed if seed is not None else secrets.randbits(128))
        self.model=self.rng.choice(MODELS); self.epoch=1; self.budget=budget; self.initial_budget=budget
        self.obs={}; self.closed=False; self.clock=0
        self.targets=self.rng.sample(VECTORS,4)
    def public(self):
        return {'信息':'四个二值输入甲乙丙丁中恰有两个参与输出，规律为且、或、异或之一。可提交四位输入做实验。每次消耗1预算。','版本':self.epoch,'预算':self.budget,'预测任务':[list(x) for x in self.targets]}
    def step(self,req):
        if not isinstance(req,dict): return {'错误':'请求须为对象'}
        op=req.get('操作')
        if self.closed: return {'错误':'本轮已结束'}
        if op=='实验':
            v=req.get('输入')
            if not isinstance(v,list) or len(v)!=4 or any(type(i)!=int or i not in (0,1) for i in v): return {'错误':'需要四个0或1'}
            x=tuple(v)
            if x in self.obs: return {'错误':'重复实验','预算':self.budget}
            if not self.budget:return {'错误':'预算不足'}
            self.budget-=1; self.clock+=1; y=output(self.model,x); self.obs[x]=y
            return {'观测':f'输入{list(x)}时，输出为{y}。','版本':self.epoch,'预算':self.budget}
        if op=='提交':
            ans=req.get('预测'); topology=req.get('结构')
            if not isinstance(ans,list) or len(ans)!=len(self.targets) or any(not (type(a)==int and a in (0,1) or a=='未知') for a in ans) or not isinstance(topology,str):return {'错误':'提交四项预测和结构字符串'}
            cs=candidates(self.obs); expected=[consensus(cs,x) for x in self.targets]; top=describe(cs[0]) if len(cs)==1 else '未知'
            self.closed=True
            return {'预测正确数':sum(a==b for a,b in zip(ans,expected)),'预测总数':len(expected),'结构正确':topology==top,'消耗':self.initial_budget-self.budget,'确定问题数':sum(a!='未知' for a in expected),'结构已唯一确定':len(cs)==1}
        return {'错误':'未知操作'}
    def evolve(self):
        if not self.closed: return {'错误':'须先提交本轮'}
        self.model=self.rng.choice([m for m in MODELS if m!=self.model]);self.epoch+=1;self.obs.clear();self.closed=False;self.budget=self.initial_budget; self.targets=self.rng.sample(VECTORS,4)
        return self.public() | {'变更':'输出规律或连接关系已改变；旧观测仅适用于旧版本。'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int);a=p.parse_args();w=World(a.seed)
    print(json.dumps(w.public(),ensure_ascii=False),flush=True)
    for line in __import__('sys').stdin:
        try:
            r=json.loads(line); result=w.evolve() if isinstance(r,dict) and r.get('操作')=='下一阶段' else w.step(r)
        except (ValueError,TypeError):result={'错误':'非法JSON'}
        print(json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
