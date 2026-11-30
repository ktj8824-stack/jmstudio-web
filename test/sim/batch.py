# 시뮬레이션 2: 여러 장 검수 도중 AI가 한 장에서 이상하게 답하면 앱이 어떻게 되나 (실제 앱 화면 + 가상 AI)
import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
PCDIR=_os.environ.get('SIM_PC',ROOT+'/pc');  # 고치기 전 코드와 비교할 때 SIM_PC로 다른 pc 폴더를 지정
IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
import asyncio, json, os, re, shutil, subprocess, sys, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.async_api import async_playwright
RESULT=[]
MODE={'bad':None,'calls':0,'slow':0,'stuck':None}
class AI(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def j(self,o,code=200):
        b=json.dumps(o).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path=='/api/tags': return self.j({'models':[{'name':'sim-vision'}]})
        if self.path.startswith('/object_info/'): return self.j({},404)
        self.j({},404)
    def do_POST(self):
        raw=self.rfile.read(int(self.headers.get('Content-Length') or 0)); d=json.loads(raw); q=d['messages'][0]['content']
        MODE['calls']+=1; k=MODE['calls']
        if MODE['slow']: time.sleep(MODE['slow'])
        if '검사 항목:' in q:
            m=len(re.findall(r'^\d+\. ',q.split('검사 항목:')[1],re.M))
            last=(d['messages'][0].get('images') or [''])[-1]
            if MODE['bad']=='stuck':
                if k==2: MODE['stuck']=last
                if last==MODE['stuck']: return self.j({'message':{'content':'이미지를 판단할 수 없습니다.'}})
            elif MODE['bad'] and k==2:
                if MODE['bad']=='broken': return self.j({'message':{'content':'{"items":[{"n":1,"pass":tr'}})
                if MODE['bad']=='http500': return self.j({'error':'model crashed'},500)
                if MODE['bad']=='text': return self.j({'message':{'content':'죄송하지만 이미지를 판단할 수 없습니다.'}})
            return self.j({'message':{'content':json.dumps({'items':[{'n':i+1,'pass':i!=1,'reason':'판정','box':None if i!=1 else [100,200,300,400]} for i in range(m)]})}})
        self.j({'message':{'content':'{}'}})
srv=ThreadingHTTPServer(('127.0.0.1',18288),AI); threading.Thread(target=srv.serve_forever,daemon=True).start()
APP='/tmp/jmsim'; shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18299','ollama_url':'http://127.0.0.1:18288','ollama_model':'sim-vision'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT='18767',JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
s=subprocess.Popen([sys.executable,APP+'/server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.5)
async def case(b,bad):
    MODE.update(bad=bad,calls=0,stuck=None)
    pg=await b.new_page(viewport={'width':1500,'height':900}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto('http://127.0.0.1:18767/'); await pg.wait_for_function('__store.ready')
    await pg.evaluate("fetch('/api/projects',{method:'POST',headers:{'X-JM':'1','Content-Type':'application/json'},body:JSON.stringify({name:'sim'})}).then(r=>r.json()).then(j=>localStorage.setItem('jm_pid',j.id))")
    await pg.reload(); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")')
    await pg.set_input_files('#file',[IMG+'/s1.png',IMG+'/s2.png',IMG+'/c1.png',IMG+'/g1.png']); await pg.wait_for_function('__S.nodes.length==4 && __S.nodes.every(n=>n.asset)')
    await pg.evaluate("__S.checks=[{text:'로고가 정확하다',must:true},{text:'손가락이 다섯 개다',must:true},{text:'배경이 대리석이다',must:false}]")
    await pg.click('#stage' if await pg.locator('#stage').count() else 'body',position={'x':700,'y':450}); await pg.keyboard.press('Control+a')
    await pg.click('#menu .pri'); await pg.wait_for_timeout(300); await pg.click('#run')
    t0=time.time()
    while time.time()-t0<20:
        await pg.wait_for_timeout(300)
        if not await pg.evaluate('__S.running'): break
    done=await pg.evaluate('__S.nodes.filter(n=>n.res).length'); msg=await pg.evaluate('__S.msg||__S.progress')
    print('%-8s 4장 중 검수 끝난 것 %d장 | AI 호출 %d번 | 화면 메시지: %s | 오류 %s'%(bad or '정상',done,MODE['calls'],msg[:90],errs))
    RESULT.append((bad,done))
    await pg.close()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        for bad in [None,'broken','http500','text','stuck']: await case(b,bad)
        await b.close()
try: asyncio.run(main())
finally: s.kill(); srv.shutdown()
