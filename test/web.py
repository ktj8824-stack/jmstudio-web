import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, subprocess, sys, time
from playwright.async_api import async_playwright
srv=subprocess.Popen([sys.executable,'-m','http.server','18900','--bind','127.0.0.1','-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        ctx=await b.new_context(viewport={'width':1500,'height':900}); pg=await ctx.new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18900/'); await pg.wait_for_function('window.__store && __store.ready')
        print('1 home:',await pg.inner_text('#page h1'),'| sub:',await pg.inner_text('#nav .sub'))
        await pg.screenshot(path='w0.png')
        await pg.evaluate('__go("canvas")'); await pg.set_input_files('#file',[IMG+'/s1.png',IMG+'/s2.png',IMG+'/c1.png'])
        await pg.wait_for_function('__S.nodes.length>=3 && __S.nodes.every(n=>n.asset)'); await pg.wait_for_timeout(1500)
        print('2 upload:',await pg.inner_text('#save'))
        await pg.keyboard.press('Control+a'); await pg.click('#menu >> text=묶기'); await pg.wait_for_timeout(300)
        await pg.click('#menu >> text=업스케일'); await pg.wait_for_timeout(1200); print('3 upscale toast:',await pg.inner_text('#toast'))
        await pg.click('#gen'); await pg.wait_for_selector('#mbox textarea'); await pg.fill('#mbox textarea','test'); await pg.click('#mbox button.pri'); await pg.wait_for_timeout(1200); print('4 gen toast:',await pg.inner_text('#toast'))
        await pg.wait_for_timeout(1200)
        await pg.reload(); await pg.wait_for_function('window.__store && __store.ready'); await pg.evaluate('__go("canvas")'); await pg.wait_for_timeout(500)
        ok=await pg.evaluate('Promise.all(__S.nodes.filter(n=>n.asset).map(n=>fetch(n.src).then(r=>r.ok))).then(a=>a.every(Boolean))')
        print('5 reload: nodes',await pg.evaluate('__S.nodes.length'),'groups',await pg.evaluate('__S.groups.length'),'images load',ok)
        await pg.screenshot(path='w1.png')
        for v in ['projects','library','templates','models']:
            await pg.evaluate('__go("%s")'%v); await pg.wait_for_timeout(500); print('page',v,await pg.locator('#page .card').count(),await pg.locator('#page .tile').count())
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: srv.terminate()
