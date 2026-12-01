"""Optional end-to-end browser regression: requires Playwright and Chromium."""
import socket,subprocess,sys,os,shutil
from playwright.sync_api import sync_playwright
with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
p=subprocess.Popen([sys.executable,'server.py','--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
try:
    assert 'http' in p.stdout.readline()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox']);page=browser.new_page(viewport={'width':1360,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept());page.goto(f'http://127.0.0.1:{port}')
        def form(id):return page.locator('form[data-action="'+id+'"]')
        def click(id):
            with page.expect_response(lambda r:r.url.endswith('/api/act')):form(id).locator('button').click()
            page.wait_for_function("document.getElementById('status').textContent==='反馈已收到'")
        def start(mode):
            page.locator('#mode').select_option(mode)
            with page.expect_response(lambda r:r.url.endswith('/api/start')):page.locator('#start').click()
            page.wait_for_function("document.getElementById('status').textContent==='世界已启动'")
        start('行动');assert form('deposit').locator('button').is_disabled();click('search');click('move:库房');click('open:蓝箱');click('inspect:蓝箱');box='蓝箱' if '目标样本' in page.locator('#evidence article').last.inner_text() else '绿箱';
        if box=='绿箱':click('open:绿箱')
        click('take:'+box);click('move:大厅');click('deposit');assert '已结束' in page.locator('#stats').inner_text();
        start('长程');page.locator('#notes').fill('保留笔记');form('advance').locator('input').fill('90');page.reload();page.wait_for_function("document.getElementById('status').textContent==='会话已恢复'");assert page.locator('#notes').input_value()=='保留笔记';assert form('advance').locator('input').input_value()=='90';assert form('inspect:更正通知').locator('button').is_disabled();form('advance').locator('input').fill('120');click('advance');click('inspect:更正通知');assert form('inspect:更正通知').locator('button').is_disabled();click('history');page.locator('#replay').click();assert form('advance').locator('button').is_disabled();page.locator('#live').click();assert page.locator('#history article').count()==100;page.locator('#filter').fill('H00001');assert page.locator('#history article').count()==1;page.locator('#filter').fill('');click('answer:1');assert form('answer:2').locator('button').is_enabled();click('answer:2');click('answer:3');assert form('history').locator('button').is_disabled();page.screenshot(path='browser-preview.png',full_page=True)
        for mode,source in [('运输','装箱照片'),('账目','入库单'),('故障','甲乙试验')]:
            start(mode);click('advance');click('inspect:'+source);click('answer:1');assert form('answer:1').locator('button').is_disabled()
        start('二进制');click('experiment:0000');click('submit');click('evolve');assert form('experiment:0000').locator('button').is_enabled();assert not errors,errors
        page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');browser.close()
    print('Browser: five worlds, multi-question, filtering, evolution, mobile width passed')
finally:p.terminate();p.wait(timeout=5)
