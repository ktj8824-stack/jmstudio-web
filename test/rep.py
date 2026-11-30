import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
APP='/tmp/jmtest2'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18189','ollama_url':'http://127.0.0.1:18189','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18766',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
m=subprocess.Popen([sys.executable,'mock.py','18189']); s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env); time.sleep(1.5)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18766/'); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")'); await pg.wait_for_timeout(300)
        await pg.set_input_files('#file',[IMG+'/s1.png',IMG+'/c1.png',IMG+'/g1.png']); await pg.wait_for_function('__S.nodes.length>=3 && __S.nodes.every(n=>n.asset)'); await pg.wait_for_timeout(800)
        await pg.evaluate('(()=>{__S.nodes[0].ref=true;__S.nodes.forEach((n,i)=>n.sel=i>0)})()'); await pg.locator('#gap').fill('17'); await pg.wait_for_timeout(150)
        await pg.click('#menu .pri'); await pg.fill('#pr','7.5등신 여성, 초록 텀블러를 든 손'); await pg.click('text=프롬프트에서 항목 만들기'); await pg.wait_for_function('__S.checks.length>=3')
        await pg.click('#run'); await pg.wait_for_function('__S.nodes.filter(n=>n.res).length>=2',timeout=30000)
        print('1 boxes',await pg.evaluate('JSON.stringify(__S.nodes.filter(n=>n.res).map(n=>n.res.map(r=>r.box?1:0)))'),'| canvas marks',await pg.locator('.node .mk').count()); await pg.screenshot(path='r0.png')
        await pg.evaluate('(()=>{const g=__S.nodes.filter(n=>n.res&&n.res.some(r=>r.box));__S.nodes.forEach(n=>n.sel=(n===g[0]));})()'); await pg.locator('#gap').fill('18'); await pg.wait_for_timeout(150)
        await pg.click('#menu >> text=검수 결과 자세히'); await pg.wait_for_timeout(500); print('2 report boxes',await pg.locator('#rep .mkb').count(),'items',await pg.locator('#rep .ritem').count()); await pg.screenshot(path='r1.png')
        bx=await pg.locator('#rep .mkb').first.bounding_box(); before=await pg.evaluate('JSON.stringify(__R.node.res.find(r=>r.box).box)')
        await pg.mouse.move(bx['x']+bx['width']/2,bx['y']+bx['height']/2); await pg.mouse.down(); await pg.mouse.move(bx['x']+bx['width']/2-80,bx['y']+bx['height']/2-60,steps=5); await pg.mouse.up()
        print('3 moved',before!=await pg.evaluate('JSON.stringify(__R.node.res.find(r=>r.box).box)'))
        # manual add + draw
        await pg.click('#rep >> text=틀린 곳 직접 추가'); await pg.fill('#mbox input','손가락이 여섯 개'); await pg.click('#mbox button.pri'); await pg.wait_for_timeout(300)
        ov=await pg.locator('#rep .rw .ov').bounding_box(); await pg.mouse.move(ov['x']+ov['width']*.1,ov['y']+ov['height']*.6); await pg.mouse.down(); await pg.mouse.move(ov['x']+ov['width']*.35,ov['y']+ov['height']*.9,steps=5); await pg.mouse.up(); await pg.wait_for_timeout(200)
        print('4 manual box',await pg.evaluate('JSON.stringify(__R.node.res[__R.node.res.length-1].box)'),'modal flag',await pg.evaluate('document.body.dataset.modal')); await pg.screenshot(path='r2.png')
        # compare
        await pg.click('#rep .rb >> text=기준과 비교'); await pg.wait_for_timeout(400); await pg.click('#rep >> text=밀어서 비교'); await pg.wait_for_timeout(300); await pg.screenshot(path='r3.png'); print('5 cmp ref', await pg.locator('#cmpRef').count())
        # size
        await pg.click('#rep .rb >> text=크기·키 재기'); await pg.wait_for_timeout(400); print('6 lines',await pg.locator('#rep .mln').count(),'goal',await pg.input_value('#goalH'))
        ln=await pg.locator('#rep .rw').nth(1).locator('.mln[data-k=chin]').bounding_box(); await pg.mouse.move(ln['x']+50,ln['y']); await pg.mouse.down(); await pg.mouse.move(ln['x']+50,ln['y']-30,steps=4); await pg.mouse.up()
        await pg.click('#rep >> text=AI로 선 자동 맞추기'); await pg.wait_for_function('__R.node.meas && Math.abs(__R.node.meas.top-0.1)<0.001',timeout=15000); await pg.wait_for_timeout(300)
        print('7 info:',(await pg.inner_text('#szinfo')).replace('\n',' | ')[:400]); await pg.screenshot(path='r4.png')
        # fix part
        await pg.click('#rep .rb >> text=틀린 곳'); await pg.wait_for_timeout(300); n0=await pg.evaluate('__S.nodes.length')
        await pg.locator('#rep >> text=이 부분만 고치기').first.click(); await pg.wait_for_timeout(900); await pg.screenshot(path='r5.png')
        print('8 edit prefill:',await pg.input_value('#eside textarea'),'| painted',await pg.evaluate('(()=>{const c=document.querySelector("#edit canvas");const d=c.getContext("2d").getImageData(0,0,c.width,c.height).data;let k=0;for(let i=3;i<d.length;i+=4)if(d[i])k++;return k>0})()'))
        await pg.click('#eside >> text=수정 실행'); await pg.wait_for_function('__S.nodes.length>%d'%n0,timeout=30000); await pg.wait_for_function('__S.nodes[__S.nodes.length-1].res',timeout=30000)
        print('9 recheck new:',await pg.evaluate('JSON.stringify([__S.nodes[__S.nodes.length-1].name,__S.nodes[__S.nodes.length-1].res.length])'))
        await pg.wait_for_timeout(1500); await pg.reload(); await pg.wait_for_function('__store.ready'); await pg.wait_for_timeout(500)
        print('10 persisted boxes',await pg.evaluate('__S.nodes.filter(n=>n.res&&n.res.some(r=>r.box)).length'),'meas',await pg.evaluate('__S.nodes.filter(n=>n.meas&&n.meas.ok).length'))
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: m.terminate(); s.terminate()
