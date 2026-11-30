"""웹 미리보기(index.html)를 pc/index.html에서 다시 만든다.
1) tools/web_shim.js 내용을 pc/index.html의 첫 번째 <script>에 다시 넣고
2) window.JM_WEB=true 를 붙인 사본을 저장소 맨 위 index.html로 저장한다.
사용: python3 tools/build.py
"""
import os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK='<script>\n/* 웹 미리보기용'
p=ROOT+'/pc/index.html'; s=open(p,encoding='utf-8').read()
shim=open(ROOT+'/tools/web_shim.js',encoding='utf-8').read()
assert shim.startswith('/* 웹 미리보기용'), 'web_shim.js 첫 줄 주석이 바뀌었습니다'
a=s.index(MARK); b=s.index('</script>',a)
s=s[:a]+'<script>\n'+shim+s[b:]
open(p,'w',encoding='utf-8').write(s)
w=s.replace(MARK,'<script>\nwindow.JM_WEB=true;\n/* 웹 미리보기용',1); assert 'window.JM_WEB=true' in w
open(ROOT+'/index.html','w',encoding='utf-8').write(w)
print('built', len(s), len(w))
