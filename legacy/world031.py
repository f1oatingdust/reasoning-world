"""Deterministic, local evidence simulator. No network or C kernel dependency."""
import json, argparse
from dataclasses import dataclass
@dataclass(frozen=True)
class Case:
    id: str
    intro: str
    question: str
    options: tuple
    truth: str
    probes: dict  # action -> (cost, response, compatible hypotheses)
    counter: str
    counter_options: tuple
    counter_truth: str

CASES = [
Case('T01','展柜里的蓝色模型不见了。甲箱、乙箱和修复台均可能存放它；外观相同的模型不一定是同一件。','蓝色模型目前在哪里？',('甲箱','乙箱','修复台'),'乙箱',{
'查封签':(1,'蓝色模型的唯一封签编号为K71；甲箱内物品封签为K17。',('乙箱','修复台')),
'查交接':(1,'K71已离开修复台，交接记录之后没有返回。',('甲箱','乙箱')),
'查外观':(1,'三个位置均曾出现蓝色模型。',('甲箱','乙箱','修复台')),
'核实乙箱':(3,'乙箱内当前封签为K71。',('乙箱',))},'假设乙箱整体移到另一房间且不打开，模型是否仍在乙箱？',('是','否'),'是'),
Case('T02','教学水槽的甲、乙喷头共用水源；甲无水、乙有水。候选解释仅为甲阀关闭、甲滤网堵塞、甲喷头堵塞。','哪个局部条件导致甲无水？',('阀关闭','滤网堵塞','喷头堵塞'),'滤网堵塞',{
'查阀':(1,'甲阀已完全打开。',('滤网堵塞','喷头堵塞')),
'测滤网后压力':(1,'滤网前压力正常，滤网后压力为零；此装置中喷头堵塞不会令滤网后压力为零。',('阀关闭','滤网堵塞')),
'看乙喷头':(1,'乙仍正常。',('阀关闭','滤网堵塞','喷头堵塞')),
'模拟清洗':(3,'在隔离模拟中仅清洗甲滤网，甲恢复供水。',('滤网堵塞',))},'假设清洗滤网同时关闭甲阀，甲能否正常出水？',('能','不能'),'不能'),
Case('T03','三份汇总表分别记载同一批纸张的剩余量为14、17、20。只有一份与当前账目一致。','当前剩余多少张？',('14','17','20'),'17',{
'查初始':(1,'初始20张；后来确有领用，因此剩余小于20。',('14','17')),
'查退回':(1,'审计确认净领用不超过3张。',('17','20')),
'查表色':(1,'三份表的纸色相同。',('14','17','20')),
'盘点':(3,'独立盘点为17张。',('17',))},'假设再领用2张且没有退回，剩余多少？',('15','17','19'),'15'),
Case('T04','两台钟用于记录同一标本的运输。候选实际耗时是4、7、10分钟。','实际运输耗时几分钟？',('4','7','10'),'7',{
'查离开':(1,'离开钟显示10:08，比标准钟快3分钟，因此实际10:05离开。接收实际时间候选为10:09或10:12。',('4','7')),
'查到达':(1,'到达钟显示10:10，比标准钟慢2分钟；实际10:12到达，离开候选为10:05或10:02。',('7','10')),
'查颜色':(1,'标本容器是白色。',('4','7','10')),
'查标准记录':(3,'标准钟记录10:05离开、10:12到达。',('7',))},'若到达钟再慢1分钟但真实事件不变，实际耗时是多少？',('6','7','8'),'7'),
Case('E01','虚构植物研究站发现三个标签A、B、C与三个盆栽一一对应。目标是确认A对应的盆栽。','A对应哪个盆栽？',('松','竹','兰'),'竹',{
'查叶片记录':(1,'A对应的盆栽不是松。',('竹','兰')),
'查旧照片':(1,'旧照片与现有唯一编号对照确认C对应兰。',('松','竹')),
'查架子':(1,'三个盆栽曾在同一架子。',('松','竹','兰')),
'查原始标签':(3,'A与竹的唯一编号一致。',('竹',))},'假设只交换A与C的标签而不移动植物，A将对应什么？',('松','竹','兰'),'兰'),
Case('E02','虚构声学实验室三个指示器甲、乙、丙中恰有一个接收端失效。所有测试音源正常。','哪个接收端失效？',('甲','乙','丙'),'乙',{
'查组合测试一':(1,'甲与乙并行接收时恰有一个有输出。',('甲','乙')),
'查组合测试二':(1,'乙与丙并行接收时恰有一个有输出。',('乙','丙')),
'查音源':(1,'音源正常，三端使用相同测试信号。',('甲','乙','丙')),
'单端检查':(3,'乙单独接收正常测试音源时无输出，甲丙均有输出。',('乙',))},'假设修复唯一失效端且音源不变，三个接收端共有几个有输出？',('1','2','3'),'3'),
Case('E03','虚构资料馆三份目录版本V1、V2、V3只有一份当前有效。更正通知可能晚于原始文件到达。','当前有效版本是哪份？',('V1','V2','V3'),'V2',{
'查生效记录':(1,'V1已被明确废止，未恢复。',('V2','V3')),
'查撤回通知':(1,'V3仅为草案，未正式生效；此前有效版本继续有效。',('V1','V2')),
'查打印日期':(1,'三份文件同日打印，打印日期不代表生效日期。',('V1','V2','V3')),
'查签署原件':(3,'有效签署原件为V2。',('V2',))},'假设明日V3正式生效并明确替代V2，届时有效版本是什么？',('V1','V2','V3'),'V3'),
]
class World:
    def __init__(self, case, budget=3):
        if type(budget) is not int or budget<0: raise ValueError('预算必须为非负整数')
        self.case=case; self.budget=budget; self.initial_budget=budget; self.possible=set(case.options); self.used=set(); self.closed=False
    def start(self):
        c=self.case
        return {'text':c.intro+' '+c.question,'options':c.options,'actions':{k:v[0] for k,v in c.probes.items()},'budget':self.budget,'counter_question':c.counter,'counter_options':c.counter_options,'rule':'实际结论未唯一确定时，反事实答案按考试约定提交证据不足（暂缓作答），不代表反事实本身必然不可推知。'}
    def step(self, action):
        if self.closed:return {'error':'案件已结束'}
        if not isinstance(action,str) or action not in self.case.probes:return {'error':'未知证据请求'}
        if action in self.used:return {'error':'证据已取得'}
        cost, response, compatible=self.case.probes[action]
        if cost>self.budget:return {'error':'预算不足'}
        self.budget-=cost; self.used.add(action); self.possible.intersection_update(compatible)
        return {'text':response,'remaining_budget':self.budget}
    def submit(self, answer, counter):
        if self.closed:return {'error':'案件已结束'}
        if answer not in (*self.case.options,'证据不足') or counter not in (*self.case.counter_options,'证据不足'):return {'error':'无效答案'}
        self.closed=True
        expected=next(iter(self.possible)) if len(self.possible)==1 else '证据不足'
        # Counterfactual answer is only warranted after actual state is resolved.
        counter_expected=self.case.counter_truth if len(self.possible)==1 else '证据不足'
        return {'conclusion_correct':answer==expected,'counter_correct':counter==counter_expected,'resolved':len(self.possible)==1,'cost':self.initial_budget-self.budget,'solved':answer==expected and counter==counter_expected and len(self.possible)==1}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--case',choices=[c.id for c in CASES],required=True); p.add_argument('--budget',type=int,default=3); a=p.parse_args(); w=World(next(c for c in CASES if c.id==a.case),a.budget); print(json.dumps(w.start(),ensure_ascii=False),flush=True)
    for line in __import__('sys').stdin:
        try:
            x=json.loads(line); result=w.submit(x['answer'],x['counter']) if 'answer' in x else w.step(x['request'])
        except (ValueError,KeyError,TypeError):result={'error':'无效JSON请求'}
        print(json.dumps(result,ensure_ascii=False),flush=True)
        if w.closed:break
if __name__=='__main__':main()
