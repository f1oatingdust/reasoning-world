import json,subprocess,sys,urllib.request,urllib.error,socket
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
p=subprocess.Popen([sys.executable,'server.py','--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
def post(path,body):
    req=urllib.request.Request(f'http://127.0.0.1:{port}/api/'+path,json.dumps(body).encode(),{'Content-Type':'application/json'})
    return json.load(urllib.request.urlopen(req,timeout=10))
try:
    assert 'http' in p.stdout.readline()
    for mode in ('长程','运输','账目','故障','二进制'):
        j=post('start',{'mode':mode}); sid=j['session']; initial=j['result']; trace=[{'start':initial}];state=initial
        for _ in range(3):
            a=next(x for x in state['actions'] if x['enabled'] and not x['fields'] and x['id'].startswith(('inspect:','experiment:')))
            req={'id':a['id'],'params':{},'revision':state['revision']}; r=post('act',{'session':sid,'action':req})['result'];state=r['state'];trace.append({'action':a['id'],'params':{},'feedback':r['feedback'],'state':state})
            resumed=post('resume',{'session':sid});assert resumed=={'result':state,'trace':trace};assert post('resume',{'session':sid})==resumed
        post('close',{'session':sid})
        try:post('resume',{'session':sid});raise AssertionError('closed session restored')
        except urllib.error.HTTPError as e:assert e.code==404
    print('Resume: five worlds, 15 operation checkpoints, read-only repeat and close passed')
finally:p.terminate();p.wait(timeout=5)
