import unittest, copy
from protocol import Session

class Actions(unittest.TestCase):
    def run_action(self,s,k,p=None,ok=True):
        before=copy.deepcopy(s.w.__dict__); before.pop('rng'); rev=s.revision
        r=s.act(dict(id=k,params=p or {},revision=rev)); self.assertEqual('错误' not in r,ok,r)
        self.assertEqual(s.revision,rev+int(ok))
        if not ok:self.assertEqual(before,{k:v for k,v in s.w.__dict__.items() if k!='rng'})
        return r
    def test_branches(self):
        a,b=Session('行动',0),Session('行动',0)
        for k in ['move:实验室','open:绿箱','look','look']:self.run_action(a,k)
        for k in ['move:实验室','look','look','look']:self.run_action(b,k)
        self.assertEqual(a.w.locations['绿箱'],'实验室');self.assertEqual(b.w.locations['绿箱'],'库房')
        self.run_action(b,'open:绿箱',ok=False)
    def test_routes(self):
        for seed in range(12):
            for key in [True,False]:
                s=Session('行动',seed)
                if key:self.run_action(s,'search')
                self.run_action(s,'move:库房');self.run_action(s,'open:蓝箱',ok=key)
                if not key:self.run_action(s,'ask');self.run_action(s,'open:蓝箱')
                r=self.run_action(s,'inspect:蓝箱')
                if '目标样本' in r['观测']:box='蓝箱'
                else:
                    if s.w.locations['绿箱']!='库房':self.run_action(s,'wait',{'时段':1})
                    self.run_action(s,'open:绿箱');box='绿箱'
                self.run_action(s,'take:'+box);self.run_action(s,'move:大厅');r=self.run_action(s,'deposit');self.assertTrue(r['任务成功']);self.assertTrue(s.w.closed);self.run_action(s,'look',ok=False)
    def test_reversible(self):
        s=Session('行动',1);self.run_action(s,'move:实验室');self.run_action(s,'open:绿箱');self.run_action(s,'take:绿箱');x=s.w.held;self.run_action(s,'put:绿箱');self.assertEqual(s.w.contents['绿箱'],x);self.assertIsNone(s.w.held)
    def test_invalid_budget(self):
        s=Session('行动',1);self.run_action(s,'take:蓝箱',ok=False);self.run_action(s,'deposit',ok=False);self.run_action(s,'wait',{'时段':4},False)
        for _ in range(8):self.run_action(s,'wait',{'时段':3})
        self.assertEqual(s.w.budget,0);self.assertTrue(s.w.closed);self.run_action(s,'move:库房',ok=False)
    def test_wrong_delivery(self):
        s=Session("行动",1);self.run_action(s,"move:实验室");self.run_action(s,"open:绿箱");self.run_action(s,"take:绿箱");self.run_action(s,"move:大厅");r=self.run_action(s,"deposit");self.assertFalse(r["任务成功"]);self.assertFalse(s.w.closed);self.assertIsNone(s.w.held)
    def test_hidden(self):
        a,b=Session('行动',0),Session('行动',1);self.assertNotEqual(a.w.contents,b.w.contents);self.assertEqual(a.state(),b.state());self.run_action(a,'move:库房');self.run_action(b,'move:库房');self.assertEqual(a.state(),b.state())
if __name__=='__main__':unittest.main(verbosity=2)
