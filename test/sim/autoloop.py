# 시뮬레이션 3: "합격할 때까지 자동으로"(autoLoop)를 AI 정확도별로 수천 번 돌려 본다. 고치기 전/후 규칙 비교.
# 앱의 step() 규칙을 그대로 옮김: 처음 count장 생성 → 검수 → 통과가 goal장이 될 때까지,
#   틀린 곳이 전부 위치(box)를 가진 이미지는 그 부분만 수정, 나머지는 새로 생성, 최대 max회.
# ※ 아래 숫자는 모두 가설이다. 실제 값은 PC에서 진짜 이미지·진짜 AI로 재야 한다.
import random, statistics as st, sys
ITEMS=5          # 검사 항목 수
P_DEF=0.15       # 새 이미지에서 항목 하나가 틀릴 확률 → 모두 맞을 확률 약 44%
BOX_GIVEN=0.8    # 불합격 판정 때 AI가 위치를 주는 비율
BAD_ANSWER=0.05  # AI 답 한 번이 형식이 깨질 확률 (모델마다 다름)
FIX_BREAK=0.08   # 부분 수정이 다른 곳을 새로 망가뜨릴 확률
P={ # 고치기 전 / 고친 후 차이
 '고치기 전':      dict(box_right=0.60, fix_ok=0.20, retry=False, strict=False),  # 픽셀 좌표 오해, 한국어 문장을 수정 지시로 넘김, 답 깨지면 자동 반복 전체가 멈춤
 '고친 후':        dict(box_right=0.85, fix_ok=0.65, retry=True,  strict=False),  # 정사각형 보기, 영어 수정 지시, 3번까지 다시 물음
 '고친 후+꼼꼼검수': dict(box_right=0.85, fix_ok=0.65, retry=True,  strict=True),
}
class Halt(Exception): pass
def ask(img,acc,cfg,ctr):
    tries=0
    while True:
        tries+=1; ctr['calls']+=1
        if random.random()>=BAD_ANSWER: break
        if not cfg['retry']: raise Halt()
        if tries>=3: return None            # 그 장만 검수 실패, 계속 진행
    res=[]
    for d in img:
        fail=(random.random()<acc) if d else (random.random()>acc)
        box=None
        if fail and random.random()<BOX_GIVEN: box='right' if (d and random.random()<cfg['box_right']) else 'wrong'
        res.append((not fail,box))
    return res
def judge(img,acc,cfg,ctr):
    r=ask(img,acc,cfg,ctr)
    if r and cfg['strict'] and all(p for p,_ in r):
        r2=ask(img,acc,cfg,ctr)
        if r2: r=[b if not b[0] else a for a,b in zip(r,r2)]
    return r
def gen(): return [random.random()<P_DEF for _ in range(ITEMS)]
def passed(m): return m['res'] is not None and all(p for p,_ in m['res'])
def run(acc,cfg,count=4,goal=1,mx=5):
    ctr={'calls':0};made=[];gens=count;edits=0
    try:
        def add(imgs):
            out=[{'img':im,'res':judge(im,acc,cfg,ctr)} for im in imgs];made.extend(out);return out
        pool=add([gen() for _ in range(count)]);rnd=1
        while True:
            ok=[m for m in made if passed(m)]
            if len(ok)>=goal or rnd>=mx: break
            rnd+=1
            bad=[m for m in pool if not passed(m)]
            fixable=[m for m in bad if m['res'] and any(not p and b for p,b in m['res']) and all(p or b for p,b in m['res'])]
            regen=max(0,min(count,goal-len(ok))-len(fixable))
            if not fixable and not regen: regen=1
            fresh=[]
            for m in fixable:
                im=list(m['img'])
                for i,(p,b) in enumerate(m['res']):
                    if not p and b=='right' and im[i] and random.random()<cfg['fix_ok']: im[i]=False
                if random.random()<FIX_BREAK: im[random.randrange(ITEMS)]=True
                edits+=1;fresh.append(im)
            fresh+=[gen() for _ in range(regen)];gens+=regen
            pool=add(fresh)
    except Halt:
        return {'halt':True,'deliver':False,'fake':False,'gens':gens,'edits':edits,'calls':ctr['calls']}
    ok=[m for m in made if passed(m)];d=ok[0] if ok else None
    return {'halt':False,'deliver':bool(d),'fake':bool(d) and any(d['img']),'gens':gens,'edits':edits,'calls':ctr['calls']}
N=int(sys.argv[1]) if len(sys.argv)>1 else 4000
random.seed(7)
print('규칙              AI정확도 | 오류로 멈춤 | 합격본을 냄 | 그중 실제 불량(가짜 합격) | 평균 생성+수정 | 평균 AI호출')
for name,cfg in P.items():
    for acc in (0.75,0.85,0.95):
        R=[run(acc,cfg) for _ in range(N)]
        h=sum(r['halt'] for r in R);d=sum(r['deliver'] for r in R);f=sum(r['fake'] for r in R)
        print('%-14s   %3d%%   |   %5.1f%%   |   %5.1f%%   |   %5.1f%%   |   %4.1f장   |  %4.1f번'%(name,acc*100,h/N*100,d/N*100,(f/d*100 if d else 0),st.mean(r['gens']+r['edits'] for r in R),st.mean(r['calls'] for r in R)))
