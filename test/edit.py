# 부분 수정 흐름 시험: 칠하기 → (한국어 지시 → 영어로) → 주변만 잘라 크게 다시 그림 → 후보 2장 → "고친 자리 확인" 포함 재검수 → 더 나은 것 고르기
import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=_os.environ.get('EDIT_IMG',ROOT+'/test/img/s1.png'); CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time, threading
sys.path.insert(0,ROOT+'/test'); import mock
from http.server import ThreadingHTTPServer
from playwright.async_api import async_playwright
ms=ThreadingHTTPServer(('127.0.0.1',18488),mock.C); threading.Thread(target=ms.serve_forever,daemon=True).start()
APP='/tmp/jmedit'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18488','ollama_url':'http://127.0.0.1:18488','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18769',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.5)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18769/'); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")')
        await pg.set_input_files('#file',[IMG]); await pg.wait_for_function('__S.nodes.length==1 && __S.nodes[0].asset')
        # 검수 결과가 있는 상태(허리 쪽 불합격)를 만든다
        await pg.evaluate("""(()=>{const n=__S.nodes[0];__S.prompt='AREAFAIL woman in kitchen holding green smoothie';
          n.res=[{text:'손에 초록 스무디를 들고 있다',must:true,pass:true,reason:'ok',box:null},{text:'배와 허리가 자연스럽다',must:true,pass:false,reason:'허리에 이상한 조각',fix:'',box:{x:.55,y:.6,w:.12,h:.1}}];n.sel=true})()""")
        await pg.click('#stage',position={'x':5,'y':5}); await pg.keyboard.press('Control+a'); await pg.wait_for_timeout(300)
        await pg.click('#menu >> text=부분 수정'); await pg.wait_for_selector('#edit canvas'); await pg.wait_for_timeout(500)
        cb=await pg.locator('#edit canvas').bounding_box()
        await pg.mouse.move(cb['x']+cb['width']*0.55,cb['y']+cb['height']*0.62); await pg.mouse.down(); await pg.mouse.move(cb['x']+cb['width']*0.66,cb['y']+cb['height']*0.7,steps=8); await pg.mouse.up()
        await pg.fill('#eside textarea','맨살의 배, 레깅스 허리 밴드'); await pg.click('#eside >> text=수정 실행')
        await pg.wait_for_function('__S.nodes.length>=3',timeout=30000)
        t0=time.time()
        while time.time()-t0<25:
            await pg.wait_for_timeout(400)
            if await pg.evaluate('!__S.running && __S.nodes.slice(1).every(n=>n.res)'): break
        await pg.wait_for_timeout(800)
        wf=[v['wf'] for v in mock.JOBS.values() if any(x['class_type']=='LoadImageMask' for x in v['wf'].values())][-1]
        kinds={v['class_type'] for v in wf.values()}; pos=[v['inputs']['text'] for k,v in wf.items() if k=='2'][0]; neg=[v['inputs']['text'] for k,v in wf.items() if k=='3'][0]
        crop=[v['inputs'] for v in wf.values() if v['class_type']=='ImageCrop']
        rep=await pg.evaluate("__S.nodes.slice(1).map(n=>({name:n.name,area:n.area,sel:!!n.sel,res:(n.res||[]).map(r=>[r.text.slice(0,14),r.pass,r.auto||''])}))")
        toast=await pg.inner_text('#toast')
        print('1 번역:',[l for l in mock.LOG if isinstance(l,str) and l.startswith('translate:')][-1:])
        print('2 그림 엔진에 간 지시문:',pos[:90])
        print('3 새로 생기면 안 되는 것(떠 있는 물건·몸에 박힌 물건) 금지:','floating object' in neg and 'stuck in body' in neg)
        print('4 주변만 잘라 크게:',bool(crop),crop[:1],'| 후보 수:',[v['inputs']['amount'] for v in wf.values() if v['class_type']=='RepeatLatentBatch'],'| 가장자리 흐림:', 'ImageBlur' in kinds)
        print('5 후보:',json.dumps(rep,ensure_ascii=False))
        print('6 알림:',toast[:120])
        ok=bool(crop) and 'RepeatLatentBatch' in kinds and not any('가'<=c<='힣' for c in pos) and len(rep)==2 and all(any(x[2]=='area' for x in r['res']) and any(x[2]=='base' for x in r['res']) for r in rep) and sum(r['sel'] for r in rep)==1
        sel=[r for r in rep if r['sel']][0]; other=[r for r in rep if not r['sel']][0]
        okpick=sum(1 for x in sel['res'] if x[1])>=sum(1 for x in other['res'] if x[1])
        print('7 더 나은 쪽을 골랐나:',okpick)
        if not (ok and okpick): errs.append('부분 수정 흐름 기대와 다름')
        await pg.screenshot(path='ed1.png')
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: s.kill(); ms.shutdown()
