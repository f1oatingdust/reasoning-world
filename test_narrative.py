import itertools,json,subprocess,sys
from narrative import World,ROOMS

def oracle(kind,m,d):
    if kind=='运输':
        x=ROOMS.index(m[0]); return ROOMS[[0,2,1][x] if d==3 else x]
    if kind=='账目':return str(sum((10,m[0],-m[1])))
    return m[0]+'端'

def run():
    count=0; cases=0
    for kind in ('运输','账目','故障'):
        w=World(kind,0)
        for truth in w.models:
            for day in (1,3):
                available=[s for s in w.sources if s!='更正通知' or day==3]
                for mask in range(1<<len(available)):
                    w=World(kind,0);w.truth=truth;w.day=day
                    for i,s in enumerate(available):
                        if mask>>i&1: assert '观测' in w.act('请查看'+s+'。')
                    # Independent observation signature enumeration (not World.possibilities).
                    def signature(m,s):
                        if kind=='运输':
                            if s=='装箱照片':return m[0] if day==3 or m[0]=='甲室' else '乙室或丙室'
                            return {'交接清单':m[1],'封签复核':m[2],'巡查记录':'通道畅通'}[s]
                        if kind=='账目':return dict(zip(w.sources,(m[0]+m[2],m[1],m[2],10)))[s]
                        a,op=m
                        if s=='单端复核':return a
                        if s=='组合试验':return op
                        pair=('甲','乙') if s=='甲乙试验' else ('乙','丙');bits=[int(x!=a) for x in pair]
                        return int(all(bits) if op=='且' else any(bits))
                    possible=[m for m in w.models if all(signature(m,s)==signature(truth,s) for i,s in enumerate(available) if mask>>i&1)]
                    vals={oracle(kind,m,day) for m in possible};ans=next(iter(vals)) if len(vals)==1 else '证据不足'
                    assert w.expected()==ans;count+=1
                    assert oracle(kind,truth,day) in vals;count+=1
                    assert w.act('提交'+ans)['正确'];count+=1
                    assert '错误' in w.act('提交'+ans);count+=1;cases+=1
    w=World('账目',0,budget=1);assert '错误' in w.act('请查看更正通知');assert w.budget==1;assert '观测' in w.act('请查看入库单');assert '错误' in w.act('请查看出库单');count+=4
    w=World('运输',0);w.truth=('乙室','甲室','丙室');w.act('查看交接清单');w.act('查看封签复核');assert w.expected()=='乙室';w.act('推进到第三日');assert w.expected()=='丙室';count+=2
    p=subprocess.run([sys.executable,'narrative.py','故障','--seed','2'],input='{"text":"提交证据不足"}\n',text=True,capture_output=True,check=True);rows=[json.loads(l) for l in p.stdout.splitlines()];assert rows[1]['正确'];assert 'truth' not in rows[0];count+=2
    return {'自然语言证据子集场景':cases,'断言':count,'结果':'通过'}
if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False))
