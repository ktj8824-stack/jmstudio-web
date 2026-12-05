#!/bin/sh
# 전체 시험. 끝에 errors [] 만 나오면 통과. (Chrome과 playwright 필요: pip install playwright)
cd "$(dirname "$0")"
for t in run rep auto chat web mob mob2 mobc smp simcheck stab edit keep paste; do echo "== $t"; python3 $t.py 2>&1 | grep -e '^errors' -e 'Error' -e 'Traceback' | cut -c1-300; done
