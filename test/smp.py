# 샘플 올리기(운영자 화면) → 홈에 걸리는지. PC 서버와 웹 미리보기 둘 다.
import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright
APP='/tmp/jmsmp'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18199','ollama_url':'http://127.0.0.1:18199'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18766',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env)
w=subprocess.Popen([sys.executable,'-m','http.server','18901','--bind','127.0.0.1','-d',ROOT],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.5)
async def upload(pg,click,path):
    async with pg.expect_file_chooser() as fc: await click()
    await (await fc.value).set_files(path)
async def kv(pg): return await pg.evaluate("fetch('/api/kv?k=samples',{headers:{'X-JM':'1'}}).then(r=>r.json()).then(j=>j.value)")
async def flow(pg,url,tag,errs):
    await pg.goto(url); await pg.wait_for_function('window.__store && __store.ready')
    await pg.evaluate('__go("admin")'); await pg.wait_for_selector('.ad-slot')
    print(tag,'admin slots',await pg.locator('.ad-slot').count())
    await upload(pg,lambda:pg.click('text=+ 대표 샘플 올리기'),IMG+'/v1.webm'); await pg.wait_for_function("document.querySelectorAll('.ad-pv video').length>=1")
    await upload(pg,lambda:pg.locator('.ad-slot button:text-is("올리기")').first.click(),IMG+'/s1.png'); await pg.wait_for_function("document.querySelectorAll('.ad-pv img').length>=1")
    # 검수한 이미지 하나 만들기 (점수 2/3)
    fileb=open(IMG+'/c1.png','rb').read()
    await pg.evaluate("""async(arr)=>{const blob=new Blob([new Uint8Array(arr)],{type:'image/png'});
      const up=await fetch('/api/upload',{method:'POST',headers:{'X-JM':'1','Content-Type':'application/octet-stream'},body:blob}).then(r=>r.json());
      const res=[{text:'로고가 정확하다',must:true,pass:true,reason:'ok'},{text:'색이 같다',must:true,pass:true,reason:'ok'},{text:'빛이 왼쪽',must:false,pass:false,reason:'오른쪽'}];
      await fetch('/api/projects',{method:'POST',headers:{'X-JM':'1','Content-Type':'application/json'},body:JSON.stringify({name:'검수된 프로젝트',state:{v:1,gap:16,size:180,prompt:'',checks:[],groups:[],links:[],gseq:0,seq:2,nodes:[{id:'n1',ord:1,kind:'img',x:0,y:0,w:180,h:180,name:'A',asset:up.file,ref:false,res:res}]}})});}""",list(fileb))
    await pg.click('text=검수한 이미지에서 고르기'); await pg.wait_for_selector('.pk button'); print(tag,'pick badge',await pg.inner_text('.pk button .hm-badge')); await pg.click('.pk button')
    await pg.wait_for_function("document.querySelectorAll('.ad-pv .hm-badge').length>=1")
    await upload(pg,lambda:pg.click('text=파일 올리기 (점수 없음)'),IMG+'/g1.png'); await pg.wait_for_timeout(800)
    v=await kv(pg); print(tag,'saved: hero',len(v['hero']),v['hero'][0]['kind'],'| slots',list(v['slots']),'| gallery',[g.get('score') for g in v['gallery']])
    await pg.evaluate('__go("home")'); await pg.wait_for_selector('.hm-bg video'); await pg.wait_for_timeout(600)
    print(tag,'home: hero video',await pg.locator('.hm-bg video').count(),'| tool thumb img',await pg.locator('.hm-tool .hm-th img').count(),'| gallery',await pg.locator('.hm-gal .hm-it').count(),'badges',await pg.locator('.hm-gal .hm-badge').all_inner_texts())
    await pg.click('.hm-gal >> text=검수표 보기'); await pg.wait_for_selector('#mbox h3'); print(tag,'checksheet:',await pg.inner_text('#mbox h3'),'| 불합격 shown','불합격' in await pg.inner_text('#mbox'))
    await pg.click('#mbox >> text=닫기')
    lib=await pg.evaluate("fetch('/api/library',{headers:{'X-JM':'1'}}).then(r=>r.json()).then(j=>j.images.map(i=>i.file))")
    print(tag,'library has video',any(f.endswith('.webm') for f in lib))
    d=await pg.evaluate("f=>fetch('/api/delete',{method:'POST',headers:{'X-JM':'1','Content-Type':'application/json'},body:JSON.stringify({files:f})}).then(r=>r.json())",[v['slots']['tool:0']['file']])
    print(tag,'delete sample file moved',d.get('moved'))
    await pg.reload(); await pg.wait_for_function('window.__store && __store.ready'); await pg.wait_for_selector('.hm-bg video')
    ok=await pg.evaluate("document.querySelector('.hm-bg video').readyState>=1 || new Promise(r=>{const v=document.querySelector('.hm-bg video');v.onloadedmetadata=()=>r(true);setTimeout(()=>r(false),4000)})")
    print(tag,'after reload: video loads',ok,'| tool img loads',await pg.evaluate("Promise.all([...document.querySelectorAll('.hm-tool .hm-th img')].map(i=>i.decode().then(()=>true,()=>false))).then(a=>a.length>0&&a.every(Boolean))"))
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--proxy-bypass-list=127.0.0.1;localhost','--no-proxy-server','--autoplay-policy=no-user-gesture-required'])
        errs=[]
        for url,tag in [('http://127.0.0.1:18766/','PC'),('http://127.0.0.1:18901/','WEB')]:
            ctx=await b.new_context(viewport={'width':1440,'height':900}); pg=await ctx.new_page(); pg.on('pageerror',lambda e:errs.append(str(e)))
            await flow(pg,url,tag,errs)
            await pg.set_viewport_size({'width':390,'height':844}); await pg.evaluate('__go("home")'); await pg.wait_for_timeout(500)
            print(tag,'phone overflowX',await pg.evaluate("(()=>{const g=document.getElementById('page');return g.scrollWidth-g.clientWidth})()"))
            await pg.screenshot(path='smp_'+tag+'.png',full_page=False); await ctx.close()
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: s.kill(); w.kill()
