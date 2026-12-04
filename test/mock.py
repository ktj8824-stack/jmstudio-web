import json, io, re, sys, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image, ImageDraw
UP={}; JOBS={}; LOG=[]
def png(im):
    b=io.BytesIO(); im.save(b,'PNG'); return b.getvalue()
class C(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def j(self,o,code=200):
        b=json.dumps(o).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p=self.path
        if p.startswith('/object_info/'):
            n=p.split('/')[-1]; f={'CheckpointLoaderSimple':('ckpt_name',['sdxl_base.safetensors','real.safetensors']),'UpscaleModelLoader':('model_name',['4x-UltraSharp.pth'])}.get(n)
            return self.j({n:{'input':{'required':{f[0]:[f[1]]}}}}) if f else self.j({},404)
        if p.startswith('/history/'):
            pid=p.split('/')[-1]; jb=JOBS[pid]; jb['polls']+=1
            if jb['polls']<2: return self.j({})
            return self.j({pid:{'status':{'completed':True,'status_str':'success'},'outputs':{'9':{'images':[{'filename':'%s_%d.png'%(pid,i),'subfolder':'JM','type':'output'} for i in range(jb['n'])]}}}})
        if p.startswith('/view'):
            fn=re.search(r'filename=([^&]+)',p).group(1); pid=fn.rsplit('_',1)[0]; jb=JOBS[pid]; wf=jb['wf']; kinds=[v['class_type'] for v in wf.values()]
            if 'LoadImageMask' in kinds:
                img=[v for v in wf.values() if v['class_type']=='LoadImage'][0]['inputs']['image']; msk=[v for v in wf.values() if v['class_type']=='LoadImageMask'][0]['inputs']['image']
                a=Image.open(io.BytesIO(UP[img])).convert('RGB'); m=Image.open(io.BytesIO(UP[msk])).convert('L').resize(a.size)
                out=Image.composite(Image.new('RGB',a.size,(40,90,255)),a,m)
            elif 'LoadImage' in kinds:
                img=[v for v in wf.values() if v['class_type']=='LoadImage'][0]['inputs']['image']; a=Image.open(io.BytesIO(UP[img])).convert('RGB'); out=a.resize((a.width*2,a.height*2))
            else:
                e=[v for v in wf.values() if v['class_type']=='EmptyLatentImage'][0]['inputs']; out=Image.new('RGB',(e['width'],e['height']),(200,120,60)); ImageDraw.Draw(out).ellipse((80,80,e['width']-80,e['height']-80),fill=(250,250,240))
            b=png(out); self.send_response(200); self.send_header('Content-Type','image/png'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b); return
        if p=='/api/tags': return self.j({'models':[{'name':'llava:13b'},{'name':'llama3.2-vision'}]})
        self.j({},404)
    def do_POST(self):
        n=int(self.headers.get('Content-Length') or 0); raw=self.rfile.read(n); p=self.path
        if p=='/upload/image':
            bd=self.headers['Content-Type'].split('boundary=')[1].encode(); part=raw.split(b'--'+bd)[1]; head,body=part.split(b'\r\n\r\n',1); name=re.search(rb'filename="([^"]+)"',head).group(1).decode(); UP[name]=body[:-2]
            return self.j({'name':name,'subfolder':'','type':'input'})
        if p=='/prompt':
            wf=json.loads(raw)['prompt']; pid=uuid.uuid4().hex[:10]; n=1
            bad=check_wf(wf)
            if bad: return self.j({'error':{'type':'prompt_outputs_failed_validation','message':'; '.join(bad)},'node_errors':{}},400)
            for v in wf.values():
                if v['class_type']=='EmptyLatentImage': n=v['inputs']['batch_size']
                if v['class_type'] in ('RepeatLatentBatch',): n=v['inputs']['amount']
            JOBS[pid]={'wf':wf,'polls':0,'n':n}; LOG.append(sorted(v['class_type'] for v in wf.values())); return self.j({'prompt_id':pid})
        if p=='/api/chat':
            d=json.loads(raw); m=d['messages'][0]; q=m['content']; imgs=len(m.get('images',[]))
            if m.get('role')!='system' and ('열린 질문' in q or '질문에 하나씩' in q or '관찰 기록' in q or '발견된 문제' in q): return self.j({'error':'모의 AI는 2단계 검수를 모른다 (예전 방식으로 돌아가는지 시험)'},500)
            if m.get('role')=='system':
                u=d['messages'][-1]['content']; LOG.append('chat:'+u[:60].replace('\n',' '))
                if '콘티' in u.split('[사용자 말]')[-1]: c={'say':'콘티 2장면을 만들었습니다.','actions':[{'type':'scenes','scenes':[{'title':'등장','desc':'테이블 위 텀블러','prompt':'green tumbler on marble table'},{'title':'손','desc':'손에 든 텀블러','prompt':'hand holding green tumbler'}]},{'type':'gen','prompt':'green tumbler on marble table','count':2,'size':'832x1216','auto':False}]}
                elif '검수' in u.split('[사용자 말]')[-1]: c={'say':'항목을 정하고 검수를 준비했습니다.','actions':[{'type':'checks','items':[{'text':'초록색 텀블러다','must':True},{'text':'대리석 테이블 위다','must':False}]},{'type':'check','images':'all'}]}
                else: c={'say':'이미지 %d장이 보입니다.'%u.count(' | '),'actions':[{'type':'select','which':'all'}]}
                return self.j({'message':{'content':json.dumps(c,ensure_ascii=False)}})
            if '보이는 그대로 빠짐없이 옮겨 적어라' in q:
                c={'texts':read_texts(m.get('images',[]))}
            elif 'inpainting' in q:
                LOG.append('translate:'+q.split('지시:')[-1].strip()[:40]); c={'prompt':'bare skin of the belly, waistband of green leggings'}
            elif '검사 항목으로 나눠라' in q: c={'items':[{'text':'초록색 텀블러다','must':True},{'text':'로고가 정면이다','must':True},{'text':'대리석 테이블 위다','must':False}]}
            elif '머리 꼭대기' in q: c={'top':100,'chin':230,'bottom':930}
            elif 'AREAFAIL' in q and '고친 자리(' in q:
                items=re.findall(r'^(\d+)\. (.*)$',q.split('검사 항목:')[1],re.M); JC[0]+=1
                c={'items':[{'n':int(n),'pass':not (t.startswith('고친 자리(') and JC[0]%2==1),'reason':'고친 자리에 작은 잔이 새로 생김' if (t.startswith('고친 자리(') and JC[0]%2==1) else '괜찮음','box':[420,560,520,640] if (t.startswith('고친 자리(') and JC[0]%2==1) else None,'fix':'bare skin, no objects'} for n,t in items]}
            elif 'AUTOPASS' in q:
                JC[0]+=1; k=len(re.findall(r'^\d+\. ',q.split('검사 항목:')[1],re.M)); ok=JC[0]>=5
                c={'items':[{'n':i+1,'pass':ok or i>0,'reason':'자동 시험 판정','box':None if (ok or i>0) else ([300,300,600,600] if JC[0]%2 else None)} for i in range(k)]}
            else:
                k=len(re.findall(r'^\d+\. ',q.split('검사 항목:')[1],re.M)); c={'items':[{'n':i+1,'pass':(i+imgs)%2==0,'reason':'모의 판정 %d (이미지 %d장)'%(i+1,imgs),'box':None if (i+imgs)%2==0 else [500,400,800,700]} for i in range(k)]}
            return self.j({'message':{'role':'assistant','content':json.dumps(c,ensure_ascii=False)}})
        self.j({},404)
JC=[0]
# 글자 읽기 모의: 수정 엔진 결과(파란 칠)가 있으면 "수정본"으로 본다. TXT['mode']: same=같음, gone=고친 자리 밖 "P4" 하나가 바뀜, flaky=수정본 첫 읽기만 하나 빠뜨림
TXT={'mode':'same','reads':[]}
def read_texts(imgs):
    import base64
    im=Image.open(io.BytesIO(base64.b64decode(imgs[0]))).convert('RGB').resize((100,100))
    edited=sum(1 for px in im.getdata() if px[2]>200 and px[0]<90 and px[1]<140)>3
    base=[{'t':'1 P4','box':[100,250,160,270]},{'t':'9 P4','box':[200,250,260,270]},{'t':'합계 81','box':[700,700,800,730]},{'t':'허리 글자','box':[580,585,620,607]}]
    k=sum(1 for r in TXT['reads'] if r==edited); TXT['reads'].append(edited)
    if not edited: return base
    out=[dict(x) for x in base]; out[3]['t']='바뀐 글자'
    if TXT['mode']=='gone': out[1]['t']='9 P6'
    if TXT['mode']=='flaky' and k==0: out.pop(1)
    return out
# 실제 ComfyUI 기본 노드의 필수 입력 (이름이나 입력이 틀리면 진짜 ComfyUI처럼 거절)
NODES={'CheckpointLoaderSimple':['ckpt_name'],'CLIPTextEncode':['text','clip'],'EmptyLatentImage':['width','height','batch_size'],'KSampler':['seed','steps','cfg','sampler_name','scheduler','denoise','model','positive','negative','latent_image'],
 'VAEDecode':['samples','vae'],'VAEEncode':['pixels','vae'],'SaveImage':['filename_prefix','images'],'LoadImage':['image'],'LoadImageMask':['image','channel'],'SetLatentNoiseMask':['samples','mask'],
 'ImageCompositeMasked':['destination','source','x','y','resize_source'],'UpscaleModelLoader':['model_name'],'ImageUpscaleWithModel':['upscale_model','image'],'ImageScaleBy':['image','upscale_method','scale_by'],
 'ImageScale':['image','upscale_method','width','height','crop'],'ImageCrop':['image','width','height','x','y'],'CropMask':['mask','x','y','width','height'],'GrowMask':['mask','expand','tapered_corners'],
 'MaskToImage':['mask'],'ImageToMask':['image','channel'],'ImageBlur':['image','blur_radius','sigma'],'RepeatLatentBatch':['samples','amount'],'RepeatImageBatch':['image','amount']}
def check_wf(wf):
    bad=[]
    for k,v in wf.items():
        ct=v.get('class_type'); need=NODES.get(ct)
        if need is None: bad.append('%s: 모르는 노드 %s'%(k,ct)); continue
        for i in need:
            if i not in v.get('inputs',{}): bad.append('%s(%s): 입력 %s 없음'%(k,ct,i))
        for i,x in v.get('inputs',{}).items():
            if isinstance(x,list) and len(x)==2 and isinstance(x[0],str) and x[0] not in wf: bad.append('%s: %s가 없는 노드 %s에 연결'%(k,i,x[0]))
        if ct=='ImageBlur' and not (1<=v['inputs']['blur_radius']<=31): bad.append('blur_radius 범위')
    return bad
if __name__=='__main__':
    ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1])),C).serve_forever()
