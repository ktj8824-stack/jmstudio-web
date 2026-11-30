// 시뮬레이션 1: 진짜 AI가 할 법한 답 형식을 앱의 검수 해석 코드(pc/index.html)에 그대로 넣어 본다.
// 실행: node test/sim/answers.js
const fs=require('fs'),path=require('path');
const src=fs.readFileSync(path.join(__dirname,'../../pc/index.html'),'utf8');
function grab(name){const i=src.indexOf('function '+name+'(');if(i<0)throw new Error('없음 '+name);let d=0,j=src.indexOf('{',i);for(let k=j;k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(d===0)return src.slice(i,k+1)}}}
const code=['clampN','normBox','pickArr','parseJson','toRes','grade'].map(grab).join('\n');
const F=new Function(code+';return {normBox,pickArr,parseJson,toRes,grade}')();
const checks=[{text:'로고가 정확하다',must:true},{text:'손가락이 다섯 개다',must:true},{text:'배경이 대리석이다',must:false}];
// 정답: 1 합격, 2 불합격(손 위치 x .1~.3, y .2~.4), 3 합격
const TRUTH={pass:[true,false,true],box:{x:.1,y:.2,w:.2,h:.2}};
const ok=JSON.stringify({items:[{n:1,pass:true,reason:'로고 정확',box:null},{n:2,pass:false,reason:'손가락 6개',box:[100,200,300,400]},{n:3,pass:true,reason:'대리석',box:null}]});
const C=[
 ['정상 답',ok],
 ['```json 코드블록으로 감쌈','```json\n'+ok+'\n```'],
 ['앞에 설명문을 붙임','검수 결과입니다.\n'+ok],
 ['뒤에 {중괄호} 든 설명을 붙임',ok+'\n참고: {손} 부분은 다시 확인 필요'],
 ['pass를 "true"/"false" 글자로',ok.replace(/"pass":true/g,'"pass":"true"').replace(/"pass":false/g,'"pass":"false"')],
 ['pass를 "합격"/"불합격"으로',ok.replace(/"pass":true/g,'"pass":"합격"').replace(/"pass":false/g,'"pass":"불합격"')],
 ['번호를 0부터 매김',ok.replace('"n":1','"n":0').replace('"n":2','"n":1').replace('"n":3','"n":2')],
 ['번호 없이 순서대로만',ok.replace(/"n":\d,/g,'')],
 ['번호를 "1번" 글자로',ok.replace(/"n":(\d)/g,'"n":"$1번"')],
 ['pass 대신 result:"pass"',ok.replace(/"pass":true/g,'"result":"pass"').replace(/"pass":false/g,'"result":"fail"')],
 ['좌표를 0~1 비율로',ok.replace('[100,200,300,400]','[0.1,0.2,0.3,0.4]')],
 ['좌표를 픽셀로(축소본 683x1024)',ok.replace('[100,200,300,400]','[68,205,205,410]')],
 ['좌표를 {x,y,w,h} 0~1000',ok.replace('[100,200,300,400]','{"x":100,"y":200,"w":200,"h":200}')],
 ['좌표를 글자 "[100,200,300,400]"',ok.replace('[100,200,300,400]','"[100,200,300,400]"')],
 ['좌표를 [x,y,너비,높이]로',ok.replace('[100,200,300,400]','[100,200,200,200]')],
 ['items 없이 배열만',JSON.stringify(JSON.parse(ok).items)],
 ['항목 하나를 빼먹음',JSON.stringify({items:JSON.parse(ok).items.slice(0,2)})],
 ['답이 중간에 잘림(길이 한도)',ok.slice(0,120)],
 ['끝에 쉼표(엄밀히는 틀린 JSON)',ok.replace('"box":null}]}','"box":null},]}')],
 ['합격인데 좌표도 줌',ok.replace('"reason":"로고 정확","box":null','"reason":"로고 정확","box":[0,0,100,100]')],
 ['불합격인데 좌표 없음',ok.replace('[100,200,300,400]','null')],
 ['영어로 답함(내용은 맞음)',ok.replace('손가락 6개','six fingers')],
];
function iou(a,b){if(!a||!b)return 0;const x1=Math.max(a.x,b.x),y1=Math.max(a.y,b.y),x2=Math.min(a.x+a.w,b.x+b.w),y2=Math.min(a.y+a.h,b.y+b.h);const I=Math.max(0,x2-x1)*Math.max(0,y2-y1);return I/(a.w*a.h+b.w*b.h-I)}
const rows=[];
for(const [name,ans] of C){let r;
  try{const arr=F.pickArr(F.parseJson(ans));if(!Array.isArray(arr))throw new Error('형식 오류로 멈춤');const res=F.toRes(checks,arr);
    const flips=res.map((q,i)=>q.pass!==TRUTH.pass[i]?i+1:0).filter(Boolean);const ov=iou(res[1].box,TRUTH.box);
    let v;if(flips.length)v='판정 뒤집힘: '+flips.join(',')+'번 '+res.filter((q,i)=>flips.includes(i+1)).map(q=>q.pass?'(가짜 합격)':'(가짜 불합격)').join('');
    else if(!res[1].box)v='판정 맞음 · 틀린 곳 위치 없음';else if(ov<.5)v='판정 맞음 · 위치 틀림(겹침 '+Math.round(ov*100)+'%)';else v='정상';
    r={name,v,grade:F.grade({res}).label}}
  catch(e){r={name,v:'오류: '+String(e.message).slice(0,40),grade:'-'}}
  rows.push(r)}
const bad=rows.filter(r=>r.v!=='정상');
rows.forEach(r=>console.log((r.v==='정상'?'  ok ':' !!  ')+r.name.padEnd(28,' ')+' → '+r.v+' | 등급: '+r.grade));
console.log('\n정상 '+(rows.length-bad.length)+' / '+rows.length);
if(process.argv[2]==='--json')fs.writeFileSync(process.argv[3],JSON.stringify(rows,null,1));
