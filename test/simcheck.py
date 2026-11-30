# 검수 시뮬레이션을 시험으로: AI 답 형식 22가지(20가지 이상 문제없음, 가짜 합격 0, 멈춤 0)
# + 여러 장 검수 중 AI 실패(다시 물어서 끝까지, 계속 실패하는 1장만 빼고 진행)
import os, re, subprocess, sys
T=os.path.dirname(os.path.abspath(__file__)); errs=[]
a=subprocess.run(['node',T+'/sim/answers.js'],capture_output=True,text=True).stdout
m=re.search(r'문제없음 (\d+) / (\d+).*가짜 합격 (\d+) \| 오류로 멈춤 (\d+)',a)
if not m: errs.append('answers 결과를 읽지 못함')
else:
    ok,tot,fake,stop=map(int,m.groups()); print('answers: 문제없음 %d/%d, 가짜 합격 %d, 멈춤 %d'%(ok,tot,fake,stop))
    if ok<20 or fake or stop: errs.append('answers 기준 미달')
b=subprocess.run([sys.executable,T+'/sim/batch.py'],capture_output=True,text=True,env=os.environ).stdout
got={k:int(v) for k,v in re.findall(r'^(\S+)\s+4장 중 검수 끝난 것 (\d+)장',b,re.M)}
print('batch:',got)
want={'정상':4,'broken':4,'http500':4,'text':4,'stuck':3}
if got!=want: errs.append('batch 기대 %s'%want)
if 'pageerror' in b or re.search(r"오류 \['",b): errs.append('화면 오류')
print('errors',errs)
