"""External synthetic investigation environment; no Wangxing inference code."""
import random,json,sys
from collections import defaultdict

class World:
    def __init__(self,kind,seed,days=120):
        if kind not in ('库存','信号'): raise ValueError('未知世界')
        self.kind,self.days=kind,days
        self.r=random.Random(seed); self.names=[f'{kind}{i:03d}' for i in range(100)]
        self.initial={n:self.r.randint(100,200) if kind=='库存' else self.r.randrange(2) for n in self.names}
        self.parent={n:self.names[(i-1)//2] for i,n in enumerate(self.names) if i} if kind=='信号' else {}
        self.events=[]; self.corrections=[]; self.index=defaultdict(list)
        for day in range(1,days+1):
            for k in range(90):
                n=self.r.choice(self.names); val=self.r.choice([-2,-1,1,2]) if kind=='库存' else self.r.randrange(2)
                e={'编号':len(self.events)+1,'日期':day,'对象':n,'值':val}; self.events.append(e); self.index[n].append(e)
                if k==0 and day+7<=days:
                    self.corrections.append({'编号':e['编号'],'对象':n,'日期':day,'到达':day+7,'更正值':-val if kind=='库存' else 1-val})
        self.day=1; self.budget=40; self.seen=set(); self.seen_c=set(); self.initial_seen=set()
    def intro(self):
        return {'世界':self.kind,'对象':self.names,'依赖':self.parent,'日期':self.day,'预算':self.budget,'说明':'库存值为增减量；信号值为本地开关状态，节点输出为自身及全部祖先开关均开启。更正只在到达日生效。查询按对象及日期区间返回截至当前日已到达的记录和更正。预算按对象数及区间长度计费。'}
    def closure(self,n):
        if n not in self.initial: raise ValueError('未知对象')
        out=[n]
        while n in self.parent: n=self.parent[n];out.append(n)
        return out
    def state(self):
        vals=self.initial.copy(); fixes={c['编号']:c['更正值'] for c in self.corrections if c['到达']<=self.day}
        for e in self.events:
            if e['日期']>self.day: break
            n=e['对象'];v=fixes.get(e['编号'],e['值'])
            if self.kind=='库存':vals[n]+=v
            else:vals[n]=v
        return vals
    def result(self,n,change=None):
        vals=self.state()
        if change:
            a,v=change
            if a not in vals or type(v)!=int or (self.kind=='信号' and v not in (0,1)):raise ValueError('非法干预')
            vals[a]=v
        return vals[n] if self.kind=='库存' else int(all(vals[x] for x in self.closure(n)))
    def covered(self,n):
        # Conservative public evidence standard, not a complete epistemic solver.
        need=self.closure(n)
        return all(x in self.initial_seen and all(e['编号'] in self.seen for e in self.index[x] if e['日期']<=self.day) and all(c['编号'] in self.seen_c for c in self.corrections if c['对象']==x and c['到达']<=self.day) for x in need)
    def act(self,a):
        op=a.get('操作')
        if op=='推进':
            d=a['日期'];
            if type(d)!=int or not self.day<d<=self.days:raise ValueError('非法日期')
            self.day=d;return {'日期':d,'预算':self.budget}
        if op=='查询':
            ns=a['对象'];lo,hi=a['起日'],a['止日']
            if not isinstance(ns,list) or not ns or len(set(ns))!=len(ns) or any(n not in self.initial for n in ns) or type(lo)!=int or type(hi)!=int or not 1<=lo<=hi<=self.day:raise ValueError('非法查询')
            cost=len(ns)*(1+(hi-lo)//30)
            if cost>self.budget:raise ValueError('预算不足')
            es=[e for n in ns for e in self.index[n] if lo<=e['日期']<=hi];cs=[c for c in self.corrections if c['对象'] in ns and lo<=c['日期']<=hi and c['到达']<=self.day]
            self.budget-=cost;self.seen.update(e['编号'] for e in es);self.seen_c.update(c['编号'] for c in cs)
            if lo==1:self.initial_seen.update(ns)
            return {'初始':{n:self.initial[n] for n in ns} if lo==1 else {},'记录':sorted(es,key=lambda e:e['编号']),'更正':cs,'预算':self.budget}
        if op=='提交':
            n=a['对象'];self.closure(n); change=a.get('干预');ans=a['答案'];truth=self.result(n,change)
            sufficient=self.covered(n)
            expected=truth if sufficient else '证据不足'
            return {'正确':type(ans)==type(expected) and ans==expected,'证据覆盖':sufficient,'预算':self.budget}
        raise ValueError('未知操作')

def main():
    w=World(sys.argv[1],int(sys.argv[2]));print(json.dumps(w.intro(),ensure_ascii=False),flush=True)
    for line in sys.stdin:
        try: out=w.act(json.loads(line))
        except (ValueError,TypeError,KeyError,AttributeError) as e:out={'错误':str(e)}
        print(json.dumps(out,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
