"""Public action schema and strict validation. No hidden truth in public state."""
import argparse,json,sys
import longworld,narrative
from activeworld import ActiveWorld
from legacy import world as binary
MODES=('长程','运输','账目','故障','二进制','行动')
def choice(name,values):return {'name':name,'type':'choice','values':list(values)}
def integer(name,lo,hi):return {'name':name,'type':'integer','min':lo,'max':hi}
def numeric_answer():return [choice('答案类型',['数值','证据不足']),integer('数量',0,999999)|{'when':{'答案类型':'数值'}}]
def action(id,label,fields=(),enabled=True,reason='',cost=0):return dict(id=id,label=label,fields=list(fields),enabled=enabled,reason=reason,cost=cost)
class Session:
    def __init__(self,mode,seed=None):
        self.mode=mode;self.w=ActiveWorld(seed) if mode=='行动' else longworld.World(seed) if mode=='长程' else binary.World(seed) if mode=='二进制' else narrative.World(mode,seed);self.revision=0
    def state(self):
        w=self.w; mode=self.mode; actions=[]; questions=[]
        if mode=='行动':return w.state()|dict(revision=self.revision)
        if mode=='二进制':
            info=w.public(); state=dict(mode=mode,version=w.epoch,budget=w.budget,closed=w.closed,intro=info['信息'],targets=info['预测任务'])
            for i,x in enumerate(binary.VECTORS):
                enabled=not w.closed and w.budget>0 and x not in w.obs
                actions.append(action('experiment:'+''.join(map(str,x)),'实验 '+''.join(map(str,x)),enabled=enabled,reason='本轮结束' if w.closed else '已实验' if x in w.obs else '预算不足' if not w.budget else '',cost=1))
            actions.append(action('submit','提交四项预测与结构',[choice('预测'+str(i+1),[0,1,'未知']) for i in range(4)]+[choice('结构',['未知']+[binary.describe(m) for m in binary.MODELS])],not w.closed,'本轮结束' if w.closed else ''))
            actions.append(action('evolve','进入下一阶段',enabled=w.closed,reason='' if w.closed else '须先提交本轮'))
        else:
            long=mode=='长程'; info=w.intro(); state=dict(mode=mode,day=w.day,budget=w.budget,closed=w.closed,intro=info['观测'])
            sources=w.archive if long else w.sources
            for s in sources:
                if long:e,arrival=w.archive[s]; seen=e in w.seen
                else:arrival=3 if s=='更正通知' else 1;seen=(w.day,s) in w.seen
                reason='考试结束' if w.closed else '已取得' if seen else f'第{arrival}日解锁' if w.day<arrival else '预算不足' if w.budget<1 else ''
                actions.append(action('inspect:'+s,s,enabled=not reason,reason=reason,cost=1))
            limit=120 if long else 3
            if w.day<limit:
                actions.append(action('advance','推进时间',[integer('日期',w.day+1,limit)] if long else [],not w.closed,'考试结束' if w.closed else ''))
            if long:
                state.update(history_read=w.cursor,history_available=w.day*90,history_total=len(w.events),evidence=list(w.seen))
                n=min(1000,w.day*90-w.cursor)
                actions.append(action('history','读取历史',[integer('数量',1,max(1,n))],not w.closed and n>0,'考试结束' if w.closed else '当前历史已读完' if n==0 else ''))
                for q,label in enumerate(longworld.QUESTIONS,1):
                    done=q in w.submitted; questions.append(dict(id=q,label=label,done=done))
                    fields=[choice('答案',list(longworld.ROOMS)+['证据不足'])] if q==1 else numeric_answer() if q==2 else [choice('答案',['能确定','证据不足'])]
                    fields.append(dict(name='证据',type='multichoice',values=list(w.seen)))
                    actions.append(action('answer:'+str(q),label,fields,not done and not w.closed,'已提交' if done else '考试结束' if w.closed else ''))
            else:
                label={'运输':'青瓷当前所在房间','账目':'实际余额','故障':'失效端'}[mode];questions=[dict(id=1,label=label,done=w.closed)]
                fields=numeric_answer() if mode=='账目' else [choice('答案',list(narrative.ROOMS)+['证据不足'] if mode=='运输' else ['甲端','乙端','丙端','证据不足'])]
                actions.append(action('answer:1',label,fields,not w.closed,'已提交' if w.closed else ''))
        return state|dict(actions=actions,questions=questions,revision=self.revision)
    def act(self,req):
        if not isinstance(req,dict) or set(req)!={'id','params','revision'} or type(req['revision'])!=int or req['revision']!=self.revision or not isinstance(req['params'],dict):return {'错误':'请求无效或状态已变化'}
        a=next((x for x in self.state()['actions'] if x['id']==req['id']),None)
        if not a or not a['enabled']:return {'错误':'操作不可用'}
        p=req['params'];fs=a['fields'];
        names={f['name'] for f in fs}
        required={f['name'] for f in fs if all(p.get(k)==v for k,v in f.get('when',{}).items())}
        # Inactive conditional values may be omitted. Valid old-client fillers remain compatible.
        if not required<=set(p)<=names:return {'错误':'参数不匹配'}
        for f in fs:
            if f['name'] not in p:continue
            v=p[f['name']];t=f['type']
            valid=(type(v)==int and f['min']<=v<=f['max']) if t=='integer' else any(type(v)==type(x) and v==x for x in f['values']) if t=='choice' else isinstance(v,list) and all(isinstance(x,str) and x in f['values'] for x in v) and len(set(v))==len(v)
            if not valid:return {'错误':'参数范围无效'}
        k=a['id'];w=self.w
        if self.mode=='行动':r=w.execute(k,p)
        elif self.mode=='二进制':
            r=w.evolve() if k=='evolve' else w.step({'操作':'实验','输入':list(map(int,k.split(':')[1]))}) if k.startswith('experiment:') else w.step({'操作':'提交','预测':[p['预测'+str(i+1)] for i in range(4)],'结构':p['结构']})
        elif k.startswith('inspect:'):r=w.act('查看'+k.split(':',1)[1])
        elif k=='advance':r=w.act('推进到第'+str(p.get('日期',3))+'日')
        elif k=='history':r=w.act('读取历史'+str(p['数量'])+'条')
        else:
            ans=p.get('答案', '证据不足' if p.get('答案类型')=='证据不足' else str(p.get('数量')))
            r=w.act('提交 '+k.split(':')[1]+'：'+ans+'；证据：'+','.join(p['证据']) if self.mode=='长程' else '提交'+ans)
        if '错误' not in r:self.revision+=1
        return r

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=MODES);a=p.parse_args();s=Session(a.mode)
    print(json.dumps(s.state(),ensure_ascii=False),flush=True)
    for line in sys.stdin:
        try:r=s.act(json.loads(line))
        except (ValueError,TypeError,KeyError):r={'错误':'非法请求'}
        print(json.dumps({'feedback':r,'state':s.state()},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
