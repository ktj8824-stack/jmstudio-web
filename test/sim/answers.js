// 시뮬레이션 1: 진짜 AI가 할 법한 답 형식을 앱의 검수 해석 코드(pc/index.html)에 그대로 넣어 본다.
// 실행: node test/sim/answers.js
const fs=require('fs'),path=require('path');
// 사용: node test/sim/answers.js [검사할 index.html 경로]  (없으면 지금 pc/index.html)
const HTML=process.argv[2]&&!process.argv[2].startsWith('--')?process.argv[2]:path.join(__dirname,'../../pc/index.html');
const src=fs.readFileSync(HTML,'utf8');
const SQUARE=src.includes('function squareView(');  // 고친 뒤: AI는 1000×1000 정사각형(가운데 이미지+회색 여백)을 본다
function grab(name){const i=src.indexOf('\nfunction '+name+'(');if(i<0)throw new Error('없음 '+name);const m=src.slice(i+1).search(/\n(function |var |\/\*)/);return src.slice(i+1,i+1+m)}
const names=['clampN','normBox','pickArr','parseJson','toRes','grade'].concat(SQUARE?['jsonEnd','boolish','itemPass','itemNo','parseBox']:[]);
const F=new Function(names.map(grab).join('\n')+';return {normBox,pickArr,parseJson,toRes,grade}')();
// 검수할 이미지: 세로 683×1024. 틀린 곳(손) 실제 위치 = 가로 10~30%, 세로 20~40%
const IW=683,IH=1024;
const G=SQUARE?{ox:(1000-IW*1000/IH)/2/1000,oy:0,dw:IW/IH,dh:1}:null;     // AI가 보는 그림 안에서 이미지가 차지한 자리(비율)
const FW=SQUARE?1000:IW,FH=SQUARE?1000:IH;                                  // AI가 보는 그림의 픽셀 크기
function fr(x,y){return G?[G.ox+x*G.dw,G.oy+y*G.dh]:[x,y]}                 // 이미지 비율 → AI가 보는 그림 비율
const [ax,ay]=fr(.1,.2),[bx,by]=fr(.3,.4),r=v=>Math.round(v);
const PM=[r(ax*1000),r(ay*1000),r(bx*1000),r(by*1000)], PX=[r(ax*FW),r(ay*FH),r(bx*FW),r(by*FH)], RT=[ax,ay,bx,by].map(v=>+v.toFixed(3));
const checks=[{text:'로고가 정확하다',must:true},{text:'손가락이 다섯 개다',must:true},{text:'배경이 대리석이다',must:false}];
// 정답: 1 합격, 2 불합격(손 위치 x .1~.3, y .2~.4), 3 합격
const TRUTH={pass:[true,false,true],box:{x:.1,y:.2,w:.2,h:.2}};
const ok=JSON.stringify({items:[{n:1,pass:true,reason:'로고 정확',box:null},{n:2,pass:false,reason:'손가락 6개',box:PM},{n:3,pass:true,reason:'대리석',box:null}]});
const B=JSON.stringify(PM);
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
 ['좌표를 0~1 비율로',ok.replace(B,JSON.stringify(RT))],
 ['좌표를 받은 그림의 픽셀로',ok.replace(B,JSON.stringify(PX))],
 ['좌표를 {x,y,w,h} 0~1000',ok.replace(B,JSON.stringify({x:PM[0],y:PM[1],w:PM[2]-PM[0],h:PM[3]-PM[1]}))],
 ['좌표를 글자 "[..]"로',ok.replace(B,JSON.stringify(B))],
 ['좌표를 [x,y,너비,높이]로(지시 위반)',ok.replace(B,JSON.stringify([PM[0],PM[1],PM[2]-PM[0],PM[3]-PM[1]]))],
 ['items 없이 배열만',JSON.stringify(JSON.parse(ok).items)],
 ['항목 하나를 빼먹음',JSON.stringify({items:JSON.parse(ok).items.slice(0,2)})],
 ['답이 중간에 잘림(길이 한도)',ok.slice(0,120)],
 ['끝에 쉼표(엄밀히는 틀린 JSON)',ok.replace('"box":null}]}','"box":null},]}')],
 ['합격인데 좌표도 줌',ok.replace('"reason":"로고 정확","box":null','"reason":"로고 정확","box":[0,0,100,100]')],
 ['불합격인데 좌표 없음(AI 누락)',ok.replace(B,'null')],
 ['영어로 답함(내용은 맞음)',ok.replace('손가락 6개','six fingers')],
];
function iou(a,b){if(!a||!b)return 0;const x1=Math.max(a.x,b.x),y1=Math.max(a.y,b.y),x2=Math.min(a.x+a.w,b.x+b.w),y2=Math.min(a.y+a.h,b.y+b.h);const I=Math.max(0,x2-x1)*Math.max(0,y2-y1);return I/(a.w*a.h+b.w*b.h-I)}
const rows=[];
for(const [name,ans] of C){let r;
  try{const arr=F.pickArr(F.parseJson(ans));if(!Array.isArray(arr))throw new Error('형식 오류로 멈춤');const res=F.toRes(checks,arr,G);
    const flips=res.map((q,i)=>q.pass!==TRUTH.pass[i]?i+1:0).filter(Boolean);const ov=iou(res[1].box,TRUTH.box);
    const unk=res.map((q,i)=>q.unk?i+1:0).filter(Boolean);
    let v;if(flips.length&&flips.every(i=>unk.includes(i)))v='판정 못 함으로 표시: '+unk.join(',')+'번 (다시 물음)';else if(flips.length)v='판정 뒤집힘: '+flips.join(',')+'번 '+res.filter((q,i)=>flips.includes(i+1)).map(q=>q.pass?'(가짜 합격)':'(가짜 불합격)').join('');
    else if(!res[1].box)v='판정 맞음 · 틀린 곳 위치 없음';else if(ov<.5)v='판정 맞음 · 위치 틀림(겹침 '+Math.round(ov*100)+'%)';else v='정상';
    r={name,v,grade:F.grade({res}).label}}
  catch(e){r={name,v:'오류: '+String(e.message).slice(0,40),grade:'-'}}
  rows.push(r)}
const good=v=>v==='정상'||v.startsWith('판정 못 함으로');
const bad=rows.filter(r=>!good(r.v));
console.log('검사 대상: '+HTML+(SQUARE?'  (정사각형 보기 있음)':''));
rows.forEach(r=>console.log((r.v==='정상'?'  ok ':good(r.v)?'  ~  ':' !!  ')+r.name.padEnd(28,' ')+' → '+r.v+' | 등급: '+r.grade));
const fakePass=rows.filter(r=>/가짜 합격/.test(r.v)).length,stop=rows.filter(r=>r.v.startsWith('오류')).length;
console.log('\n문제없음 '+(rows.length-bad.length)+' / '+rows.length+'  (그중 "판정 못 함"으로 안전하게 처리 '+rows.filter(r=>r.v.startsWith('판정 못 함으로')).length+') | 가짜 합격 '+fakePass+' | 오류로 멈춤 '+stop);
if(process.argv[2]==='--json')fs.writeFileSync(process.argv[3],JSON.stringify(rows,null,1));
