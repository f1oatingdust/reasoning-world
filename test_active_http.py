import json,subprocess,sys,urllib.request,socket
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
p=subprocess.Popen([sys.executable,'server.py','--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
def post(path,body):
    req=urllib.request.Request(f'http://127.0.0.1:{port}/api/'+path,json.dumps(body).encode(),{'Content-Type':'application/json'});return json.load(urllib.request.urlopen(req,timeout=10))
try:
    assert 'http' in p.stdout.readline()
    j=post('start',{'mode':'行动'});sid=j['session'];state=j['result']
    def act(k,params={},ok=True):
        global state
        old=state['revision'];r=post('act',{'session':sid,'action':{'id':k,'params':params,'revision':old}})['result'];state=r['state'];assert ('错误' not in r['feedback'])==ok;assert state['revision']==old+int(ok);return r['feedback']
    act('deposit',ok=False);act('search');act('move:库房');act('open:蓝箱');r=act('inspect:蓝箱');box='蓝箱' if '目标样本' in r['观测'] else '绿箱'
    if box=='绿箱':act('open:绿箱')
    act('take:'+box);act('move:大厅');assert act('deposit')['任务成功'];assert state['closed'];assert post('resume',{'session':sid})['result']==state;post('close',{'session':sid});print('Active HTTP: legal actions, invalid action, delivery, resume passed')
finally:p.terminate();p.wait(timeout=5)
