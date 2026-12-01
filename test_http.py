import json,subprocess,sys,urllib.request,socket
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
p=subprocess.Popen([sys.executable,'server.py','--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
base=f'http://127.0.0.1:{port}'
def post(path,body):
    req=urllib.request.Request(base+'/api/'+path,json.dumps(body).encode(),{'Content-Type':'application/json'});return json.load(urllib.request.urlopen(req,timeout=10))
try:
    assert 'http' in p.stdout.readline();assert '推理世界' in urllib.request.urlopen(base).read().decode()
    for mode in ('长程','运输','账目','故障','二进制'):
        j=post('start',{'mode':mode});sid=j['session'];state=j['result']
        def act(id,params,ok=True,rev=None):
            global state
            old=state['revision'];r=post('act',{'session':sid,'action':{'id':id,'params':params,'revision':old if rev is None else rev}})['result'];state=r['state'];assert ('错误' not in r['feedback'])==ok,r;assert state['revision']==old+int(ok);return r['feedback']
        assert 'truth' not in state and 'model' not in state
        if mode=='长程':
            act('inspect:更正通知',{},False);act('advance',{'日期':120});act('history',{'数量':1001},False);assert len(act('history',{'数量':1000})['观测流'])==1000
            act('inspect:入库记录',{});act('inspect:入库记录',{},False);act('answer:1',{'答案':'证据不足','证据':['E99']},False)
            act('answer:1',{'答案':'证据不足','证据':[]});assert not state['closed'];act('answer:1',{'答案':'证据不足','证据':[]},False)
            act('answer:2',{'答案类型':'证据不足','数量':0,'证据':[]});assert not state['closed'];act('answer:3',{'答案':'证据不足','证据':[]});assert state['closed'];act('history',{'数量':1},False)
        elif mode=='二进制':
            act('experiment:0000',{});act('experiment:0000',{},False);act('evolve',{},False);act('submit',{'预测1':'未知','预测2':'未知','预测3':'未知','预测4':'未知','结构':'未知'});assert state['closed'];act('evolve',{});assert state['version']==2 and state['budget']==8 and not state['closed']
        else:
            act('advance',{});a=next(a for a in state['actions'] if a['id'].startswith('inspect:') and a['enabled']);act(a['id'],{});act(a['id'],{},False)
            params={'答案类型':'证据不足','数量':0} if mode=='账目' else {'答案':'证据不足'};act('answer:1',params);assert state['closed']
        act('nonexistent',{},False,rev=-1);assert post('close',{'session':sid})['已关闭']
    print('HTTP: five worlds, lifecycle, validation and version switching passed')
finally:p.terminate();p.wait(timeout=5)
