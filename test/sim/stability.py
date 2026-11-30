# 시뮬레이션 4: 앱 전체 안정성 (작업물이 날아가거나 멈추는 곳 찾기). 실제 앱 화면 + 가짜 ComfyUI/AI(test/mock.py)
# 사용: python3 test/sim/stability.py   (SIM_PC=다른 pc 폴더 로 고치기 전 코드와 비교)
import os as _os
ROOT=_os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
PCDIR=_os.environ.get('SIM_PC',ROOT+'/pc'); IMG=ROOT+'/test/img'; CHROME=_os.environ.get('CHROME','/usr/bin/google-chrome')
import asyncio, json, os, shutil, subprocess, sys, time, glob
from playwright.async_api import async_playwright
APP='/tmp/jmstab'; PORT='18768'; URL='http://127.0.0.1:%s/'%PORT
shutil.rmtree(APP,ignore_errors=True); shutil.copytree(PCDIR,APP); os.makedirs(APP+'/data',exist_ok=True)
json.dump({'comfy_url':'http://127.0.0.1:18388','ollama_url':'http://127.0.0.1:18388','ollama_model':'llava:13b'},open(APP+'/data/settings.json','w'))
env=dict(os.environ,JM_PORT=PORT,JM_NO_BROWSER='1',NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
mock=subprocess.Popen([sys.executable,ROOT+'/test/mock.py','18388'],cwd=ROOT+'/test',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
SRV=[None]
def start():
    SRV[0]=subprocess.Popen([sys.executable,APP+'/server.py'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1.2)
def stop():
    if SRV[0]: SRV[0].kill(); SRV[0].wait(); SRV[0]=None
start()
OUT=[]
def rep(name,ok,detail):
    OUT.append((name,ok,detail)); print(('  ok ' if ok else ' !!  ')+name+' → '+detail)
async def fresh(ctx,name):
    pg=await ctx.new_page(); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    await pg.goto(URL); await pg.wait_for_function('window.__store && __store.ready!==undefined')
    pid=await pg.evaluate("n=>fetch('/api/projects',{method:'POST',headers:{'X-JM':'1','Content-Type':'application/json'},body:JSON.stringify({name:n})}).then(r=>r.json()).then(j=>{localStorage.setItem('jm_pid',j.id);return j.id})",name)
    await pg.reload(); await pg.wait_for_function('__store.ready'); await pg.evaluate('__go("canvas")'); await pg.wait_for_function('__store.ready')
    return pg,pid
async def open_pid(ctx,pid):
    pg=await ctx.new_page(); pg.on('dialog',lambda d:asyncio.ensure_future(d.accept()))
    await pg.goto(URL); await pg.evaluate("p=>localStorage.setItem('jm_pid',p)",pid); await pg.reload(); await pg.wait_for_function('__store.ready')
    await pg.evaluate('__go("canvas")'); await pg.wait_for_function('__store.ready'); return pg
def saved(pid):
    d=json.load(open(APP+'/data/projects/%s.json'%pid)) if os.path.exists(APP+'/data/projects/%s.json'%pid) else None
    if d is None:
        for f in glob.glob(APP+'/data/**/*%s*.json'%pid,recursive=True): d=json.load(open(f))
    st=(d or {}).get('state') or {}; return st.get('nodes') or []
async def wait_saved(pg,t=8):
    t0=time.time()
    while time.time()-t0<t:
        s=await pg.evaluate("document.getElementById('save').textContent")
        if s in ('저장됨','불러옴') and await pg.evaluate('!__store.busy && __store.upLeft<=0'): return True
        await pg.wait_for_timeout(200)
    return False
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox','--no-proxy-server'])
        ctx=await b.new_context(viewport={'width':1400,'height':900}); errs=[]
        ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errs.append(str(e))))
        # 1. 두 창에서 같은 프로젝트
        A,pid=await fresh(ctx,'두창'); B=await open_pid(ctx,pid)
        await A.set_input_files('#file',[IMG+'/s1.png',IMG+'/s2.png']); await A.wait_for_function('__S.nodes.length==2 && __S.nodes.every(n=>n.asset)'); await wait_saved(A)
        await B.evaluate("__S.prompt='창B에서 고친 프롬프트';"); await B.evaluate("document.getElementById('gap').value=30;document.getElementById('gap').dispatchEvent(new Event('input'))"); await B.wait_for_timeout(2500)
        await A.wait_for_timeout(1500); n=len(saved(pid)); warn=await B.evaluate("document.getElementById('save').textContent")
        d=json.load(open(APP+'/data/projects/%s.json'%pid)); st=d.get('state') or {}
        okB=st.get('prompt')=='창B에서 고친 프롬프트' and st.get('gap')==30
        rep('1 두 창 동시 편집',n==2 and okB,'창A에서 올린 2장 중 남은 것 %d장 | 창B에서 고친 프롬프트·간격 남음 %s | 창B 표시: %s'%(n,okB,warn[:30]))
        await A.close(); await B.close()
        # 2. 바꾸고 바로 새로고침
        A,pid=await fresh(ctx,'새로고침'); await A.set_input_files('#file',[IMG+'/s1.png']); await A.wait_for_function('__S.nodes.length==1 && __S.nodes[0].asset'); await wait_saved(A)
        x0=await A.evaluate('__S.nodes[0].x'); await A.evaluate('__S.nodes[0].x+=300;__S.nodes[0].name="옮김";window.dispatchEvent(new Event("jmtest"))')
        await A.evaluate("(()=>{const e=document.getElementById('gap');e.value=17;e.dispatchEvent(new Event('input'))})()")
        await A.reload(); await A.wait_for_function('__store.ready'); await A.evaluate('__go("canvas")'); await A.wait_for_function('__store.ready')
        nm=await A.evaluate('__S.nodes[0]&&__S.nodes[0].name')
        rep('2 바꾸고 바로 새로고침',nm=='옮김','새로고침 뒤 이름: %s'%nm); await A.close()
        # 3. 올리는 중 프로그램 꺼짐 → 다시 켬
        A,pid=await fresh(ctx,'업로드중꺼짐'); stop()
        await A.set_input_files('#file',[IMG+'/s1.png',IMG+'/c1.png']); await A.wait_for_timeout(2500); start(); await A.wait_for_timeout(12000)
        n=len(saved(pid)); msg=await A.evaluate("document.getElementById('save').textContent")
        rep('3 올리는 중 프로그램 꺼짐→다시 켬',n==2,'화면의 2장 중 저장된 것 %d장 | 표시: %s'%(n,msg[:40])); await A.close()
        # 4. 만드는 중 연결 잠깐 끊김
        A,pid=await fresh(ctx,'생성중끊김')
        await A.click('#gen'); await A.fill('#mbox textarea','test'); await A.fill('#mbox input[type=number]','2')
        blk={'on':False}
        async def route(r):
            if blk['on']: await r.abort()
            else: await r.continue_()
        await A.route('**/api/job/**',route); await A.click('#mbox button.pri'); await A.wait_for_timeout(500); blk['on']=True; await A.wait_for_timeout(3500); blk['on']=False
        await A.wait_for_timeout(8000); n=await A.evaluate('__S.nodes.length'); t=await A.evaluate("document.getElementById('toast').textContent")
        rep('4 만드는 중 연결 3초 끊김',n==2,'캔버스에 들어온 이미지 %d장 | 알림: %s'%(n,t[:50])); await A.close()
        # 5. 열 수 없는 형식(BMP)
        A,pid=await fresh(ctx,'BMP'); await A.set_input_files('#file',[IMG+'/b1.bmp']); await A.wait_for_timeout(4000)
        n=len(saved(pid)); msg=await A.evaluate("document.getElementById('save').textContent"); onc=await A.evaluate('__S.nodes.length')
        rep('5 BMP 그림 올리기',n==1,'캔버스 %d장, 저장 %d장 | 표시: %s'%(onc,n,msg[:40])); await A.close()
        # 6. 아주 큰 이미지(7000×7000)
        A,pid=await fresh(ctx,'큰이미지'); t0=time.time(); await A.set_input_files('#file',[IMG+'/big.png'])
        ok=await wait_saved(A,30); n=len(saved(pid))
        rep('6 아주 큰 이미지',ok and n==1,'저장 %d장, %.1f초'%(n,time.time()-t0)); await A.close()
        # 7. 프로젝트 파일 손상 (저장 도중 PC가 꺼지는 경우 등)
        A,pid=await fresh(ctx,'손상'); await A.set_input_files('#file',[IMG+'/s1.png']); await A.wait_for_function('__S.nodes.length==1 && __S.nodes[0].asset'); await wait_saved(A)
        await A.evaluate("(()=>{const e=document.getElementById('gap');e.value=19;e.dispatchEvent(new Event('input'))})()"); await A.wait_for_timeout(2000); await A.close()
        open(APP+'/data/projects/%s.json'%pid,'w').write('{"name":"손상", "state": {"nodes": [')
        lst=await (await ctx.new_page()).evaluate("u=>fetch(u+'api/projects',{headers:{'X-JM':'1'}}).then(r=>r.json())",URL) if False else None
        A=await ctx.new_page(); await A.goto(URL); await A.wait_for_function('window.__store')
        ids=await A.evaluate("fetch('/api/projects',{headers:{'X-JM':'1'}}).then(r=>r.json()).then(j=>j.projects.map(p=>p.id))")
        A2=await open_pid(ctx,pid); n=await A2.evaluate('__S.nodes.length'); same=await A2.evaluate('__store.pid')==pid
        rep('7 프로젝트 파일 손상',pid in ids and n==1 and same,'목록에 있음 %s | 그 프로젝트가 열림 %s | 이미지 %d장'%(pid in ids,same,n)); await A.close(); await A2.close()
        # 8. 만드는 중 프로그램 재시작
        A,pid=await fresh(ctx,'생성중재시작'); await A.click('#gen'); await A.fill('#mbox textarea','test'); await A.click('#mbox button.pri'); await A.wait_for_timeout(700)
        stop(); start(); await A.wait_for_timeout(5000); t=await A.evaluate("document.getElementById('toast').textContent"); jb=await A.evaluate("document.getElementById('jobs').textContent")
        rep('8 만드는 중 프로그램 재시작',('다시' in t or '잃' in t) and not jb,'알림: %s | 작업 표시: %s'%(t[:60],jb or '없음')); await A.close()
        print('화면 오류',errs); await b.close()
    good=sum(1 for o in OUT if o[1]); print('\n안정성 %d / %d'%(good,len(OUT)))
try: asyncio.run(main())
finally:
    stop(); mock.kill()
