"""Actual HTML/Chromium interaction test; every named action across all six worlds.
--bridge is a test-only fetch adapter to the real HTTP gateway, for environments
where browser loopback navigation is unavailable. It does NOT test native networking.
"""
import argparse, json, os, re, shutil, socket, subprocess, sys, time, urllib.error, urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--bridge',action='store_true');parser.add_argument('--group',choices=('all','active','other'),default='all');args=parser.parse_args()
with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
base=f'http://127.0.0.1:{port}';p=subprocess.Popen([sys.executable,'server.py','--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
counts=Counter();coverage=defaultdict(set);disabled=defaultdict(set);logs=[];network=[];errors=[];state=None;mode=None;sid=None;starttime=time.monotonic()

def http(path,body):
    req=urllib.request.Request(base+path,json.dumps(body).encode(),{'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=10) as r:status=r.status;data=json.load(r)
    except urllib.error.HTTPError as e:status=e.code;data=json.load(e)
    return {'ok':200<=status<300,'status':status,'body':data}

def bridge(path,body):
    out=http(path,body);network.append((path,body,out['body']));return out

def native_record(response):
    if '/api/' not in response.url:return
    network.append((response.url.split(base)[1],response.request.post_data_json,response.json()))

def form(k):return page.locator('form[data-action='+json.dumps(k,ensure_ascii=False)+']')
def control(k,name):return form(k).locator('[data-field='+json.dumps(name,ensure_ascii=False)+']')

def domcheck(replay=False):
    # Compare ALL forms and fields to their actual public backend schema, not mock state.
    data=page.evaluate('''() => ({intro:document.querySelector('#intro').textContent,stats:[...document.querySelectorAll('#stats .stat b')].map(e=>e.textContent),revision:document.body.dataset.revision, forms:[...document.querySelectorAll('form[data-action]')].map(f=>({id:f.dataset.action, visible:!!f.getClientRects().length, disabled:f.querySelector('button').disabled, reason:f.querySelector('small')?.textContent||'', fields:[...f.querySelectorAll('[data-field]')].map(n=>({name:n.dataset.field,tag:n.tagName,disabled:n.disabled,hidden:!n.getClientRects().length,min:n.min,max:n.max,options:n.tagName==='SELECT'?[...n.options].map(x=>x.textContent):n.tagName==='FIELDSET'?[...n.querySelectorAll('input')].map(x=>x.value):null}))}))})''')
    assert data['intro']==state['intro'] and data['revision']==str(state['revision']),(mode,data['revision'],state['revision'])
    assert str(state['budget'])==data['stats'][2],(mode,data['stats'])
    assert len(data['forms'])==len(state['actions']) and {f['id'] for f in data['forms']}=={a['id'] for a in state['actions']}
    for a in state['actions']:
        f=next(f for f in data['forms'] if f['id']==a['id']);assert f['visible'] and f['disabled']==(replay or not a['enabled']),(mode,a,f)
        if not a['enabled'] or replay:disabled[mode].add(a['id']);assert f['reason']
        assert len(a['fields'])==len(f['fields'])
        for spec,n in zip(a['fields'],f['fields']):
            assert spec['name']==n['name'];typ=spec['type']
            if typ=='choice':assert n['tag']=='SELECT' and n['options']==[str(x) for x in spec['values']]
            elif typ=='integer':assert n['tag']=='INPUT' and (n['min'],n['max'])==(str(spec['min']),str(spec['max']))
            else:assert n['tag']=='FIELDSET' and n['options']==spec['values']
            counts['控件字段对照']+=1
        counts['动作控件状态对照']+=1
    counts['页面状态与世界对照']+=1

def start(m):
    global state,mode,sid
    mode=m;page.locator('#mode').select_option(m);before=len(network);page.locator('#start').click();page.wait_for_function("document.getElementById('status').textContent==='世界已启动'");assert len(network)==before+1 and network[-1][0]=='/api/start';data=network[-1][2];state=data['result'];sid=data['session'];page.wait_for_function("document.body.dataset.revision==='0'");domcheck();counts['启动世界']+=1

def choose(k,name,v):
    spec=next(x for a in state['actions'] if a['id']==k for x in a['fields'] if x['name']==name);c=control(k,name)
    if spec['type']=='choice':c.select_option(str(spec['values'].index(v)))
    elif spec['type']=='integer':c.fill(str(v))
    else:
        for e in c.locator('input').all():e.set_checked(e.get_attribute('value') in v)

def act(k,params=None):
    global state
    params=params or {};old=state;spec=next(a for a in state['actions'] if a['id']==k);assert spec['enabled'],(mode,k,spec)
    for field in spec['fields']:
        if field['name'] in params:choose(k,field['name'],params[field['name']])
    # Ensure conditional controls are actually hidden and disabled, not only ignored by the backend.
    if '答案类型' in params:
        c=control(k,'数量');assert c.is_visible()==(params['答案类型']=='数值') and c.is_disabled()==(params['答案类型']!='数值')
    before=len(network);form(k).locator('button').click();page.wait_for_function('(rev)=>document.body.dataset.revision===String(rev)',arg=old['revision']+1)
    assert len(network)==before+1 and network[-1][0]=='/api/act';body=network[-1][1];r=network[-1][2]['result'];assert body['action']=={'id':k,'params':params,'revision':old['revision']},(mode,k,body,params)
    assert '错误' not in r['feedback'],r;state=r['state'];feedback=r['feedback'];domcheck();assert page.locator('#status').inner_text()=='反馈已收到'
    # Directly compare actual rendered text against the real HTTP feedback.
    latest=page.locator('#latest-feedback').text_content();assert latest
    if '观测' in feedback:
        assert feedback['观测'] in latest,(mode,k,latest,feedback)
        assert feedback['观测'] in (page.locator('#evidence').text_content()+page.locator('#feedback').text_content());counts['页面自然语言反馈逐条对照']+=1
    if '观测流' in feedback:assert f"已读取 {len(feedback['观测流'])} 条历史观测，累计 {feedback['已读']} 条。" in latest
    for key in ('结论正确','引用充分','证据充分','正确','任务成功','任务状态','预测正确数','结构正确','变更'):
        if key in feedback:
            val=feedback[key];value='是' if val is True else '否' if val is False else '不适用' if val is None else str(val);assert f'{key}：{value}' in latest,(mode,k,key,latest)
    label=k+(':'+str(params['时段']) if k=='wait' else '');coverage[mode].add(label);counts['实际HTML按钮执行']+=1
    logs.append({'世界':mode,'动作':k,'参数':params,'后端反馈':feedback,'页面最新反馈':latest,'新状态':{'revision':state['revision'],'budget':state['budget'],'closed':state['closed'],'day':state.get('day'),'version':state.get('version')}})
    return feedback

def check_options(k,name):
    a=next(a for a in state['actions'] if a['id']==k);spec=next(f for f in a['fields'] if f['name']==name)
    c=control(k,name)
    for i,v in enumerate(spec['values']):
        c.select_option(str(i));assert c.input_value()==str(i);counts['全部枚举选项可选']+=1

def active():
    start('行动');assert form('deposit').locator('button').is_disabled();act('look');act('move:实验室');act('open:绿箱');act('inspect:绿箱');act('take:绿箱');act('inspect:绿箱');act('put:绿箱');assert form('put:绿箱').locator('button').is_disabled();act('move:大厅');act('search');act('move:库房');act('open:蓝箱');assert form('ask').locator('button').is_disabled();act('inspect:蓝箱');act('take:蓝箱');act('inspect:蓝箱');act('put:蓝箱');act('take:蓝箱');act('move:大厅');r=act('deposit')
    if not r['任务成功']:
        act('move:实验室');act('take:绿箱');act('move:大厅');assert act('deposit')['任务成功']
    assert state['closed'] and state['outcome']=='成功'
    start('行动');act('move:实验室');act('wait',{'时段':1});r=act('wait',{'时段':2});assert '第4时段' in r['观测'] and form('open:绿箱').count()==0;act('wait',{'时段':3});act('move:库房');assert form('open:蓝箱').locator('button').is_disabled();act('ask');act('open:蓝箱');act('open:绿箱');target=next(x['name'] for x in state['visible_containers'] if x.get('contents')=='目标样本');act('take:'+target);act('move:大厅');assert act('deposit')['任务成功']
    start('行动');act('wait',{'时段':2});
    for _ in range(7):act('wait',{'时段':3})
    assert state['budget']==1 and control('wait','时段').get_attribute('max')=='1';act('wait',{'时段':1});assert state['closed'] and state['outcome']=='预算耗尽';assert all(not x['enabled'] for x in state['actions'])
    assert len(coverage['行动'])==18,coverage['行动'];print('行动：18/18 子操作及三条真实行动路径通过',flush=True)

def other():
    start('长程');assert form('inspect:更正通知').locator('button').is_disabled() and form('inspect:搬运签收').locator('button').is_disabled();assert not control('answer:2','数量').is_visible();act('history',{'数量':1});act('history',{'数量':89});assert form('history').locator('button').is_disabled()
    records={}
    for name in ('样本照片','木模交接','织物封签','入库记录','取用记录','巡查记录'):records[name]=act('inspect:'+name)['观测']
    act('advance',{'日期':60});records['搬运签收']=act('inspect:搬运签收')['观测'];act('advance',{'日期':90});records['更正通知']=act('inspect:更正通知')['观测'];act('advance',{'日期':120});act('history',{'数量':1000});assert page.locator('#history article').count()==200;page.locator('#more').click();assert page.locator('#history article').count()==400;page.locator('#filter').fill('H00001');assert page.locator('#history article').count()==1;page.locator('#filter').fill('')
    room=next(r for r in ('甲室','乙室','丙室') if r not in records['木模交接'] and r not in records['织物封签']);room={'甲室':'甲室','乙室':'丙室','丙室':'乙室'}[room];amount=10+int(re.search(r'增加(\d+)件',records['入库记录'])[1])-int(re.search(r'多记(\d+)件',records['更正通知'])[1])-int(re.search(r'取用样本(\d+)件',records['取用记录'])[1]);ids=state['evidence'];check_options('answer:1','答案');check_options('answer:2','答案类型');check_options('answer:3','答案');assert act('answer:1',{'答案':room,'证据':ids})['结论正确'];assert not state['closed'];assert act('answer:2',{'答案类型':'数值','数量':amount,'证据':['E04','E05','E06']})['引用充分'];r=act('answer:3',{'答案':'证据不足','证据':[]});assert r['结论正确'] and r['引用充分'] is None and state['closed'];assert len(coverage['长程'])==13
    start('长程');act('answer:2',{'答案类型':'证据不足','证据':[]});print('长程：13/13 动作，三题与未知条件控件通过',flush=True)
    for m,sources in [('运输',('装箱照片','交接清单','封签复核','巡查记录')),('账目',('入库单','出库单','库存旧照','更正通知')),('故障',('甲乙试验','乙丙试验','单端复核','组合试验'))]:
        start(m);records={}
        for name in sources:
            if name=='更正通知':act('advance')
            records[name]=act('inspect:'+name)['观测']
        if m!='账目':act('advance');act('inspect:'+sources[0]);act('inspect:'+sources[1]);assert state['budget']==0
        if m=='运输':
            room=next(r for r in ('甲室','乙室','丙室') if r not in records['交接清单'] and r not in records['封签复核']);answer={'甲室':'甲室','乙室':'丙室','丙室':'乙室'}[room];check_options('answer:1','答案');r=act('answer:1',{'答案':answer})
        elif m=='账目':
            amount=10+int(re.search(r'增加(\d+)件',records['入库单'])[1])-int(re.search(r'取走(\d+)件',records['出库单'])[1])-int(re.search(r'多记(\d+)件',records['更正通知'])[1]);check_options('answer:1','答案类型');r=act('answer:1',{'答案类型':'数值','数量':amount})
        else:check_options('answer:1','答案');r=act('answer:1',{'答案':re.search(r'([甲乙丙])端失效',records['单端复核'])[1]+'端'})
        assert r['正确'] and state['closed'] and len(coverage[m])==6
        if m=='账目':start(m);assert act('answer:1',{'答案类型':'证据不足'})['正确']
        print(m,'6/6 动作通过',flush=True)
    start('二进制')
    for i in range(16):
        if i==8:
            assert state['budget']==0
            for name in ('预测1','预测2','预测3','预测4','结构'):check_options('submit',name)
            act('submit',{'预测1':0,'预测2':1,'预测3':'未知','预测4':0,'结构':'未知'});act('evolve');assert state['version']==2
        act('experiment:'+format(i,'04b'))
    act('submit',{'预测1':'未知','预测2':'未知','预测3':'未知','预测4':'未知','结构':'未知'});assert len(coverage['二进制'])==18
    print('二进制：18/18 动作；全部16个组合实际点击通过',flush=True)

try:
    assert 'http' in p.stdout.readline()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page(viewport={'width':1360,'height':1000});page.set_default_timeout(10000);page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
        if args.bridge:
            page.goto('about:blank');page.expose_function('testBridge',bridge);html=Path('web/index.html').read_text();page.set_content(html.replace('<script>', '<script>const store=new Map();Object.defineProperty(window,"localStorage",{value:{getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)}});window.fetch=async(path,opts)=>{const r=await window.testBridge(path,JSON.parse(opts.body));return {ok:r.ok,status:r.status,json:async()=>r.body}};</script><script>',1))
        else:page.on('response',native_record);page.goto(base)
        if args.group in ('all','active'):active()
        if args.group in ('all','other'):other()
        # Check actual desktop and mobile layouts, no hidden action due to overflow.
        for width in (1360,768,390):page.set_viewport_size({'width':width,'height':900});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),width
        assert not errors,errors
        if args.group in ('all','active'):
            start('行动');act('search');act('move:库房');act('open:蓝箱');page.set_viewport_size({'width':1360,'height':1000});page.screenshot(path='audit_ui_actual_desktop.png',full_page=True);page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');assert page.locator('#actionpanel').bounding_box()['y'] < page.locator('#management').bounding_box()['y'];page.screenshot(path='audit_ui_actual.png',full_page=True)
        page.locator('#close').click();page.wait_for_function("document.getElementById('status').textContent.includes('世界已关闭')");assert page.locator('form[data-action]').count()==0
        browser.close()
    report={'模式':'测试桥接（实际HTML+Chromium+真实HTTP服务；非原生网络验收）' if args.bridge else '原生浏览器HTTP','计数':dict(counts),'操作覆盖':{k:sorted(v) for k,v in coverage.items()},'不可用按钮覆盖':{k:sorted(v) for k,v in disabled.items()},'动作种类合计':sum(len(v) for v in coverage.values()),'运行时JS错误':errors,'移动端宽度':'1360/768/390通过','秒':round(time.monotonic()-starttime,2)}
    outname='audit_browser_'+args.group;Path(outname+'.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');Path(outname+'_trace.json').write_text(json.dumps(logs,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False),flush=True)
finally:
    p.terminate();p.wait(timeout=5)
