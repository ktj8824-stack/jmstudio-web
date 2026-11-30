/* 웹 미리보기용: PC 서버가 없을 때 브라우저 안에 저장하고, 엔진이 필요한 기능은 안내만 합니다. */
window.IMG=function(f){return '/img/'+f};
if(window.JM_WEB){(function(){
  var urls={},meta={},db=null,LS='jmweb_projects_v1';
  window.IMG=function(f){return urls[f]||''};
  function projs(){try{return JSON.parse(localStorage.getItem(LS)||'{}')}catch(e){return {}}}
  function saveP(p){try{localStorage.setItem(LS,JSON.stringify(p));return true}catch(e){return false}}
  function rid(n){var s='';while(s.length<n)s+=Math.random().toString(36).slice(2);return s.slice(0,n)}
  function idb(){return new Promise(function(res,rej){var r=indexedDB.open('jmweb',1);r.onupgradeneeded=function(){r.result.createObjectStore('img')};r.onsuccess=function(){res(r.result)};r.onerror=function(){rej(r.error)}})}
  function tx(mode,fn){return new Promise(function(res,rej){var t=db.transaction('img',mode),st=t.objectStore('img'),out=fn(st);t.oncomplete=function(){res(out&&out.result)};t.onerror=function(){rej(t.error)}})}
  function J(obj,code){return new Response(JSON.stringify(obj),{status:code||200,headers:{'Content-Type':'application/json'}})}
  function nodesOf(d){return ((d.state||{}).nodes||[]).filter(function(n){return n&&typeof n.asset==='string'})}
  var PCONLY='웹 미리보기에서는 쓸 수 없는 기능입니다. 이미지 만들기, 부분 수정, 업스케일, 검수는 내 PC 버전에서 됩니다.';
  function handle(path,q,method,body){
    var P=projs();
    if(path==='/api/projects'&&method==='GET'){var list=Object.keys(P).map(function(id){var d=P[id],ims=nodesOf(d);return{id:id,name:d.name,updated:d.updated,count:ims.length,graded:ims.filter(function(n){return n.res}).length,thumbs:ims.slice(0,4).map(function(n){return n.asset})}});list.sort(function(a,b){return b.updated-a.updated});return J({projects:list})}
    if(path==='/api/projects'){var id=rid(12),now=Date.now();P[id]={name:String(body.name||'새 프로젝트').slice(0,80),created:now,updated:now,state:body.state||null};saveP(P);return J({id:id})}
    if(path==='/api/project/rename'){if(P[body.id]){P[body.id].name=String(body.name||P[body.id].name).slice(0,80);saveP(P)}return J({ok:true})}
    if(path==='/api/project/delete'){delete P[body.id];saveP(P);return J({ok:true})}
    if(path==='/api/state'){var d=P[q.p];if(!d)return J({error:'프로젝트를 찾지 못했습니다'},404);if(method==='GET')return J({state:d.state,name:d.name,rev:d.rev||0});var cur=d.rev||0;if(q.rev!=null&&q.rev!==''&&Number(q.rev)!==cur)return J({error:'conflict',rev:cur},409);d.state=body;d.rev=cur+1;d.updated=Date.now();if(!saveP(P))return J({error:'브라우저 저장 공간이 부족합니다'},500);return J({ok:true,rev:d.rev})}
    if(path==='/api/upload'){var ext=({'image/png':'png','image/jpeg':'jpg','image/webp':'webp','image/gif':'gif','video/mp4':'mp4','video/webm':'webm'})[body.type];if(!ext)return J({error:'이미지·영상 파일이 아닙니다 (png, jpg, webp, gif, mp4, webm만 가능)'},500);var f=rid(16)+'.'+ext,m=Date.now();
      return tx('readwrite',function(st){st.put({blob:body,mtime:m},f)}).then(function(){urls[f]=URL.createObjectURL(body);meta[f]={mtime:m,size:body.size};return J({file:f})},function(){return J({error:'브라우저에 이미지를 저장하지 못했습니다'},500)})}
    if(path==='/api/delete'){var keep={};try{var sv=JSON.parse(localStorage.getItem('jmweb_kv_samples')||'null')||{};[].concat(sv.hero||[],sv.gallery||[],Object.keys(sv.slots||{}).map(function(k){return sv.slots[k]})).forEach(function(it){if(it&&it.file)keep[it.file]=1})}catch(e){}Object.keys(P).forEach(function(id){if(id!==body.p)nodesOf(P[id]).forEach(function(n){keep[n.asset]=1})});var gone=(body.files||[]).filter(function(f){return urls[f]&&!keep[f]});
      return tx('readwrite',function(st){gone.forEach(function(f){st.delete(f)})}).then(function(){gone.forEach(function(f){URL.revokeObjectURL(urls[f]);delete urls[f];delete meta[f]});return J({moved:gone.length})})}
    if(path==='/api/library'){var used={};Object.keys(P).forEach(function(id){nodesOf(P[id]).forEach(function(n){(used[n.asset]=used[n.asset]||[]).push({id:id,name:P[id].name,label:n.name||''})})});
      var ims=Object.keys(urls).filter(function(f){return !/\.(mp4|webm)$/.test(f)}).map(function(f){return{file:f,mtime:meta[f].mtime,size:meta[f].size,used:used[f]||[]}});ims.sort(function(a,b){return b.mtime-a.mtime});return J({images:ims.slice(0,600),total:ims.length})}
    if(path==='/api/overview'){return J({projects:Object.keys(P).map(function(id){return{id:id,name:P[id].name,graded:nodesOf(P[id]).filter(function(n){return Array.isArray(n.res)}).map(function(n){return{name:n.name||'',asset:n.asset,src:n.src||'',res:n.res}})}})})}
    if(path==='/api/health'||path==='/api/settings'){return J({comfy:{ok:false,checkpoints:[],upscalers:[]},ollama:{ok:false,models:[]},custom:{gen:false,edit:false,upscale:false},settings:{comfy_url:'',ollama_url:'',vision_provider:'ollama',ollama_model:'',anthropic_model:'',has_key:false,checkpoint:'',upscaler:'',steps:28,cfg:6.5,sampler:'',scheduler:'',negative:''},web:true})}
    if(path==='/api/kv'){var kk='jmweb_kv_'+String(q.k||'').replace(/[^a-z]/g,'');if(method==='GET'){var vv=null;try{vv=JSON.parse(localStorage.getItem(kk)||'null')}catch(e){}return J({value:vv})}try{localStorage.setItem(kk,JSON.stringify(body.value))}catch(e){return J({error:'브라우저 저장 공간이 부족합니다'},500)}return J({ok:true})}
    if(path==='/api/chat'){var lm=(body.messages||[]).slice(-1)[0]||{},ut=String(lm.content||'').split('[사용자 말]').pop();
      if(/콘티|대본|스토리|장면|쇼츠/.test(ut))return J({text:JSON.stringify({say:'[예시 응답] 웹 미리보기에는 실제 AI가 연결되어 있지 않아, 정해진 예시 콘티를 보여 드립니다. PC 버전에서는 요청하신 내용대로 만들어집니다.',actions:[{type:'scenes',scenes:[
        {title:'제품 등장',desc:'대리석 테이블 위 초록 텀블러, 아침 햇살',prompt:'green tumbler on white marble table, soft morning sunlight from left, product photography, shallow depth of field'},
        {title:'손에 들기',desc:'여성의 손이 텀블러를 들어 올림',prompt:'woman hand holding green tumbler, close-up, natural skin, five fingers, bright kitchen background'},
        {title:'마시는 장면',desc:'창가에서 텀블러로 마시는 여성, 세로 구도',prompt:'young woman drinking from green tumbler by the window, vertical composition, lifestyle photo, warm tone'}]},
        {type:'gen',prompt:'green tumbler on white marble table, soft morning sunlight from left, product photography',count:2,size:'832x1216',auto:true,goal:1}]})});
      return J({text:JSON.stringify({say:'[예시 응답] 웹 미리보기에는 실제 AI가 연결되어 있지 않습니다. "쇼츠 콘티 짜 줘"라고 보내면 예시 콘티가 캔버스에 놓이는 모습을 볼 수 있습니다. 실제 대화는 PC 버전에서 됩니다.',actions:[]})})}
    if(path==='/api/vision'||path==='/api/job')return J({error:PCONLY},501);
    return J({error:'없는 주소'},404);
  }
  var real=window.fetch.bind(window);
  window.fetch=function(url,opt){
    if(typeof url!=='string'||url.indexOf('/api/')!==0)return real(url,opt);
    opt=opt||{};var u=new URL(url,location.href),q={};u.searchParams.forEach(function(v,k){q[k]=v});var method=(opt.method||'GET').toUpperCase(),body=opt.body;
    if(typeof body==='string'){try{body=JSON.parse(body)}catch(e){body={}}}
    try{return Promise.resolve(handle(u.pathname,q,method==='PUT'?'POST':method,body||{}))}catch(e){return Promise.resolve(J({error:String(e.message||e)},500))}
  };
  window.JMREADY=idb().then(function(d){db=d;return new Promise(function(res){var t=db.transaction('img','readonly'),c=t.objectStore('img').openCursor();
    c.onsuccess=function(){var cur=c.result;if(!cur){res();return}urls[cur.key]=URL.createObjectURL(cur.value.blob);meta[cur.key]={mtime:cur.value.mtime,size:cur.value.blob.size};cur.continue()};c.onerror=function(){res()}})
  }).catch(function(){}).then(function(){var P=projs();if(!Object.keys(P).length){var id=rid(12),now=Date.now();P[id]={name:'첫 프로젝트',created:now,updated:now,state:null};saveP(P)}});
})();}
