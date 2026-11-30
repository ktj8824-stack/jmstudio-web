import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, subprocess, sys, time
from playwright.async_api import async_playwright
srv=subprocess.Popen([sys.executable,'-m','http.server','18901','--bind','127.0.0.1','-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        ctx=await b.new_context(viewport={'width':390,'height':780},has_touch=True,is_mobile=True,device_scale_factor=2); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18901/'); await pg.wait_for_function('window.__store && __store.ready')
        await pg.tap('#mtabs >> text=프로젝트'); await pg.wait_for_timeout(400); await pg.locator('#page .card.click').first.tap(); await pg.wait_for_function('__V.view==="list" && __store.ready')
        await pg.set_input_files('#file',[IMG+'/s1.png',IMG+'/c1.png',IMG+'/g1.png']); await pg.wait_for_function('__S.nodes.length>=3 && __S.nodes.every(n=>n.asset)'); await pg.wait_for_timeout(500)
        for i in range(3): await pg.locator('#page .lt .ck').nth(i).tap()
        await pg.tap('#lbar .pri'); await pg.wait_for_selector('#demoRun'); await pg.tap('#demoRun'); await pg.wait_for_timeout(500)
        print('demo graded',await pg.evaluate('__S.nodes.filter(n=>n.res).length'))
        await pg.evaluate('__S.nodes.forEach(n=>n.sel=false)'); await pg.locator('#page .lt img').first.tap(); await pg.wait_for_timeout(300); await pg.tap('#mbox >> text=틀린 곳 표시 보기'); await pg.wait_for_timeout(500)
        print('report boxes',await pg.locator('#rep .mkb').count(),'| overflowX',await pg.evaluate('document.documentElement.scrollWidth>window.innerWidth+1')); await pg.screenshot(path='p1.png')
        await pg.tap('#rep .rb >> text=크기·키 재기'); await pg.wait_for_timeout(400); await pg.screenshot(path='p2.png'); print('lines',await pg.locator('#rep .mln').count())
        await pg.tap('#rep .rb >> text=닫기'); await pg.wait_for_timeout(200); print('closed',await pg.evaluate('getComputedStyle(document.getElementById("rep")).display'))
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: srv.terminate()
