import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
APP='/tmp/jmtest3'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18190','ollama_url':'http://127.0.0.1:18190','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18767',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
m=subprocess.Popen([sys.executable,'mock.py','18190']); s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env); time.sleep(1.5)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18767/'); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")'); await pg.wait_for_timeout(300)
        await pg.click('#gen'); await pg.fill('#mbox textarea','AUTOPASS 초록색 텀블러를 든 손'); await pg.fill('#mbox input[type=number]','2'); await pg.check('#autoOn'); await pg.fill('#autoMax','4'); await pg.click('#mbox button.pri')
        await pg.wait_for_timeout(2500); print('running msg:',await pg.inner_text('#autoT')); await pg.screenshot(path='a0.png')
        await pg.wait_for_function('!__A.running',timeout=120000); await pg.wait_for_timeout(500)
        print('made',await pg.evaluate('JSON.stringify(__S.nodes.map(n=>[n.name,n.res?n.res.filter(r=>r.pass).length+"/"+n.res.length:null,n.sel]))'))
        print('group',await pg.evaluate('JSON.stringify(__S.groups.map(g=>[g.name,g.members.length]))'),'| toast:',await pg.inner_text('#toast')); await pg.screenshot(path='a1.png')
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: m.terminate(); s.terminate()
