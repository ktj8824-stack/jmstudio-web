import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
APP='/tmp/jmtest4'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18191','ollama_url':'http://127.0.0.1:18191','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18768',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
m=subprocess.Popen([sys.executable,'mock.py','18191']); s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env); time.sleep(1.5)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18768/'); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")'); await pg.wait_for_timeout(300)
        await pg.click('#chatFab'); await pg.wait_for_timeout(500)
        await pg.fill('#chat textarea','텀블러 쇼츠 콘티 짜 줘'); await pg.keyboard.press('Enter'); await pg.wait_for_function('__C.msgs.length>=2 && !__C.busy'); await pg.wait_for_timeout(400)
        print('1 scenes', await pg.evaluate('JSON.stringify(__S.nodes.filter(n=>n.kind=="txt").map(n=>n.text.slice(0,30)))'), '| cards', await pg.locator('#chat .ca').count()); await pg.screenshot(path='c0.png')
        await pg.click('#chat .ca button.pri'); await pg.wait_for_function('__S.nodes.filter(n=>n.kind!="txt").length>=2',timeout=30000); await pg.wait_for_timeout(500)
        print('2 gen', await pg.evaluate('__S.nodes.filter(n=>n.kind!="txt").length'), '| state', await pg.inner_text('#chat .ca:last-of-type .cs'))
        await pg.fill('#chat textarea','이거 검수해 줘'); await pg.click('#chat .ci button'); await pg.wait_for_function('__C.msgs.length>=4 && !__C.busy'); await pg.wait_for_timeout(300)
        print('3 checks', await pg.evaluate('__S.checks.length')); await pg.locator('#chat .ca button.pri').last.click(); await pg.wait_for_function('__S.nodes.filter(n=>n.res).length>=2',timeout=30000)
        await pg.fill('#chat textarea','상황 알려 줘'); await pg.keyboard.press('Enter'); await pg.wait_for_function('__C.msgs.length>=6 && !__C.busy'); await pg.wait_for_timeout(300)
        print('4 reply:', await pg.evaluate('__C.msgs[5].text'), '| selected', await pg.evaluate('__S.nodes.filter(n=>n.sel).length')); await pg.screenshot(path='c1.png')
        await pg.click('#chat .ch >> text=닫기'); await pg.evaluate('(()=>{__S.nodes.forEach(n=>n.sel=false);__S.nodes.filter(n=>n.kind=="txt")[1].sel=true})()'); await pg.locator('#gap').fill('19'); await pg.wait_for_timeout(200)
        await pg.click('#menu >> text=합격할 때까지 자동으로'); await pg.wait_for_timeout(600); print('5 scene prompt:', await pg.input_value('#mbox textarea'), '| auto', await pg.is_checked('#autoOn'))
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: m.terminate(); s.terminate()
