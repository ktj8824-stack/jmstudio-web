import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
APP='/tmp/jmtest'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP)
os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18188','ollama_url':'http://127.0.0.1:18188','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18765',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
m=subprocess.Popen([sys.executable,'mock.py','18188']); s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env); time.sleep(1.5)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--proxy-bypass-list=127.0.0.1;localhost','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18765/'); await pg.wait_for_function('__store.ready'); print('0 home:',await pg.inner_text('#page h1'),'| nav items',await pg.locator('#nav button').count()); await pg.screenshot(path='h0.png'); await pg.evaluate('__go("canvas")'); await pg.wait_for_timeout(300)
        print('1 load:',await pg.inner_text('#save'),'| comfy chip',await pg.get_attribute('#cComfy','class'),'| ai chip',await pg.get_attribute('#cAI','class'))
        await pg.set_input_files('#file',[IMG+'/s1.png',IMG+'/s2.png',IMG+'/c1.png'])
        await pg.wait_for_function('__S.nodes.length>=3 && __S.nodes.every(n=>n.asset)'); await pg.wait_for_timeout(1500)
        print('2 upload:',await pg.inner_text('#save'),os.listdir(APP+'/data/images').__len__(),'files on disk')
        # generate
        await pg.click('#gen'); await pg.fill('#mbox textarea','초록색 텀블러, 대리석 테이블, 로고 정면'); await pg.fill('#mbox input[type=number]','3'); await pg.click('#mbox button.pri')
        await pg.wait_for_function('__S.nodes.length>=6',timeout=30000)
        print('3 gen: nodes',await pg.evaluate('__S.nodes.length'),'groups',await pg.evaluate('JSON.stringify(__S.groups.map(g=>[g.name.slice(0,2),g.members.length]))'))
        # check on generated (selected after addFiles) with ref
        await pg.evaluate('__S.nodes[0].ref=true'); await pg.click('#menu .pri'); await pg.wait_for_timeout(200)
        await pg.fill('#pr','초록색 텀블러, 대리석 테이블, 로고 정면'); await pg.click('text=프롬프트에서 항목 만들기'); await pg.wait_for_function('__S.checks.length>=3')
        await pg.click('#run'); await pg.wait_for_function('__S.nodes.filter(n=>n.res).length>=3',timeout=30000)
        print('4 check: graded',await pg.evaluate('__S.nodes.filter(n=>n.res).length'),'sample',await pg.evaluate('JSON.stringify(__S.nodes.filter(n=>n.res)[0].res.map(r=>[r.pass,r.reason]))'))
        # edit: select one generated, paint, run
        await pg.evaluate('(()=>{const g=__S.nodes.filter(n=>n.res);__S.nodes.forEach(n=>n.sel=(n===g[0]));})()'); await pg.locator('#gap').fill('17'); await pg.wait_for_timeout(100)
        await pg.click('#menu >> text=부분 수정'); await pg.wait_for_timeout(600)
        cb=await pg.locator('#edit canvas').bounding_box()
        await pg.mouse.move(cb['x']+cb['width']*0.3,cb['y']+cb['height']*0.3); await pg.mouse.down(); await pg.mouse.move(cb['x']+cb['width']*0.6,cb['y']+cb['height']*0.6,steps=8); await pg.mouse.up()
        await pg.screenshot(path='e1.png')
        await pg.fill('#eside textarea','닫힌 뚜껑'); await pg.click('#eside >> text=수정 실행')
        await pg.wait_for_function('__S.nodes.length>=7',timeout=30000)
        print('5 edit: nodes',await pg.evaluate('__S.nodes.length'),'name',await pg.evaluate('__S.nodes[__S.nodes.length-1].name'))
        # upscale the edited (selected)
        await pg.click('#menu >> text=업스케일'); await pg.wait_for_function('__S.nodes.length>=8',timeout=30000)
        print('6 upscale: name',await pg.evaluate('__S.nodes[__S.nodes.length-1].name'))
        await pg.wait_for_timeout(1500); await pg.screenshot(path='e2.png')
        # settings dialog
        await pg.click('#setb'); await pg.wait_for_selector('#mbox h3'); await pg.screenshot(path='e3.png')
        print('7 settings: ckpts',await pg.evaluate('document.querySelectorAll("#mbox select")[0].options.length'),'ollama models',await pg.evaluate('document.querySelectorAll("#mbox select")[3].options.length'))
        await pg.keyboard.press('Escape')
        before=await pg.evaluate('JSON.stringify(__S.nodes.map(n=>[n.id,Math.round(n.x),Math.round(n.y),n.asset,!!n.res,n.ref]).sort())')
        await pg.reload(); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")'); await pg.wait_for_timeout(300)
        after=await pg.evaluate('JSON.stringify(__S.nodes.map(n=>[n.id,Math.round(n.x),Math.round(n.y),n.asset,!!n.res,n.ref]).sort())')
        ok=await pg.evaluate('Promise.all(__S.nodes.filter(n=>n.asset).map(n=>fetch(n.src).then(r=>r.ok))).then(a=>a.every(Boolean))')
        print('8 reload same:',before==after,'| images load:',ok,'| n',await pg.evaluate('__S.nodes.length'))
        # delete -> trash
        await pg.evaluate('__S.nodes.forEach((n,i)=>n.sel=i<2)'); await pg.locator('#gap').fill('18'); await pg.keyboard.press('Delete'); await pg.wait_for_timeout(1500)
        print('9 delete: images',len(os.listdir(APP+'/data/images')),'trash',len(os.listdir(APP+'/data/trash')))
        for v in ['projects','library','history','templates','models','pricing']:
            await pg.evaluate('__go("%s")'%v); await pg.wait_for_timeout(700); await pg.screenshot(path='p_%s.png'%v)
            print('page',v,'| h1:',await pg.inner_text('#page h1'),'| cards',await pg.locator('#page .card').count(),'| tiles',await pg.locator('#page .tile').count())
        await pg.evaluate('__go("templates")'); await pg.wait_for_timeout(300); await pg.locator('#page .card button.pri').first.click(); await pg.wait_for_selector('#mbox input'); await pg.click('#mbox button.pri')
        await pg.wait_for_function('__V.view==="canvas" && __store.ready'); await pg.wait_for_timeout(500)
        print('10 template project:',await pg.inner_text('#pname'),'| nodes',await pg.evaluate('__S.nodes.length'),'| checks',await pg.evaluate('__S.checks.length'),'| projects',await pg.evaluate('fetch("/api/projects").then(r=>r.json()).then(j=>j.projects.length)'))
        await pg.screenshot(path='p_canvas.png')
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally:
    s.terminate(); m.terminate()
