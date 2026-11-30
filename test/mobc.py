import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, subprocess, sys, time
from playwright.async_api import async_playwright
srv=subprocess.Popen([sys.executable,'-m','http.server','18902','--bind','127.0.0.1','-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        ctx=await b.new_context(viewport={'width':390,'height':780},has_touch=True,is_mobile=True,device_scale_factor=2); pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18902/'); await pg.wait_for_function('window.__store && __store.ready')
        await pg.tap('#mtabs >> text=프로젝트'); await pg.wait_for_timeout(400); await pg.locator('#page .card.click').first.tap(); await pg.wait_for_function('__V.view==="list" && __store.ready')
        await pg.tap('#chatFab'); await pg.wait_for_timeout(400); await pg.fill('#chat textarea','쇼츠 콘티 짜 줘'); await pg.tap('#chat .ci button'); await pg.wait_for_function('__C.msgs.length>=2 && !__C.busy'); await pg.wait_for_timeout(400)
        await pg.screenshot(path='pc0.png'); print('scenes',await pg.evaluate('__S.nodes.filter(n=>n.kind=="txt").length'),'| overflowX',await pg.evaluate('document.documentElement.scrollWidth>window.innerWidth+1'))
        await pg.tap('#chat .ca button.pri'); await pg.wait_for_timeout(400); print('gen on web:',await pg.inner_text('#chat .ca:last-of-type .cs'))
        await pg.tap('#chat .ch >> text=닫기'); await pg.wait_for_timeout(300); print('list scene cards',await pg.locator('#page >> text=이 장면 만들기').count()); await pg.screenshot(path='pc1.png')
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: srv.terminate()
