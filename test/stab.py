# 앱 전체 안정성 시뮬레이션(test/sim/stability.py)을 시험으로: 8가지 모두 통과해야 한다
import os, re, subprocess, sys
T=os.path.dirname(os.path.abspath(__file__))
o=subprocess.run([sys.executable,T+'/sim/stability.py'],capture_output=True,text=True,env=os.environ).stdout
m=re.search(r'안정성 (\d+) / (\d+)',o); errs=[]
print('\n'.join(l for l in o.splitlines() if l.startswith((' !! ','  ok '))))
if not m or m.group(1)!=m.group(2): errs.append('안정성 기준 미달')
if re.search(r"화면 오류 \['",o): errs.append('화면 오류')
print('errors',errs)
