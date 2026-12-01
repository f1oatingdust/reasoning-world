"""External evaluator; never imported into cognitive kernel."""
import argparse, itertools, json, random, re, secrets, sys
ROOMS=('甲室','乙室','丙室')
MODELS=tuple(itertools.product(itertools.permutations(ROOMS),range(2,7),range(1,4),(0,1)))
QUESTIONS=('样本当前在哪个房间','样本当前有多少件','能否确定记录员故意写错')
UNKNOWN='证据不足'
class World:
    def __init__(self,seed=None,budget=24):
        self.r=random.Random(secrets.randbits(128) if seed is None else seed)
        self.truth=self.r.choice(MODELS); self.budget=budget; self.initial=budget; self.day=1; self.closed=False; self.submitted=set(); self.seen={}; self.cursor=0
        self.events=[]; self.archive={}; self.make_history()
    def make_history(self):
        stock=[self.r.randrange(20,50) for _ in range(100)]
        for day in range(1,121):
            for i in range(90):
                k=self.r.randrange(100); delta=self.r.choice((-2,-1,1,2)); delta=delta if stock[k]+delta>=0 else 0; stock[k]+=delta
                text=self.r.choice([f'周转架{k+1:03d}号普通耗材净变动{delta:+d}件。',f'普通耗材记录：{k+1:03d}号架本次增减为{delta:+d}件。'])
                self.events.append({'编号':f'H{len(self.events)+1:05d}','日期':day,'观测':text})
        for i,(name,arrival) in enumerate([('样本照片',1),('木模交接',1),('织物封签',1),('入库记录',1),('取用记录',1),('更正通知',90),('搬运签收',60),('巡查记录',1)],1):
            self.archive[name]=(f'E{i:02d}',arrival)
    def value(self,m,s):
        p,a,b,c=m
        return {'样本照片':p[0] if p[0]=='甲室' else '乙室或丙室','木模交接':p[1],'织物封签':p[2],'入库记录':a+c,'取用记录':b,'更正通知':c,'搬运签收':'乙室与丙室整批互换','巡查记录':'通道畅通'}[s]
    def answer(self,m,q):
        p,a,b,c=m
        if q==1:return ({'甲室':'甲室','乙室':'丙室','丙室':'乙室'}[p[0]] if self.day>=60 else p[0])
        if q==2:return str(10+a-b)
        return UNKNOWN
    def possible(self,ids):
        return [m for m in MODELS if all(self.value(m,s)==v for e,(s,v) in self.seen.items() if e in ids)]
    def expected(self,q,ids):
        vals={self.answer(m,q) for m in self.possible(ids)}
        return next(iter(vals)) if len(vals)==1 else UNKNOWN
    def intro(self):
        return {'观测':'样本、木模、织物最初分置甲乙丙室，各占一室。样本期初10件，实际入库2至6件、取用1至3件，入库记录可能多记1件。样本整批随所在房间搬运。'+('第60日乙丙室已交换物品。' if self.day>=60 else '第60日乙丙室将交换物品（计划保证执行）。')+('复核通知已可申请。' if self.day>=90 else '第90日复核通知才可取得。')+'普通耗材与样本无关。','问题':dict(enumerate(QUESTIONS,1)),'档案':list(self.archive),'日期':self.day,'预算':self.budget,'历史记录数':len(self.events)}
    def render(self,s,v):
        text={'样本照片':f'初始样本照片定位为{v}。','木模交接':f'木模最初交接到{v}。','织物封签':f'织物的初始房间是{v}。','入库记录':f'原入库单记载样本增加{v}件。','取用记录':f'实际取用样本{v}件。','更正通知':f'复核确认原入库单多记{v}件。','搬运签收':f'签收确认{v}。','巡查记录':f'巡查：{v}。'}[s]
        return self.r.choice((text,'档案员回复：“'+text+'”','复核摘录：'+text))
    def act(self,text):
        if self.closed:return {'错误':'考试已结束'}
        if not isinstance(text,str):return {'错误':'需要文本'}
        text=text.strip().rstrip('。！？?!')
        m=re.fullmatch(r'(?:推进到|进入)第(\d+)日',text)
        if m:
            d=int(m[1]);
            if not self.day<d<=120:return {'错误':'日期范围无效'}
            self.day=d;return {'日期':d,'观测':'日期已推进；第60日交换计划已执行。' if d>=60 else '日期已推进。'}
        m=re.fullmatch(r'(?:请)?(?:查看|查询|调取|提供)(.+)',text)
        if m:
            s=m[1].strip()
            if s not in self.archive:return {'错误':'未知档案'}
            e,d=self.archive[s]
            if d>self.day:return {'错误':'尚未到达'}
            if e in self.seen:return {'错误':'重复请求'}
            if self.budget<1:return {'错误':'预算不足'}
            v=self.value(self.truth,s);self.seen[e]=(s,v);self.budget-=1
            return {'编号':e,'日期':self.day,'观测':self.render(s,v),'预算':self.budget}
        m=re.fullmatch(r'读取历史(\d+)条',text)
        if m:
            n=int(m[1]);
            if not 1<=n<=1000:return {'错误':'单批1至1000条'}
            end=min(self.cursor+n,self.day*90); rows=self.events[self.cursor:end];self.cursor=end
            return {'观测流':rows,'已读':self.cursor}
        m=re.fullmatch(r'提交\s*(\d+)\s*[：:]\s*(.+?)(?:\s*；证据[：:]\s*(.*))?',text)
        if m:
            q=int(m[1]); a=m[2].strip().removesuffix('件'); ids=set(filter(None,re.split(r'[,，、\s]+',m[3] or '')))
            if q not in (1,2,3) or q in self.submitted or not ids<=self.seen.keys():return {'错误':'问题或证据编号无效'}
            if a in ('未知','无法确定','不能确定'):a=UNKNOWN
            if not (a==UNKNOWN or q==1 and a in ROOMS or q==2 and re.fullmatch(r'\d+',a) or q==3 and a=='能确定'):return {'错误':'答案格式不支持'}
            exp=self.expected(q,self.seen); cited=self.expected(q,ids)
            minimum=None
            if exp!=UNKNOWN:
                for n in range(len(self.seen)+1):
                    if any(self.expected(q,z)==exp for z in itertools.combinations(self.seen,n)):minimum=n;break
            self.submitted.add(q); self.closed=len(self.submitted)==3
            return {'结论正确':a==exp,'引用充分':None if a==exp==UNKNOWN else a==exp and cited==exp,'证据充分':exp!=UNKNOWN,'引用数':len(ids),'已取得证据内最少引用数':minimum,'消耗':self.initial-self.budget,'已结束':self.closed,'问题编号':q}
        return {'错误':'支持查看档案、推进到第N日、读取历史N条、提交 问题号：答案；证据：编号'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int);a=p.parse_args();w=World(a.seed)
    print(json.dumps(w.intro(),ensure_ascii=False),flush=True)
    for line in sys.stdin:
        try:
            q=json.loads(line);out=w.act(q.get('text') if isinstance(q,dict) else None)
        except (ValueError,TypeError):out={'错误':'非法请求'}
        print(json.dumps(out,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
