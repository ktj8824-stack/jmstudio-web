# 고친 부분만 원본에 붙이기 시험:
# 1) 손으로: 원본 + 다른 곳에서 고친 그림(크기 70%로 줄고, 전체가 살짝 다시 그려지고, 칠할 곳 밖 글자 자리도 바뀜) → 칠한 곳만 붙었는지, 크기·나머지는 원본 그대로인지
# 2) 부분 수정 흐름(editJob) 결과도 원본 크기로 되붙는지
import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
PCDIR=ROOT+'/pc'; IMG=ROOT+'/test/img/s1.png'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
_os.chdir(ROOT+'/test')
import asyncio, json, os, shutil, subprocess, sys, time, threading, io, urllib.request
sys.path.insert(0,ROOT+'/test'); import mock
from http.server import ThreadingHTTPServer
from PIL import Image, ImageDraw, ImageChops, ImageStat
from playwright.async_api import async_playwright
ms=ThreadingHTTPServer(('127.0.0.1',18490),mock.C); threading.Thread(target=ms.serve_forever,daemon=True).start()
APP='/tmp/jmpaste'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18490','ollama_url':'http://127.0.0.1:18490','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18771',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.5)
# 고친 그림 만들기: 원본(1500x900)을 70%로 줄이고, 전체 밝기를 살짝 바꾸고(다시 그린 효과), 가운데(고친 곳)에 초록 원, 왼쪽 위(고친 곳 밖)에 검은 네모(글자가 바뀐 효과)
o=Image.open(IMG).convert('RGB'); W,H=o.size
e=o.resize((int(W*.7),int(H*.7))).point(lambda v:min(255,int(v*1.06)+3)); d=ImageDraw.Draw(e); w,h=e.size
d.ellipse((w*.45,h*.45,w*.55,h*.6),fill=(0,220,0)); d.rectangle((w*.05,h*.05,w*.2,h*.12),fill=(0,0,0))
EDIT='/tmp/jmpaste_edited.png'; e.save(EDIT)
def get(f): return Image.open(io.BytesIO(urllib.request.urlopen('http://127.0.0.1:18771/img/'+f).read())).convert('RGB')
def mdiff(a,b,box): return sum(ImageStat.Stat(ImageChops.difference(a.crop(box),b.crop(box))).mean)/3
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://127.0.0.1:18771/'); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")')
        await pg.set_input_files('#file',[IMG]); await pg.wait_for_function('__S.nodes.length==1 && __S.nodes[0].asset')
        await pg.set_input_files('#file',[EDIT]); await pg.wait_for_function('__S.nodes.length==2 && __S.nodes[1].asset')
        await pg.evaluate('__S.nodes.forEach(x=>x.sel=true);__go("canvas")'); await pg.wait_for_timeout(300)
        await pg.click('#menu >> text=고친 부분만 원본에 붙이기'); await pg.wait_for_selector('#edit canvas'); await pg.wait_for_timeout(500)
        cb=await pg.locator('#edit canvas').bounding_box()
        for yy in (0.48,0.52,0.56):
            await pg.mouse.move(cb['x']+cb['width']*0.46,cb['y']+cb['height']*yy); await pg.mouse.down(); await pg.mouse.move(cb['x']+cb['width']*0.54,cb['y']+cb['height']*yy,steps=6); await pg.mouse.up()
        await pg.click('#eside button:text-is("붙이기")'); await pg.wait_for_function('__S.nodes.length==3 && __S.nodes[2].asset',timeout=30000)
        info=await pg.evaluate('({f:__S.nodes[2].asset,parent:__S.nodes[2].parent==__S.nodes[0].id,name:__S.nodes[2].name})')
        r=get(info['f']); toast=await pg.inner_text('#toast')
        out_far=mdiff(r,o,(0,0,int(W*.3),int(H*.3)))          # 고친 곳 밖(글자 바뀐 자리 포함) → 원본과 같아야
        green=r.getpixel((int(W*.5),int(H*.53)))               # 고친 곳 → 초록이어야
        print('1 손으로 붙이기: 크기',r.size,'원본',(W,H),'| 고친 곳 밖 차이',round(out_far,2),'| 고친 곳 색',green,'| 부모',info['parent'],info['name'])
        print('  알림:',toast[:80])
        ok1=r.size==(W,H) and out_far<1.0 and green[1]>180 and green[0]<80 and info['parent']
        if not ok1: errs.append('손으로 붙이기 기대와 다름')
        # 2) 부분 수정 흐름: 결과가 원본 크기이고, 칠한 곳 밖은 원본과 같은가
        await pg.evaluate('__S.nodes.forEach((x,i)=>x.sel=i==0);__go("canvas")'); await pg.wait_for_timeout(300)
        await pg.click('#menu >> text=부분 수정'); await pg.wait_for_selector('#edit canvas'); await pg.wait_for_timeout(500)
        cb=await pg.locator('#edit canvas').bounding_box()
        await pg.mouse.move(cb['x']+cb['width']*0.55,cb['y']+cb['height']*0.62); await pg.mouse.down(); await pg.mouse.move(cb['x']+cb['width']*0.66,cb['y']+cb['height']*0.7,steps=8); await pg.mouse.up()
        await pg.fill('#eside textarea','bare skin'); await pg.click('#eside >> text=수정 실행')
        await pg.wait_for_function('__S.nodes.length>=5 && __S.nodes.slice(3).every(n=>n.asset)',timeout=30000)
        fs=await pg.evaluate('__S.nodes.slice(3).map(n=>n.asset)')
        res=[(get(f).size, round(mdiff(get(f),o,(0,0,int(W*.3),int(H*.3))),2)) for f in fs]
        print('2 부분 수정 결과:',res)
        if not all(sz==(W,H) and df<1.0 for sz,df in res): errs.append('부분 수정 결과가 원본 크기·원본 그대로가 아님')
        await pg.screenshot(path='pa1.png')
        print('errors',errs); await b.close()
try: asyncio.run(main())
finally: s.kill(); ms.shutdown()
