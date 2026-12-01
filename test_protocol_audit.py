"""Independent public-protocol audit for the five legacy reasoning worlds.
Covers every action ID, finite named input, every date transition and every
history batch size. Numeric answers are partitioned by semantic equivalence.
Does not claim exhaustive Cartesian products of arbitrary input strings.
"""
import copy, itertools as it, json, random, re, time
from collections import Counter, defaultdict, deque
from pathlib import Path
from protocol import Session

ROOMS=('甲室','乙室','丙室')
SHORT={
 '运输':(('装箱照片','交接清单','封签复核','巡查记录'),list(it.permutations(ROOMS))),
 '账目':(('入库单','出库单','更正通知','库存旧照'),list(it.product(range(2,7),range(1,4),(0,1)))),
 '故障':(('甲乙试验','乙丙试验','单端复核','组合试验'),list(it.product('甲乙丙',('且','或'))))}
LONG_SOURCES=('样本照片','木模交接','织物封签','入库记录','取用记录','更正通知','搬运签收','巡查记录')
LONG_MODELS=list(it.product(it.permutations(ROOMS),range(2,7),range(1,4),(0,1)))
NUMS=(0,1,8,*range(9,16),16,999999)
COUNTS=defaultdict(Counter); MATRIX=defaultdict(Counter); EXAMPLES={}

def clone(s):
    n=copy.copy(s);n.w=copy.copy(s.w)
    # Histories/archives are immutable after construction; copy mutable evidence.
    for key in ('seen','obs','submitted'):
        if hasattr(s.w,key):setattr(n.w,key,copy.copy(getattr(s.w,key)))
    for key in ('r','rng'):
        if hasattr(s.w,key):setattr(n.w,key,copy.copy(getattr(s.w,key)))
    return n

def choices(s):return {a['id']:a for a in s.state()['actions']}
def call(s,k,p=None,ok=True):
    p={} if p is None else p;v=clone(s);before=v.state();r=v.act(dict(id=k,params=p,revision=v.revision));assert ('错误' not in r)==ok,(s.mode,k,p,r,before)
    assert v.revision==s.revision+int(ok)
    COUNTS[s.mode]['合法执行' if ok else '非法拒绝']+=1;MATRIX[s.mode+'|'+k]['合法' if ok else '拒绝']+=1
    if not ok:
        assert v.state()==before and v.w.__dict__==s.w.__dict__ or (v.state()==before and all(x==s.w.__dict__[k] for k,x in v.w.__dict__.items() if k not in ('r','rng')) and all(getattr(v.w,k).getstate()==getattr(s.w,k).getstate() for k in ('r','rng') if hasattr(v.w,k)))
    else:
        EXAMPLES.setdefault(s.mode+'|'+k,{'请求':{'id':k,'params':p,'revision':s.revision},'反馈':r,'公开状态':v.state()})
    return v,r

def unique(vals):
    vals=set(vals);return next(iter(vals)) if len(vals)==1 else '证据不足'

def short_value(kind,m,s,d):
    if kind=='运输':
        if s=='装箱照片':return m[0] if d==3 or m[0]==ROOMS[0] else '乙室或丙室'
        return {'交接清单':m[1],'封签复核':m[2],'巡查记录':'通道畅通'}[s]
    if kind=='账目':return dict(zip(SHORT[kind][0],(m[0]+m[2],m[1],m[2],10)))[s]
    bad,op=m
    if s=='单端复核':return bad
    if s=='组合试验':return op
    bits=[x!=bad for x in ('甲乙' if s=='甲乙试验' else '乙丙')]
    return int(all(bits) if op=='且' else any(bits))

def short_answer(kind,m,d):
    if kind=='运输':return ROOMS[([0,2,1] if d==3 else [0,1,2])[ROOMS.index(m[0])]]
    if kind=='账目':return str(10+m[0]-m[1])
    return m[0]+'端'

def short_text(s,v):
    return {'装箱照片':f'照片复核：青瓷最初进入{v}。','交接清单':f'木雕最初交接至{v}。','封签复核':f'织锦初始房间为{v}。','巡查记录':f'巡查结果：{v}。','入库单':f'原入库单记载增加{v}件。','出库单':f'出库记录确认取走{v}件。','更正通知':f'正式复核确认原入库单多记{v}件。','库存旧照':'期初照片确认10件。','甲乙试验':f'甲乙组合输出为{v}。','乙丙试验':f'乙丙组合输出为{v}。','单端复核':f'独立检测确认{v}端失效。','组合试验':f'设备的组合规律为{v}。'}[s]

def numeric_inputs():
    yield {'答案类型':'证据不足'},'证据不足'
    yield {'答案类型':'证据不足','数量':0},'证据不足' # legacy clients
    for n in NUMS:yield {'答案类型':'数值','数量':n},str(n)

def short_audit():
    for kind,(sources,models) in SHORT.items():
        for truth in models:
            init=Session(kind,0);init.w.truth=truth;queue=deque([(init,1,frozenset())]);seen={(1,frozenset())}
            while queue:
                s,d,obs=queue.popleft();w=s.w;st=s.state();acts=choices(s)
                assert w.day==d and w.budget==6-len(obs) and st['day']==d and st['budget']==w.budget and not st['closed']
                assert w.seen=={(dd,name):short_value(kind,truth,name,dd) for dd,name in obs}
                COUNTS[kind]['可达证据状态']+=1
                for name in sources:
                    ok=(d,name) not in obs and len(obs)<6 and not(name=='更正通知' and d==1)
                    k='inspect:'+name;assert acts[k]['enabled']==ok
                    v,r=call(s,k,ok=ok)
                    if ok:
                        val=short_value(kind,truth,name,d);t=short_text(name,val)
                        assert r=={'观测':r['观测'],'日期':d,'预算':5-len(obs)} and r['观测'] in (t,'档案员回复：“'+t+'”')
                        assert v.w.seen[d,name]==val
                        COUNTS[kind]['自然语言反馈真值对照']+=1
                        dest=(d,obs|{(d,name)})
                        if dest not in seen:seen.add(dest);queue.append((v,*dest))
                assert ('advance' in acts)==(d==1)
                v,r=call(s,'advance',ok=d==1)
                if d==1:
                    expected='第3日已到达。'+{'运输':'乙室与丙室整批互换。','账目':'更正通知现可申请。','故障':'设备状态及试验规律不变。'}[kind]
                    assert r=={'观测':expected,'日期':3,'预算':6-len(obs)} and v.state()['day']==3
                    dest=(3,obs)
                    if dest not in seen:seen.add(dest);queue.append((v,*dest))
                possible=[m for m in models if all(short_value(kind,m,n,dd)==short_value(kind,truth,n,dd) for dd,n in obs)]
                expected=unique(short_answer(kind,m,d) for m in possible)
                params=numeric_inputs() if kind=='账目' else (({'答案':a},a) for a in (*ROOMS,'证据不足') if kind=='运输') if kind=='运输' else (({'答案':a},a) for a in ('甲端','乙端','丙端','证据不足'))
                for p,a in params:
                    v,r=call(s,'answer:1',p)
                    assert r=={'正确':a==expected,'证据充分':expected!='证据不足','消耗':len(obs),'已结束':True} and v.state()['closed'];COUNTS[kind]['评分真值对照']+=1
                if not obs:
                    v,r=call(s,'answer:1',{'答案类型':'证据不足'} if kind=='账目' else {'答案':'证据不足'})
                    for k in ('advance','answer:1',*('inspect:'+name for name in sources)):call(v,k,ok=False)
        print(kind,dict(COUNTS[kind]),flush=True)

def long_value(m,s):
    p,a,b,c=m
    return (p[0] if p[0]=='甲室' else '乙室或丙室',p[1],p[2],a+c,b,c,'乙室与丙室整批互换','通道畅通')[LONG_SOURCES.index(s)]
def long_answer(m,q,d):
    if q==1:return ROOMS[([0,2,1] if d>=60 else [0,1,2])[ROOMS.index(m[0][0])]]
    if q==2:return str(10+m[1]-m[2])
    return '证据不足'
def long_text(s,v):
    return (f'初始样本照片定位为{v}。',f'木模最初交接到{v}。',f'织物的初始房间是{v}。',f'原入库单记载样本增加{v}件。',f'实际取用样本{v}件。',f'复核确认原入库单多记{v}件。',f'签收确认{v}。',f'巡查：{v}。')[LONG_SOURCES.index(s)]
def long_expected(truth,q,d,names):return unique(long_answer(m,q,d) for m in LONG_MODELS if all(long_value(m,s)==long_value(truth,s) for s in names))

def long_check_score(s,q,a,p,expected=None):
    w=s.w;names=[n for n,_ in w.seen.values()]; cited=[w.seen[e][0] for e in p['证据']];exp=long_expected(w.truth,q,w.day,names) if expected is None else expected;ce=long_expected(w.truth,q,w.day,cited)
    v,r=call(s,'answer:'+str(q),p);assert r['结论正确']==(a==exp) and r['证据充分']==(exp!='证据不足') and r['引用充分']==(None if a==exp=='证据不足' else a==exp and ce==exp) and r['问题编号']==q and r['引用数']==len(cited) and r['消耗']==len(names)
    assert v.w.submitted==w.submitted|{q} and v.state()['closed']==(len(v.w.submitted)==3)
    if exp=='证据不足':assert r['已取得证据内最少引用数'] is None
    else:
        minimum=next(n for n in range(len(names)+1) if any(long_expected(w.truth,q,w.day,sub)==exp for sub in it.combinations(names,n)))
        assert r['已取得证据内最少引用数']==minimum
    COUNTS['长程']['评分真值对照']+=1
    return v

def long_audit():
    # Independently cover every source/truth/arrival equivalence class.
    base=Session('长程',0);init=base.state()
    for truth in LONG_MODELS:
        root=clone(base);root.w.truth=truth;assert root.state()==init
        for day in (1,59,60,89,90,120):
            s=root if day==1 else call(root,'advance',{'日期':day})[0]
            for i,name in enumerate(LONG_SOURCES,1):
                eid=f'E{i:02d}';arrival=90 if name=='更正通知' else 60 if name=='搬运签收' else 1
                assert choices(s)['inspect:'+name]['enabled']==(day>=arrival)
                v,r=call(s,'inspect:'+name,ok=day>=arrival)
                if day>=arrival:
                    value=long_value(truth,name);text=long_text(name,value);assert r['观测'] in (text,'档案员回复：“'+text+'”','复核摘录：'+text) and r['编号']==eid and r['日期']==day and r['预算']==23
                    assert v.w.seen=={eid:(name,value)} and v.state()['evidence']==[eid];call(v,'inspect:'+name,ok=False);COUNTS['长程']['自然语言反馈真值对照']+=1
            # Empty-evidence submission: all possible truth assignments, all question classes.
            if day in (1,120):
                for q in (1,2,3):long_check_score(s,q,'证据不足',{'答案类型':'证据不足','证据':[]} if q==2 else {'答案':'证据不足','证据':[]})
        # Full evidence truth: all possible models and all 3 scoring paths.
        s=call(root,'advance',{'日期':120})[0]
        for name in LONG_SOURCES:s=call(s,'inspect:'+name)[0]
        for q in (1,2,3):
            ans=long_answer(truth,q,120);p={'答案类型':'数值','数量':int(ans),'证据':list(s.w.seen)} if q==2 else {'答案':ans,'证据':list(s.w.seen)}
            s=long_check_score(s,q,ans,p)
        assert s.state()['closed'];call(s,'history',{'数量':1},ok=False)
    # Every legal date pair (7140), all invalid adjacent/boundary date values.
    for start in range(1,121):
        s=base if start==1 else call(base,'advance',{'日期':start})[0]
        for d in range(start+1,121):
            v,r=call(s,'advance',{'日期':d});assert v.state()['day']==d and r=={'日期':d,'观测':'日期已推进；第60日交换计划已执行。' if d>=60 else '日期已推进。'};COUNTS['长程']['合法日期对照']+=1
        for d in (0,start,121,True,1.5):call(s,'advance',{'日期':d},ok=False)
    # All history batch sizes and all actual rows, independently check generated delta and no negative stocks.
    for seed in range(12):
        root=Session('长程',seed);r=random.Random(seed);r.choice(LONG_MODELS);stock=[r.randrange(20,50) for _ in range(100)];expected=[]
        for i in range(10800):
            k=r.randrange(100);d=r.choice((-2,-1,1,2));d=d if stock[k]+d>=0 else 0;stock[k]+=d;assert stock[k]>=0
            # Independently interpret text and random wording branch.
            variant=r.randrange(2);text=(f'周转架{k+1:03d}号普通耗材净变动{d:+d}件。',f'普通耗材记录：{k+1:03d}号架本次增减为{d:+d}件。')[variant]
            expected.append({'编号':f'H{i+1:05d}','日期':i//90+1,'观测':text})
        s=call(root,'advance',{'日期':120})[0];offset=0
        while offset<len(expected):
            n=min(1000,len(expected)-offset);s,out=call(s,'history',{'数量':n});assert out=={'观测流':expected[offset:offset+n],'已读':offset+n};COUNTS['长程']['历史观测真值对照']+=n;offset+=n
        call(s,'history',{'数量':1},ok=False)
    s=call(base,'advance',{'日期':120})[0]
    for n in range(1,1001):
        v,r=call(s,'history',{'数量':n});assert len(r['观测流'])==n and r['观测流']==s.w.events[:n] and v.state()['history_read']==n;COUNTS['长程']['批量参数对照']+=1
    for n in range(1,91):
        v,r=call(base,'history',{'数量':n});assert len(r['观测流'])==n and all(x['日期']==1 for x in r['观测流'])
    for n in (0,91,1000,1001,True,'1'):call(base,'history',{'数量':n},ok=False)
    # Citation selections: all 256 subsets, all 3 questions, representative complete world.
    s=call(base,'advance',{'日期':120})[0]
    for name in LONG_SOURCES:s=call(s,'inspect:'+name)[0]
    ids=list(s.w.seen)
    for mask in range(256):
        sub=[x for i,x in enumerate(ids) if mask>>i&1]
        for q in (1,2,3):
            ans=long_answer(s.w.truth,q,120);p={'答案类型':'数值','数量':int(ans),'证据':sub} if q==2 else {'答案':ans,'证据':sub};long_check_score(s,q,ans,p)
    for q in (1,2,3):
        opts=numeric_inputs() if q==2 else (({'答案':a},a) for a in (*ROOMS,'证据不足') if q==1) if q==1 else (({'答案':a},a) for a in ('能确定','证据不足'))
        for p,a in opts:long_check_score(s,q,a,p|{'证据':ids})
    for bad in (['E99'],['E01','E01'],[1],'E01',None):call(s,'answer:1',{'答案':'甲室','证据':bad},ok=False)
    for p in ({'答案类型':'数值','证据':[]},{'答案类型':'数值','数量':-1,'证据':[]},{'答案类型':'数值','数量':1000000,'证据':[]},{'答案类型':'数值','数量':True,'证据':[]},{'答案类型':'证据不足','数量':'0','证据':[]}):call(s,'answer:2',p,ok=False)
    print('长程',dict(COUNTS['长程']),flush=True)

NAMES='甲乙丙丁'; BMODELS=list((a,b,op) for a,b in it.combinations(range(4),2) for op in ('且','或','异或'));VECTORS=list(it.product((0,1),repeat=4))
def bval(m,v):
    a,b,op=m;n=v[a]+v[b];return int({'且':n==2,'或':n>0,'异或':n==1}[op])
def bname(m):return NAMES[m[0]]+m[2]+NAMES[m[1]]
def bscore(s,p):
    w=s.w;cs=[m for m in BMODELS if all(bval(m,x)==y for x,y in w.obs.items())];answers=[]
    for v in w.targets:
        vals={bval(m,v) for m in cs};answers.append(next(iter(vals)) if len(vals)==1 else '未知')
    structure=bname(cs[0]) if len(cs)==1 else '未知';v,r=call(s,'submit',p)
    assert r=={'预测正确数':sum(p[f'预测{i+1}']==a for i,a in enumerate(answers)),'预测总数':4,'结构正确':p['结构']==structure,'消耗':len(w.obs),'确定问题数':sum(a!='未知' for a in answers),'结构已唯一确定':len(cs)==1} and v.state()['closed']
    COUNTS['二进制']['评分真值对照']+=1;return v

def binary_audit():
    for truth in BMODELS:
        s=Session('二进制',0);s.w.model=truth
        for vec in VECTORS:
            k='experiment:'+''.join(map(str,vec));v,r=call(s,k);assert r=={'观测':f'输入{list(vec)}时，输出为{bval(truth,vec)}。','版本':1,'预算':7} and v.w.obs=={vec:bval(truth,vec)};COUNTS['二进制']['实验真值对照']+=1;call(v,k,ok=False)
        # 8 actual experiments, budget exhausted: all 16 buttons disabled.
        for vec in VECTORS[:8]:s=call(s,'experiment:'+''.join(map(str,vec)))[0]
        assert s.state()['budget']==0
        for vec in VECTORS:call(s,'experiment:'+''.join(map(str,vec)),ok=False)
        call(s,'evolve',ok=False)
        v=bscore(s,{**{f'预测{i}':'未知' for i in range(1,5)},'结构':'未知'});call(v,'submit',ok=False);u,r=call(v,'evolve');assert u.w.model!=truth and not u.w.obs and u.state()['version']==2 and u.state()['budget']==8 and not u.state()['closed'] and r['预测任务']==u.state()['targets'];COUNTS['二进制']['演化真值对照']+=1
    # Complete Cartesian product of four three-way prediction fields and 19 structure choices, both with and without acquired observations.
    s=Session('二进制',2);s2=s
    for vec in VECTORS[:8]:s2=call(s2,'experiment:'+''.join(map(str,vec)))[0]
    for t in (s,s2):
        for pred in it.product((0,1,'未知'),repeat=4):
            for top in ('未知',*(bname(m) for m in BMODELS)):bscore(t,{**{f'预测{i+1}':x for i,x in enumerate(pred)},'结构':top})
    print('二进制',dict(COUNTS['二进制']),flush=True)

def invalid_general():
    for mode in ('运输','账目','故障','长程','二进制'):
        s=Session(mode,0);before=s.state()
        for req in (None,[],{}, {'id':'不存在','params':{},'revision':0},{'id':'advance','params':{},'revision':True},{'id':'advance','params':{},'revision':-1},{'id':'advance','params':[],'revision':0}):
            assert '错误' in s.act(req) and s.state()==before;COUNTS[mode]['协议非法参数']+=1
        if mode=='账目':
            for p in ({'答案类型':'数值'},{'答案类型':'数值','数量':-1},{'答案类型':'数值','数量':1000000},{'答案类型':'数值','数量':1.0},{'答案类型':'数值','数量':True}):call(s,'answer:1',p,ok=False)
        if mode=='二进制':
            for p in ({'预测1':0},{'预测1':True,'预测2':0,'预测3':0,'预测4':0,'结构':'未知'},{'预测1':0,'预测2':0,'预测3':0,'预测4':0,'结构':'不存在'}):call(s,'submit',p,ok=False)

def main():
    start=time.monotonic();short_audit();long_audit();binary_audit();invalid_general()
    report={'计数':{k:dict(v) for k,v in COUNTS.items()},'动作矩阵':{k:dict(v) for k,v in MATRIX.items()},'范围':'短程：42种真值及所有预算内可达证据状态（含跨日），全部选项及数值等价类；长程：180真值×6到达节点×8档案、全部7140日期对、1000批量大小、12种子全历史、代表性完整证据的全部256引用子集；二进制：18真值×16输入、两种证据状态的全部1539种提交参数组合；不是任意数值字面量/所有跨世界笛卡尔组合。','秒':round(time.monotonic()-start,2)}
    Path('audit_protocol.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');Path('audit_protocol_feedback.json').write_text(json.dumps(EXAMPLES,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report['计数'],ensure_ascii=False))
if __name__=='__main__':main()
