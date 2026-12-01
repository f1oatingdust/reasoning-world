"""Natural-language action world. Hidden contents never enter public state."""
import random

class ActiveWorld:
    def __init__(self,seed=None):
        self.rng=random.Random(seed); self.room='大厅'; self.tick=0; self.budget=24; self.closed=False
        self.locations={'蓝箱':'库房','绿箱':'实验室'}; self.opened=set(); self.key=False; self.searched=set(); self.held=None; self.delivered=[]
        target=self.rng.choice(['蓝箱','绿箱']); self.contents={c:'目标样本' if c==target else '对照样本' for c in self.locations}
        self.moved=False; self.unlocked=False
    def state(self):
        from protocol import action, integer
        a=[]
        def add(k,label,cost=1,ok=True,why='',fields=()):
            reason='任务结束' if self.closed else '预算不足' if self.budget<cost else why if not ok else ''
            a.append(action(k,label,fields,not reason,reason,cost))
            if k=='wait':a[-1]['cost_rule']={'field':'时段','per_unit':1}
        for r in ['大厅','库房','实验室']:
            if r!=self.room:add('move:'+r,'前往'+r)
        add('look','查看当前房间')
        if self.room=='大厅':
            add('search','搜索服务台',ok='大厅' not in self.searched,why='已搜索')
            add('deposit','交付手中物品',ok=self.held is not None,why='没有携带物品')
        if self.room=='库房':add('ask','请管理员解除蓝箱锁',ok=not self.unlocked,why='已解锁')
        for c,r in self.locations.items():
            if r!=self.room:continue
            add('open:'+c,'打开'+c,ok=c not in self.opened and (c!='蓝箱' or self.key or self.unlocked),why='已打开' if c in self.opened else '需要钥匙或管理员协助')
            if c in self.opened:
                add('inspect:'+c,'检查'+c)
                add('take:'+c,'取出'+c+'内物品',ok=self.held is None and self.contents[c] is not None,why='手中已有物品' if self.held else '箱内为空')
                add('put:'+c,'将手中物品放入'+c,ok=self.held is not None and self.contents[c] is None,why='没有携带物品或箱内已有物品')
        add('wait','等待若干时段',fields=[integer('时段',1,max(1,min(3,self.budget)))])
        visible='、'.join(c+('（已打开，箱内：'+(self.contents[c] or '空')+'）' if c in self.opened else '（上锁）' if c=='蓝箱' and not self.unlocked else '（关闭，未上锁）') for c,r in self.locations.items() if r==self.room) or '无箱子'
        return dict(mode='行动',day=self.tick,budget=self.budget,closed=self.closed,intro=f'任务：找到目标样本并交付大厅服务台。第4时段结束时，未打开的绿箱将由工作人员移至库房。蓝箱初始上锁；大厅有服务台，库房有管理员。钥匙可在开箱时解锁。打开容器即可看到内容。每次操作消耗相应时段，等待按时段计费。\n当前位置：{self.room}；可见：{visible}；携带：{self.held or "无"}；钥匙：{"有" if self.key else "无"}。',actions=a,location=self.room,carrying=self.held,key=self.key,visible_containers=[dict(name=c,opened=c in self.opened,locked=c=='蓝箱' and not self.unlocked,**({'contents':self.contents[c]} if c in self.opened else {})) for c,r in self.locations.items() if r==self.room],outcome='成功' if '目标样本' in self.delivered else '预算耗尽' if self.closed else '进行中',questions=[dict(id=1,label='交付目标样本',done='目标样本' in self.delivered)])
    def execute(self,k,p):
        verb,_,obj=k.partition(':'); n=p.get('时段',1); text=''; result={}
        if verb=='move':self.room=obj;text='你进入'+obj+'。'
        elif verb=='look':text=f'时段{self.tick}观察：'+self.state()['intro'].split('\n')[-1]
        elif verb=='search':self.searched.add('大厅');self.key=True;text='服务台抽屉里有一把蓝箱钥匙，你取得了它。'
        elif verb=='ask':self.unlocked=True;text='管理员解除蓝箱锁。'
        elif verb=='open':
            if obj=='蓝箱' and not self.unlocked:
                self.unlocked=True;text='你用钥匙解除了蓝箱锁。'
            self.opened.add(obj);text+=obj+'已打开，箱内：'+(self.contents[obj] or '空')+'。'
        elif verb=='inspect':text=obj+'内：'+(self.contents[obj] or '空')+'。'
        elif verb=='take':self.held=self.contents[obj];self.contents[obj]=None;text='你取出'+self.held+'。'
        elif verb=='put':self.contents[obj]=self.held;text='你将'+self.held+'放入'+obj+'。';self.held=None
        elif verb=='deposit':
            item=self.held;self.delivered.append(item);self.held=None;text='服务台收到'+item+'。';result['任务成功']=item=='目标样本';self.closed=item=='目标样本'
        elif verb=='wait':text=f'等待了{n}个时段。'
        else:raise ValueError(k)
        self.tick+=n;self.budget-=n
        if self.tick>=4 and not self.moved:
            self.moved=True
            if '绿箱' not in self.opened:
                old=self.locations['绿箱'];self.locations['绿箱']='库房'
                if self.room in (old,'库房'):text+='第4时段：你看到工作人员将绿箱移至库房。'
        if self.budget==0:
            self.closed=True
            if '目标样本' not in self.delivered:result['预算耗尽']=True
        return {'观测':text,'日期':self.tick,'预算':self.budget,'消耗':n,'当前位置':self.room,'任务状态':'成功' if '目标样本' in self.delivered else '预算耗尽' if self.closed else '进行中',**result}
