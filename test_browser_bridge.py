"""Optional end-to-end browser regression: requires Playwright and Chromium."""
import socket,subprocess,sys,os,shutil,json,urllib.request,pathlib
from playwright.sync_api import sync_playwright
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
p=subprocess.Popen([sys.executable,'server.py','--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
try:
    assert 'http' in p.stdout.readline()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page(viewport={'width':1360,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept());page.goto('about:blank');
        def bridge(path,body):
            req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,json.dumps(body).encode(),{'Content-Type':'application/json'});return json.load(urllib.request.urlopen(req,timeout=10))
        page.expose_function('testBridge',bridge)
        html=pathlib.Path('web/index.html').read_text();page.set_content(html.replace('<script>', '<script>Object.defineProperty(window,"localStorage",{value:{getItem:()=>null,setItem:()=>{}}});window.fetch=async(path,opts)=>({ok:true,json:async()=>window.testBridge(path,JSON.parse(opts.body))});</script><script>',1))
        def form(id):return page.locator('form[data-action="'+id+'"]')
        def click(id):
            form(id).locator('button').click()
            page.wait_for_function("document.getElementById('status').textContent==='反馈已收到'")
        def start(mode):
            page.locator('#mode').select_option(mode)
            page.locator('#start').click()
            page.wait_for_function("document.getElementById('status').textContent==='世界已启动'")
        start('行动');assert form('deposit').locator('button').is_disabled();click('search');click('move:库房');click('open:蓝箱');click('inspect:蓝箱');box='蓝箱' if '目标样本' in page.locator('#evidence article').last.inner_text() else '绿箱';
        if box=='绿箱':click('open:绿箱')
        click('take:'+box);click('move:大厅');click('deposit');assert '已结束' in page.locator('#stats').inner_text();
        assert not errors,errors
        page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');browser.close()
    print('Browser DOM via HTTP test bridge: active action route and mobile width passed')
finally:p.terminate();p.wait(timeout=5)
