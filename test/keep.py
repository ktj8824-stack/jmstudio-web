# 고친 자리 밖 글자 확인 시험: 부분 수정 뒤 재검수에서 원본과 수정본의 글자를 읽어 비교한다.
# same=그대로(고친 자리 안 글자만 바뀜 → 합격이어야), gone=고친 자리 밖 "9 P4"가 "9 P6"으로(불합격+위치), flaky=AI가 한 번 잘못 읽음(다시 읽어 합격이어야)
import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=_os.environ.get('EDIT_IMG',ROOT+'/test/img/s1.png'); CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time, threading
sys.path.insert(0,ROOT+'/test'); import mock
from http.server import ThreadingHTTPServer
from playwright.async_api import async_playwright
ms=ThreadingHTTPServer(('127.0.0.1',18489),mock.C); threading.Thread(target=ms.serve_forever,daemon=True).start()
APP='/tmp/jmkeep'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18489','ollama_url':'http://127.0.0.1:18489','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18770',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.5)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18770/'); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")')
        await pg.set_input_files('#file',[IMG]); await pg.wait_for_function('__S.nodes.length==1 && __S.nodes[0].asset')
        for mode in ['same','gone','flaky']:
            mock.TXT['mode']=mode; mock.TXT['reads']=[]; before=await pg.evaluate('__S.nodes.length')
            await pg.evaluate("""(()=>{const n=__S.nodes[0];__S.prompt='AREAFAIL woman in kitchen holding green smoothie';
              n.res=[{text:'손에 초록 스무디를 들고 있다',must:true,pass:true,reason:'ok',box:null},{text:'배와 허리가 자연스럽다',must:true,pass:false,reason:'허리에 이상한 조각',fix:'',box:{x:.55,y:.6,w:.12,h:.1}}];
              __S.nodes.forEach(x=>x.sel=false);n.sel=true})()""")
            await pg.evaluate('__S.nodes.forEach((x,i)=>x.sel=i==0);__go("canvas")'); await pg.wait_for_timeout(300)
            await pg.click('#menu >> text=부분 수정')
            await pg.wait_for_selector('#edit canvas'); await pg.wait_for_timeout(500)
            cb=await pg.locator('#edit canvas').bounding_box()
            await pg.mouse.move(cb['x']+cb['width']*0.55,cb['y']+cb['height']*0.62); await pg.mouse.down(); await pg.mouse.move(cb['x']+cb['width']*0.66,cb['y']+cb['height']*0.7,steps=8); await pg.mouse.up()
            await pg.fill('#eside textarea','맨살의 배, 레깅스 허리 밴드'); await pg.click('#eside >> text=수정 실행')
            await pg.wait_for_function('__S.nodes.length>=%d'%(before+2),timeout=30000)
            t0=time.time()
            while time.time()-t0<30:
                await pg.wait_for_timeout(400)
                if await pg.evaluate('!__S.running && __S.nodes.slice(%d).every(n=>n.res)'%before): break
            await pg.wait_for_timeout(600)
            rep=await pg.evaluate("__S.nodes.slice(%d).map(n=>{const k=(n.res||[]).filter(r=>r.auto==='keep')[0];return{parent:n.parent==__S.nodes[0].id,rect:!!n.rect,keep:k?{pass:k.pass,unk:!!k.unk,reason:k.reason,box:!!k.box}:null}})"%before)
            print('==',mode,'글자 읽기',len(mock.TXT['reads']),'번'); [print('  ',json.dumps(r,ensure_ascii=False)[:230]) for r in rep]
            good=all(r['parent'] and r['rect'] and r['keep'] for r in rep) and not any('허리 글자' in (r['keep'] or {}).get('reason','') for r in rep)
            if mode in('same','flaky'): good=good and all(r['keep']['pass'] for r in rep)
            if mode=='gone': good=good and all((not r['keep']['pass']) and (not r['keep']['unk']) and '9 P4' in r['keep']['reason'] and r['keep']['box'] for r in rep)
            if mode=='flaky': good=good and len(mock.TXT['reads'])>2
            if not good: errs.append(mode+' 기대와 다름')
        # 저장 후 다시 불러와도 부모·자리 정보가 남는지
        snap=await pg.evaluate("JSON.stringify(__S.nodes.slice(1).map(n=>[!!n.parent,!!n.rect]))"); print('저장용 정보:',snap)
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: s.kill(); ms.shutdown()
