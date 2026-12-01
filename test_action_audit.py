"""Finite exhaustive reachable-state audit, with an independent reference model.
Run from the repository root. No third-party dependencies.
"""
from collections import Counter, deque, defaultdict
from dataclasses import dataclass, replace
from pathlib import Path
import copy, json, csv, time
from protocol import Session

ROOMS=('大厅','库房','实验室'); BOXES=('蓝箱','绿箱')
IDS=tuple('move:'+r for r in ROOMS)+('look','search','ask','deposit')+tuple(v+':'+c for c in BOXES for v in ('open','inspect','take','put'))+('wait',)
@dataclass(frozen=True)
class Ref:
    t:int=0; room:str='大厅'; key:bool=False; unlocked:bool=False
    opened:frozenset=frozenset(); green:str='实验室'; contents:tuple=('目标样本','对照样本')
    held:str=None; delivered:tuple=()
    @property
    def terminal(self): return self.t==24 or '目标样本' in self.delivered
    @property
    def outcome(self): return '成功' if '目标样本' in self.delivered else '预算耗尽' if self.terminal else '进行中'
    def loc(self,c): return '库房' if c=='蓝箱' else self.green
    def content(self,c): return self.contents[BOXES.index(c)]
    def visible(self):
        rows=[]
        for c in BOXES:
            if self.loc(c)!=self.room: continue
            d={'name':c,'opened':c in self.opened,'locked':c=='蓝箱' and not self.unlocked}
            if d['opened']:d['contents']=self.content(c)
            rows.append(d)
        return rows
    def location_text(self):
        v=[]
        for x in self.visible():
            c=x['name']; info=('已打开，箱内：'+(x['contents'] or '空')) if x['opened'] else ('上锁' if x['locked'] else '关闭，未上锁')
            v.append(f'{c}（{info}）')
        return f'当前位置：{self.room}；可见：'+('、'.join(v) or '无箱子')+f'；携带：{self.held or "无"}；钥匙：{"有" if self.key else "无"}。'
    def allowed(self,k,n=1):
        if self.terminal or n<1 or n>24-self.t:return False
        v,_,c=k.partition(':')
        if v=='wait':return n<=3
        if v=='move':return c in ROOMS and c!=self.room
        if v=='look':return True
        if v=='search':return self.room=='大厅' and not self.key
        if v=='ask':return self.room=='库房' and not self.unlocked
        if v=='deposit':return self.room=='大厅' and self.held is not None
        if c not in BOXES or self.loc(c)!=self.room:return False
        if v=='open':return c not in self.opened and (c=='绿箱' or self.unlocked or self.key)
        if c not in self.opened:return False
        if v=='inspect':return True
        if v=='take':return self.held is None and self.content(c) is not None
        if v=='put':return self.held is not None and self.content(c) is None
        return False
    def action_ids(self):
        ids={'move:'+r for r in ROOMS if r!=self.room}|{'look','wait'}
        if self.room=='大厅':ids|={'search','deposit'}
        if self.room=='库房':ids.add('ask')
        for c in BOXES:
            if self.loc(c)==self.room:
                ids.add('open:'+c)
                if c in self.opened:ids|={v+':'+c for v in ('inspect','take','put')}
        return ids
    def step(self,k,n):
        assert self.allowed(k,n)
        v,_,c=k.partition(':');u=self; extra={}; messages=[]
        if v=='move':u=replace(u,room=c);messages=[f'你进入{c}。']
        elif v=='look':messages=[f'时段{self.t}观察：{self.location_text()}']
        elif v=='search':u=replace(u,key=True);messages=['服务台抽屉里有一把蓝箱钥匙，你取得了它。']
        elif v=='ask':u=replace(u,unlocked=True);messages=['管理员解除蓝箱锁。']
        elif v=='open':
            if c=='蓝箱' and not self.unlocked:messages.append('你用钥匙解除了蓝箱锁。')
            u=replace(u,opened=u.opened|{c},unlocked=u.unlocked or c=='蓝箱');messages.append(f'{c}已打开，箱内：{self.content(c) or "空"}。')
        elif v=='inspect':messages=[f'{c}内：{self.content(c) or "空"}。']
        elif v=='take':
            ct=list(u.contents);ct[BOXES.index(c)]=None;u=replace(u,held=self.content(c),contents=tuple(ct));messages=[f'你取出{u.held}。']
        elif v=='put':
            ct=list(u.contents);ct[BOXES.index(c)]=self.held;u=replace(u,held=None,contents=tuple(ct));messages=[f'你将{self.held}放入{c}。']
        elif v=='deposit':u=replace(u,held=None,delivered=u.delivered+(self.held,));messages=[f'服务台收到{self.held}。'];extra['任务成功']=self.held=='目标样本'
        elif v=='wait':messages=[f'等待了{n}个时段。']
        else:raise AssertionError(k)
        u=replace(u,t=self.t+n)
        if self.t<4<=u.t and '绿箱' not in u.opened:
            u=replace(u,green='库房')
            if u.room in ('库房','实验室'):messages.append('第4时段：你看到工作人员将绿箱移至库房。')
        if u.outcome=='预算耗尽':extra['预算耗尽']=True
        return u,{'观测':''.join(messages),'日期':u.t,'预算':24-u.t,'消耗':n,'当前位置':u.room,'任务状态':u.outcome,**extra}

def check_state(s,m):
    w=s.w;p=s.state()
    assert (w.tick,w.room,w.key,w.unlocked,frozenset(w.opened),w.locations['绿箱'],tuple(w.contents[c] for c in BOXES),w.held,tuple(w.delivered))==(m.t,m.room,m.key,m.unlocked,m.opened,m.green,m.contents,m.held,m.delivered)
    assert w.locations['蓝箱']=='库房' and w.budget==24-m.t and w.moved==(m.t>=4) and w.closed==m.terminal
    assert w.searched==({'大厅'} if m.key else set())
    assert sorted(x for x in (*m.contents,m.held,*m.delivered) if x is not None)==['对照样本','目标样本']
    assert (p['day'],p['budget'],p['closed'],p['location'],p['key'],p['carrying'],p['outcome'])==(m.t,24-m.t,m.terminal,m.room,m.key,m.held,m.outcome)
    assert p['visible_containers']==m.visible() and p['intro'].split('\n')[-1]==m.location_text()
    assert p['questions'][0]['done']==('目标样本' in m.delivered)
    actions={a['id']:a for a in p['actions']}; assert len(actions)==len(p['actions']) and set(actions)==m.action_ids()
    for k,a in actions.items():
        assert a['enabled']==m.allowed(k),(m,k,a)
        assert bool(a['reason'])!=a['enabled']
        if k=='wait':assert a['fields']==[{'name':'时段','type':'integer','min':1,'max':max(1,min(3,24-m.t))}] and a['cost_rule']=={'field':'时段','per_unit':1}
        else:assert a['fields']==[] and a['cost']==1
    return p

def clone(s):
    t=copy.copy(s);t.w=copy.copy(s.w);t.w.__dict__={k:copy.copy(v) if isinstance(v,(dict,set,list)) else v for k,v in s.w.__dict__.items()};return t

def run():
    started=time.monotonic();counts=Counter();matrix=defaultdict(Counter);samples={};witnesses={};ends=Counter()
    for target in BOXES:
        seed=next(i for i in range(100) if Session('行动',i).w.contents[target]=='目标样本')
        init=Session('行动',seed);m=Ref(contents=tuple(init.w.contents[c] for c in BOXES));queue=deque([(m,init,())]);seen={m}
        while queue:
            m,s,path=queue.popleft();p=check_state(s,m);counts['可达状态']+=1
            if m.terminal:ends[m.outcome]+=1
            for k in IDS:
                for n in ((1,2,3) if k=='wait' else (1,)):
                    pms={'时段':n} if k=='wait' else {};req=dict(id=k,params=pms,revision=s.revision);sub=k+(':'+str(n) if k=='wait' else '');ok=m.allowed(k,n);v=clone(s);res=v.act(req)
                    if ok:
                        nxt,expected=m.step(k,n);assert res==expected,(m,k,res,expected);assert v.revision==s.revision+1;check_state(v,nxt)
                        counts['合法动作与反馈逐项对照']+=1;matrix[sub]['合法']+=1
                        tag=target+'|'+sub
                        if tag not in samples:samples[tag]={'初始种子':seed,'前置路径':path,'执行':req,'反馈':res,'公开状态':v.state()}
                        if nxt not in seen:seen.add(nxt);queue.append((nxt,v,path+((k,pms),)))
                    else:
                        assert '错误' in res and v.revision==s.revision;assert v.w.__dict__==s.w.__dict__ and v.state()==p
                        counts['不可用动作拒绝且状态不变']+=1;matrix[sub]['拒绝']+=1
            for params in ({},{'时段':0},{'时段':4},{'时段':True},{'时段':1.0},{'时段':'1'},{'时段':1,'额外':0}):
                v=clone(s);assert '错误' in v.act(dict(id='wait',params=params,revision=s.revision));assert v.w.__dict__==s.w.__dict__ and v.revision==s.revision;counts['非法参数与状态保护']+=1
            for k in ('look','move:大厅','open:蓝箱','take:绿箱','不存在'):
                v=clone(s);assert '错误' in v.act(dict(id=k,params={'非法':1},revision=s.revision));assert v.w.__dict__==s.w.__dict__;counts['非法参数与状态保护']+=1
            v=clone(s);assert '错误' in v.act(dict(id='look',params={},revision=s.revision-1));assert v.w.__dict__==s.w.__dict__;counts['非法参数与状态保护']+=1
        witnesses[target]={'seed':seed,'states':len(seen)}
        print(target,len(seen),dict(counts),flush=True)
    assert all(matrix[k]['合法'] and matrix[k]['拒绝'] for k in matrix)
    report={'范围':'两个隐藏初始位置，24预算内所有可达未来相关状态；全部18个动作/时段实例；合并状态相同的历史，不穷举无限格式错误。','计数':dict(counts),'初始状态覆盖':witnesses,'终止状态':dict(ends),'子操作矩阵':{k:dict(v) for k,v in matrix.items()},'秒':round(time.monotonic()-started,2)}
    Path('audit_active.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    Path('audit_feedback_examples.json').write_text(json.dumps(samples,ensure_ascii=False,indent=2)+'\n')
    with open('audit_action_matrix.csv','w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);wr.writerow(['子操作','合法执行及反馈核对','不可用拒绝']);wr.writerows((k,v['合法'],v['拒绝']) for k,v in matrix.items())
    print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':run()
