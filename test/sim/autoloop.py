# 시뮬레이션 3: "합격할 때까지 자동으로"(autoLoop)를 AI 정확도별로 수천 번 돌려 본다.
# 앱의 step() 규칙을 그대로 옮김: 처음 count장 생성 → 검수 → 통과가 goal장이 될 때까지,
#   틀린 곳이 전부 위치(box)를 가진 이미지는 그 부분만 수정, 나머지는 새로 생성, 최대 max회.
# 숫자(불량률, 수정 성공률 등)는 모두 가설이다. 실제 값은 PC에서 진짜 이미지로 재야 한다.
import random, statistics as st, sys
ITEMS=5          # 검사 항목 수
P_DEF=0.15       # 새로 만든 이미지에서 항목 하나가 틀릴 확률 (가설) → 모두 맞을 확률 약 44%
FIX_OK=0.65      # 위치가 맞을 때 부분 수정이 그 결함을 고칠 확률 (가설)
FIX_BREAK=0.08   # 부분 수정이 다른 곳을 새로 망가뜨릴 확률 (가설)
BOX_GIVEN=0.8    # 불합격 판정 때 AI가 위치를 주는 비율 (가설)
def judge(img,acc,votes):
    res=[]
    for d in img:
        fails=0
        for _ in range(votes):
            f=(random.random()<acc) if d else (random.random()>acc)   # 결함이면 acc 확률로 잡아냄, 멀쩡하면 acc 확률로 합격
            fails+=f
        fail=fails>0   # 여러 번 보면 한 번이라도 불합격이면 불합격
        box=None
        if fail: box=('right' if d and random.random()<0.85 else 'wrong') if random.random()<BOX_GIVEN else None
        res.append((not fail,box))
    return res
def gen(): return [random.random()<P_DEF for _ in range(ITEMS)]
def run(acc,votes=1,count=4,goal=1,mx=5):
    made=[];gens=0;edits=0;calls=0
    def add(imgs):
        nonlocal calls
        out=[]
        for im in imgs:
            calls+=votes; out.append({'img':im,'res':judge(im,acc,votes)})
        made.extend(out);return out
    pool=add([gen() for _ in range(count)]);gens+=count;rnd=1
    while True:
        ok=[m for m in made if all(p for p,_ in m['res'])]
        if len(ok)>=goal or rnd>=mx: break
        rnd+=1
        bad=[m for m in pool if not all(p for p,_ in m['res'])]
        fixable=[m for m in bad if all(p or b for p,b in m['res'])]
        regen=max(0,min(count,goal-len(ok))-len(fixable))
        if not fixable and not regen: regen=1
        fresh=[]
        for m in fixable:
            im=list(m['img'])
            for i,(p,b) in enumerate(m['res']):
                if not p and b=='right' and im[i] and random.random()<FIX_OK: im[i]=False
            if random.random()<FIX_BREAK: im[random.randrange(ITEMS)]=True
            edits+=1;fresh.append(im)
        fresh+= [gen() for _ in range(regen)];gens+=regen
        pool=add(fresh)
    ok=[m for m in made if all(p for p,_ in m['res'])]
    delivered=ok[0] if ok else None
    return {'deliver':bool(delivered),'fake':bool(delivered) and any(delivered['img']),'gens':gens,'edits':edits,'calls':calls,'rounds':rnd}
N=int(sys.argv[1]) if len(sys.argv)>1 else 4000
random.seed(7)
print('AI정확도  검수횟수 | 합격본을 냄 | 그중 실제론 불량(가짜 합격) | 평균 생성 | 평균 부분수정 | 평균 AI호출')
for votes in (1,2):
    for acc in (0.6,0.75,0.85,0.95):
        R=[run(acc,votes) for _ in range(N)]
        d=sum(r['deliver'] for r in R);f=sum(r['fake'] for r in R)
        print('  %3d%%     %d번   |   %5.1f%%   |   %5.1f%%   |  %4.1f장  |  %4.1f번  |  %4.1f번'%(acc*100,votes,d/N*100,(f/d*100 if d else 0),st.mean(r['gens'] for r in R),st.mean(r['edits'] for r in R),st.mean(r['calls'] for r in R)))
print('\n참고: AI 없이 처음 4장 중 아무거나 고르면 실제 불량일 확률 = %.1f%%'%((1-(1-P_DEF)**ITEMS)*100))
