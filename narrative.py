import argparse,itertools,json,random,re,secrets,sys
ROOMS=('甲室','乙室','丙室')
class World:
    def __init__(self,kind,seed=None,budget=6):
        self.kind=kind; self.r=random.Random(seed if seed is not None else secrets.randbits(128)); self.budget=budget; self.initial=budget; self.day=1; self.closed=False; self.seen={}
        if kind=='运输':
            self.models=list(itertools.permutations(ROOMS)); self.sources=('装箱照片','交接清单','封签复核','巡查记录')
        elif kind=='账目':
            self.models=list(itertools.product(range(2,7),range(1,4),(0,1))); self.sources=('入库单','出库单','更正通知','库存旧照')
        elif kind=='故障':
            self.models=list(itertools.product(('甲','乙','丙'),('且','或'))); self.sources=('甲乙试验','乙丙试验','单端复核','组合试验')
        else: raise ValueError('未知世界')
        self.truth=self.r.choice(self.models)
    def intro(self):
        t={'运输':'三件展品青瓷、木雕、织锦最初分置甲、乙、丙三室，具体对应关系未知，每室恰有一件。第3日乙室与丙室整批互换。调查青瓷当前所在房间。','账目':'期初有10件材料。实际入库2至6件，出库1至3件。入库单可能准确，也可能多记1件；第3日正式核对通知到达。调查实际余额。','故障':'甲乙丙三个端中恰有一个失效。正常端值1，失效端值0。两端组合试验采用逻辑“且”或逻辑“或”，具体规律未知。调查失效端。'}[self.kind]
        if self.day>=3:
            t=t.replace('第3日乙室与丙室整批互换。','第3日乙室与丙室已整批互换。').replace('第3日正式核对通知到达。','正式核对通知已可申请。')
        return {'观测':t,'日期':self.day,'预算':self.budget,'档案':list(self.sources),'请求示例':f'请查看{self.sources[0]}。'}
    def value(self,m,s,day):
        if self.kind=='运输': return {'装箱照片':m[0] if day>=3 or m[0]=='甲室' else '乙室或丙室','交接清单':m[1],'封签复核':m[2],'巡查记录':'通道畅通'}[s]
        if self.kind=='账目':return {'入库单':m[0]+m[2],'出库单':m[1],'更正通知':m[2],'库存旧照':10}[s]
        a,op=m
        def pair(x,y):return int(a not in (x,y) or op=='或')
        return {'甲乙试验':pair('甲','乙'),'乙丙试验':pair('乙','丙'),'单端复核':a,'组合试验':op}[s]
    def result(self,m):
        if self.kind=='账目':return str(10+m[0]-m[1])
        if self.kind=='故障':return m[0]+'端'
        return {'甲室':'甲室','乙室':'丙室','丙室':'乙室'}[m[0]] if self.day>=3 else m[0]
    def possibilities(self):return [m for m in self.models if all(self.value(m,s,d)==v for (d,s),v in self.seen.items())]
    def expected(self):
        vals={self.result(m) for m in self.possibilities()};return next(iter(vals)) if len(vals)==1 else '证据不足'
    def render(self,s,v):
        a={'装箱照片':f'照片复核：青瓷最初进入{v}。','交接清单':f'木雕最初交接至{v}。','封签复核':f'织锦初始房间为{v}。','巡查记录':f'巡查结果：{v}。','入库单':f'原入库单记载增加{v}件。','出库单':f'出库记录确认取走{v}件。','更正通知':f'正式复核确认原入库单多记{v}件。','库存旧照':'期初照片确认10件。','甲乙试验':f'甲乙组合输出为{v}。','乙丙试验':f'乙丙组合输出为{v}。','单端复核':f'独立检测确认{v}端失效。','组合试验':f'设备的组合规律为{v}。'}[s]
        return self.r.choice((a,'档案员回复：“'+a+'”'))
    def act(self,text):
        if self.closed:return {'错误':'考试已经结束'}
        if not isinstance(text,str):return {'错误':'请求须为文本'}
        text=text.strip().rstrip('。！？?!')
        if text in ('推进到第三日','推进到第3日','进入第三日'):
            if self.day==3:return {'错误':'日期已到达'}
            self.day=3;return {'观测':'第3日已到达。'+('乙室与丙室整批互换。' if self.kind=='运输' else '更正通知现可申请。' if self.kind=='账目' else '设备状态及试验规律不变。'),'日期':3,'预算':self.budget}
        m=re.fullmatch(r'(?:请)?(?:查看|查询|调取|提供)(.+)',text)
        if m:
            s=m[1].strip();k=(self.day,s)
            if s not in self.sources:return {'错误':'档案不存在'}
            if s=='更正通知' and self.day<3:return {'错误':'档案尚未到达'}
            if k in self.seen:return {'错误':'重复请求'}
            if not self.budget:return {'错误':'预算不足'}
            v=self.value(self.truth,s,self.day);self.seen[k]=v;self.budget-=1
            return {'观测':self.render(s,v),'日期':self.day,'预算':self.budget}
        m=re.fullmatch(r'(?:提交|答[:：])\s*(.+)',text)
        if m:
            a=m[1].strip().removesuffix('件');a={'未知':'证据不足','无法确定':'证据不足','不能确定':'证据不足'}.get(a,a)
            if self.kind=='故障' and a in ('甲','乙','丙'):a+='端'
            valid=a=='证据不足' or (a in ROOMS if self.kind=='运输' else a in ('甲端','乙端','丙端') if self.kind=='故障' else bool(re.fullmatch(r'\d+',a)))
            if not valid:return {'错误':'答案格式不符合问题'}
            expected=self.expected();self.closed=True
            return {'正确':a==expected,'证据充分':expected!='证据不足','消耗':self.initial-self.budget,'已结束':True}
        return {'错误':'支持查看档案、推进到第三日、提交答案；暂不支持任意自然语言解析'}
def main():
    p=argparse.ArgumentParser();p.add_argument('kind',choices=['运输','账目','故障']);p.add_argument('--seed',type=int);a=p.parse_args();w=World(a.kind,a.seed)
    print(json.dumps(w.intro(),ensure_ascii=False),flush=True)
    for line in sys.stdin:
        try:q=json.loads(line);out=w.act(q.get('text') if isinstance(q,dict) else None)
        except (ValueError,TypeError):out={'错误':'非法JSON'}
        print(json.dumps(out,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
