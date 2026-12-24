// The Mixtape (docs/plans/mixtape.md, phase 1): whole songs in an order, and every join between two of them one click away.
// A place in the new layout only: shell.js loads this and has its button. The server judges and renders (/api/mixtape/…);
// this holds the order, its undo and its draft, and shows and plays one join at a time (its pictures: mixtape-view.js).
//
// ST is what is saved, what undo steps through and what every call sends: {v, name, songs, aside, joins, semis, limits}. Any
// change to it goes through change(), which asks for the plan again. PLAN is the last answer; one to an older question is dropped.
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH||!SH.show||!SH.mixPics)return;
const {mk,I,at,upper,openMenu,closeMenu,placeOf,place}=SH,B=document.body;
{const css=document.createElement('link');css.rel='stylesheet';css.href='studio/mixtape.css';document.head.append(css)}
const wait=ms=>new Promise(r=>setTimeout(r,ms)),many=(n,w)=>`${n.toLocaleString()} ${w}${n===1?'':'s'}`,dec=x=>String(Math.round(x*10)/10);
const here=()=>placeOf()==='mixtape';

// ---------- the server. once: never sent again by itself (a save that arrived twice would look like someone else's)
async function call(path,body,once,signal){let r;const o=body?{method:'POST',body:JSON.stringify(body),signal}:undefined;for(let k=0;;k++){try{r=await fetch('api/mixtape/'+path,o);break}
  catch(e){if(signal&&signal.aborted)throw e;if(once||k>=2)throw new Error('The server did not answer.');await wait(400*3**k)}}
 let j=null;try{j=await r.json()}catch(e){}
 if(!r.ok||!j||j.error)throw Object.assign(new Error(j&&j.error?upper(String(j.error)):'The server could not do that.'),{changed:!!(j&&j.changed)});return j}

// ================= the state, its undo and its draft =================
const fill=s=>({v:1,name:'',songs:[],aside:[],joins:[],semis:{},...s,limits:{tempo:4,key:1,mode:'meet',bpm:null,...(s&&s.limits)}});
let ST=fill(),WHY={},SAVED=null;      // WHY: {id: why it is in Not placed}; SAVED: {name, at, J}, the one on the server this came from
let PLAN=null,JOINS=new Map(),SONGS=new Map();
const INFO=new Map(),FACTS=new Map(),PAST=[],FUTURE=[];  // INFO: as the list of every song has them; FACTS: as they were last read
const J=()=>JSON.stringify(ST),all=()=>[...ST.songs,...ST.aside],pair=(a,b)=>`${a}>${b}`;
const dirty=()=>SAVED?J()!==SAVED.J:all().length>0;
const draft=()=>{try{localStorage.setItem('dcMixtape',JSON.stringify({st:ST,why:WHY,saved:SAVED,facts:ST.aside.map(i=>FACTS.get(i)).filter(Boolean)}))}catch(e){}};
const snap=()=>({s:J(),w:JSON.stringify(WHY)});
function settle(){REV++;draft();draw();judge()}
// one gesture, one step: f changes ST (and WHY); nothing happens if it left it as it was
function change(f){const was=snap();f();if(J()===was.s)return false;PAST.push(was);if(PAST.length>100)PAST.shift();FUTURE.length=0;settle();return true}
function step(back){const from=back?PAST:FUTURE,to=back?FUTURE:PAST;if(!from.length)return;to.push(snap());const x=from.pop();ST=fill(JSON.parse(x.s));WHY=JSON.parse(x.w);know();settle()}
// another Mixtape in place of this one: its undo starts anew
function put(state,saved,why={}){ST=fill(state);WHY=why;SAVED=saved&&{name:saved.name,at:saved.at,J:J()};PAST.length=FUTURE.length=0;PLAN=null;JOINS=new Map();SONGS=new Map();CUR=null;stop();say('');know();settle()}
try{const d=JSON.parse(localStorage.getItem('dcMixtape')||'null');if(d&&d.st){ST=fill(d.st);WHY=d.why||{};SAVED=d.saved||null;(d.facts||[]).forEach(s=>FACTS.set(s.track,s))}}catch(e){}
// the names of songs that came without them: a draft, a saved one
async function know(){const ids=all().filter(i=>!INFO.has(i));if(!ids.length)return;
 try{for(let k=0;k<ids.length;k+=200)(await call(`songs?ids=${ids.slice(k,k+200).join(',')}&n=200`)).songs.forEach(s=>INFO.set(s.id,s));draw()}catch(e){trouble(e)}}

// ================= the plan =================
let ASKED=0,REV=0,BUSY=false,timer=0;  // ASKED: the newest question; REV: the joins may sound different since
function judge(){const n=++ASKED;clearTimeout(timer);if(!ST.songs.length&&!ST.aside.length){PLAN=null;take({});return}
 timer=setTimeout(async()=>{try{const r=await call('plan',{state:ST});if(n===ASKED)take(r.plan)}catch(e){if(n===ASKED)trouble(e)}},30)}
function take(p){PLAN=p;JOINS=new Map((p.joins||[]).map(j=>[pair(j.a,j.b),j]));SONGS=new Map((p.songs||[]).map(s=>[s.track,s]));
 SONGS.forEach((s,i)=>FACTS.set(i,s));(p.songs_aside||[]).forEach(s=>FACTS.set(s.track,s));all().forEach(i=>{const s=INFO.get(i);if(s&&!(p.waiting||[]).includes(i))s.read=true});
 (p.not_placed||[]).forEach(x=>{WHY[x.track]=x.say});if(NOTE.plan)say('');draw();reading();shapes();ahead()}
async function suggest(){if(BUSY||all().length<2)return;const n=++ASKED;clearTimeout(timer);BUSY=true;draw();
 try{const r=await call('suggest',{state:ST});BUSY=false;
  if(n!==ASKED){draw();toast('You changed the list meanwhile, so the suggested order was left out');return}
  const was=snap(),old=[ST.songs+'',ST.aside+''];ST=fill({...r.state,name:ST.name});WHY={};
  if(J()!==was.s){PAST.push(was);if(PAST.length>100)PAST.shift();FUTURE.length=0;REV++}
  take(r.plan);draft();const k=ST.aside.length;
  toast(old[0]===ST.songs+''&&old[1]===ST.aside+''?'This is already the order it would suggest':`${many(ST.songs.length,'song')} in order${k?`, ${k} not placed`:''}`)}
 catch(e){BUSY=false;draw();if(n===ASKED){trouble(e);judge()}}}
const failed=id=>PLAN&&PLAN.failed&&PLAN.failed[id]||STUCK.has(id)&&'reading it did not finish: remove it and add it again to try once more'||(INFO.get(id)||{}).why||'';
const waits=id=>!failed(id)&&!SONGS.has(id)&&(PLAN&&(PLAN.waiting||[]).includes(id)||!!INFO.get(id)&&!INFO.get(id).read);

// ---------- songs still being read: asked for once each, then looked in on until none is left
const QUEUED=new Set(),TOLD=new Set(),STUCK=new Set();let poll=0,idle=0,PAUSED=false;
async function reading(first){const w=all().filter(waits),fresh=w.filter(i=>!QUEUED.has(i));
 if(fresh.length){fresh.forEach(i=>QUEUED.add(i));idle=0;try{await call('read',{ids:fresh,first:!!first})}catch(e){fresh.forEach(i=>QUEUED.delete(i));trouble(e);return}}
 if(w.length&&!poll&&here())poll=setTimeout(look,1000)}
async function look(){const w=()=>all().filter(waits);if(!here()||!w().length){poll=0;return}
 try{const r=await call('read');if(PAUSED!==!!r.paused){PAUSED=!!r.paused;draw()}const news=w().filter(i=>!TOLD.has(i)&&((r.done||[]).includes(i)||r.failed&&r.failed[i]));
  if(news.length){if(!BUSY){news.forEach(i=>TOLD.add(i));REV++;judge()}idle=0}
  else if(!r.left&&r.doing==null&&!BUSY){  // (nothing is being read, yet some are not: the server was started again)
   if(++idle>3){w().forEach(i=>STUCK.add(i));draw()}else{w().forEach(i=>TOLD.delete(i));await call('read',{ids:w(),first:false})}}
  poll=setTimeout(look,1000)}
 catch(e){poll=0;trouble(e)}}

// ---------- small pictures of whole songs, asked for once each
const SHAPES=new Map(),DRAWN=new Set();
async function shapes(){const ids=all().filter(i=>FACTS.has(i)&&!waits(i)&&!DRAWN.has(i));if(!ids.length||!here())return;ids.forEach(i=>DRAWN.add(i));
 try{const r=await call('shapes?ids='+ids.join(','));Object.entries(r.shapes||{}).forEach(([i,x])=>SHAPES.set(+i,x));draw()}catch(e){ids.forEach(i=>DRAWN.delete(i))}}  // (they are extra: the next plan asks again)

// ================= hearing a join =================
// Each join is one file, fetched whole, so that it starts and jumps at once. HEAR: the one sounding or wished for (s: wait,
// play, or bad with why); CUR: the join that is selected, shown and what the keys are on. ahead() has the current and the next one ready before they are asked for.
const FILES=new Map(),READY=new Map(),KEEP=8;let HEAR=null,CUR=null,turn=0,aheadT=0,aheadN=0;
const order=()=>ST.songs.slice(1).map((b,k)=>pair(ST.songs[k],b)).filter(k=>JOINS.has(k));
const nextOf=k=>{const o=order();return o[o.indexOf(k)+1]};
const file=k=>{const e=READY.get(k);return e&&e.rev===REV&&e.s==='ready'?e:null};
function shelve(key,u){FILES.set(key,u);for(const [x,v] of FILES){if(FILES.size<=KEEP)break;if(HEAR&&HEAR.u===v||x===key)continue;FILES.delete(x);URL.revokeObjectURL(v);READY.forEach((e,k)=>{if(e.u===v)READY.delete(k)})}}
function prepare(k,early){const was=READY.get(k);if(was&&was.rev===REV&&was.s!=='bad'&&(early||was.s==='ready'||was.s==='asked'&&!was.early))return was.p;
 const [a,b]=k.split('>').map(Number),e={rev:REV,s:'asked',early:!!early,ac:new AbortController()};READY.set(k,e);
 e.p=(async()=>{const r=await call('preview',{state:ST,a,b,...(early?{ahead:true}:{})},false,e.ac.signal);if(!r.url){e.s='none';return e}
  let u=FILES.get(r.key);if(u)FILES.delete(r.key);else{const f=await fetch(r.url,{signal:e.ac.signal}).catch(()=>null);if(!f||!f.ok)throw new Error('The audio of this join did not arrive.');const x=await f.blob();u=FILES.get(r.key)||URL.createObjectURL(x)}
  shelve(r.key,u);Object.assign(e,{s:'ready',u,secs:r.secs,over:r.over||[0,0],from:r.from});seen(k,e.rev,r);if(k===CUR)lit();return e})();
 e.p.catch(()=>{e.s='bad'});return e.p}
// a request nobody waits for any more is let go of: the browser keeps only a few open, and the plan needs one
const letGo=f=>READY.forEach((e,k)=>{if(e.s==='asked'&&f(e,k)){READY.delete(k);e.ac.abort()}});
function ahead(){clearTimeout(aheadT);aheadT=setTimeout(async()=>{const o=order();if(!here()||!o.length)return;const k=HEAR&&HEAR.k||(o.includes(CUR)?CUR:o[0]),two=[k,nextOf(k)],n=++aheadN;
 letGo((e,x)=>e.early&&(e.rev!==REV||!two.includes(x)));for(const x of two)if(x&&n===aheadN&&here()&&JOINS.has(x))await Promise.resolve(prepare(x,true)).catch(()=>{})},250)}  // (one that fails says so when it is asked for)
// ---------- its picture: asked for by itself, as it is there long before the sound; an answer with the sound brings it too
const VIEWS=new Map();let viewC=null,viewT=0,viewBad='';
function seen(k,rev,r){if(!r.view)return;VIEWS.delete(k);VIEWS.set(k,{rev,k,key:r.key,view:r.view,secs:r.secs,over:r.over||[0,0],from:r.from});for(const x of VIEWS.keys()){if(VIEWS.size<=24)break;VIEWS.delete(x)}if(k===CUR)look2()}
function look2(){const k=CUR,v=VIEWS.get(k);viewBad='';if(!v){PIC.set(null)}else{const t=(JOINS.get(k)||{}).tempo;PIC.set({...v,meet:t&&t.meet})}  // (of an older order: it stays until the new one is there)
 $pic.classList.toggle('mt-late',!v&&!!k);if(k&&(!v||v.rev!==REV)){if(viewC&&viewC.k===k&&viewC.rev===REV)return;if(viewC)viewC.abort();clearTimeout(viewT);const c=viewC=Object.assign(new AbortController(),{k,rev:REV});
  viewT=setTimeout(async()=>{if(!JOINS.has(k)||!here()){if(viewC===c)viewC=null;return}const [a,b]=k.split('>').map(Number);try{const r=await call('preview',{state:ST,a,b,view:true},false,c.signal);if(viewC===c)viewC=null;if(c.rev===REV)seen(k,c.rev,r)}
   catch(e){if(viewC===c)viewC=null;if(!c.signal.aborted&&k===CUR&&!VIEWS.has(k)){viewBad=e.message;pane()}}},40)}}
function stop(){turn++;if(!HEAR)return;const a=HEAR.a,k=HEAR.k;HEAR=null;letGo((e,x)=>x===k&&!e.early);if(a){a.onended=a.onerror=null;a.pause()}lit()}
async function play(k){  // everything else that sounds stops first (the page's own Stop all, which comes back here through stopAll)
 $('stop').click();{const m=$('mxstopg');if(m&&!m.hidden)m.click()}stop();const n=turn;if(!JOINS.has(k))return;CUR=k;HEAR={k,s:'wait'};lit();
 try{const e=await prepare(k);if(n!==turn)return;const a=new Audio(e.u);HEAR={k,s:'play',a,u:e.u,secs:e.secs,over:e.over,from:e.from};
  a.onended=()=>{if(n===turn)stop()};a.onerror=()=>{if(n===turn)bad(k,'This audio could not be played.')};lit();await a.play();tick();ahead()}
 catch(e){if(n===turn)bad(k,e.name==='NotAllowedError'?'It is ready: press play again.':e.message)}}
function bad(k,why){stop();READY.delete(k);HEAR={k,s:'bad',why};lit()}
// from a place in it (t: seconds): the one that sounds goes there, another starts there
async function hearFrom(t){if(!CUR)return;if(!HEAR||HEAR.s!=='play')await play(CUR);if(HEAR&&HEAR.a)HEAR.a.currentTime=t}
const toggleJoin=k=>{if(HEAR&&HEAR.k===k&&HEAR.s!=='bad')stop();else play(k)};
{const _stop=stopAll;stopAll=function(){stop();return _stop.apply(this,arguments)}}  // anything else that starts to play stops the join
// select another join; if one is sounding, the sound goes on with the one selected, once the walk pauses
let walkT=0;
function pick(k,slow){if(!JOINS.has(k)||k===CUR){show(k);return}const on=HEAR&&HEAR.s!=='bad';if(HEAR)stop();CUR=k;clearTimeout(walkT);
 if(on){HEAR={k,s:'wait'};const n=turn;walkT=setTimeout(()=>{if(n===turn&&here())play(k)},slow?180:0)}lit();show(k);ahead()}
function walk(d){const o=order();if(!o.length)return;const i=o.indexOf(CUR);pick(o[i<0?0:Math.max(0,Math.min(o.length-1,i+d))],true)}
function show(k){const r=el.querySelector(`[data-join="${k}"]`);if(!r)return;r.scrollIntoView({block:'nearest'});if($list.contains(document.activeElement))r.querySelector('.mt-line').focus({preventScroll:true})}

// ================= the place =================
const CHEV='<svg class="sh-dn" viewBox="0 0 8 8" width="8" height="8" aria-hidden="true"><path d="M1 2.4h6L4 6.4z" fill="currentColor"/></svg>';
const el=mk(`<section id="mixtape" class="mt" aria-label="Mixtape" hidden>
 <header class="mt-top mt-card"><div class="mt-head"><input id="mtname" class="mt-name" type="text" placeholder="Untitled" aria-label="Name of the Mixtape" title="Click to name it" spellcheck="false" autocomplete="off" maxlength="80"><button data-mt="menu" class="mt-ic" aria-haspopup="menu" title="Open, new, delete" aria-label="Open, new, delete">${CHEV}</button><span class="mt-sum"></span><span class="mt-un" hidden>Unsaved</span><span class="sh-sp"></span>
   <button data-mt="undo">Undo</button><button data-mt="redo">Redo</button><button data-mt="copy" title="Artist, title, tempo and key of each song">Copy as text</button><button data-mt="save" class="mt-btn">Save</button></div>
  <div class="mt-note" role="alert" hidden></div><div class="mt-tape" role="img" aria-label="The whole Mixtape: every song as long as it plays, and where they overlap" hidden></div></header>
 <div class="mt-body"><section class="mt-side mt-card" aria-label="The songs in order"><div class="mt-tools"><button data-mt="add" class="mt-btn" aria-expanded="false">Add songs</button><button data-mt="suggest" class="mt-btn">Suggest an order</button><span class="mt-stat" role="status"></span></div>
   <div class="mt-scroll"><div class="mt-list"></div></div></section>
  <section class="mt-pane mt-card" aria-label="The selected join" hidden><div class="mt-hd"><button data-mt="hear" class="mt-play mt-big">${I.play}${I.stop}<i class="mt-spin"></i></button><div class="mt-ht"><b></b><span></span></div>
    <span class="mt-t"></span><button data-mt="closer" class="mt-btn" aria-pressed="false" title="Four bars over the whole width, to compare single hits (or pinch, or Command and scroll)">Closer</button><button data-mt="next" class="mt-btn">Next join</button></div>
   <div class="mt-cap mt-ca"></div><div class="mt-pic" role="img" aria-label=""></div><div class="mt-foot"><div class="mt-cap mt-cb"></div><div class="mt-key"><span><i class="mt-k1"></i><i class="mt-k2"></i><i class="mt-k3"></i>Low, mid, high</span><span><i class="mt-kf"></i>Faint: turned down</span><span class="mt-kv"><i></i>Singing</span></div></div><dl class="mt-why"></dl></section>
  <aside class="mt-add mt-card" aria-label="Add songs" hidden><div class="mt-ah"><b>Add songs</b><span class="sh-sp"></span><button data-mt="shut" class="mt-ic" title="Close" aria-label="Close">${I.x}</button></div>
   <input id="mtq" type="search" placeholder="Search artist, album or title" aria-label="Search every song" autocomplete="off" spellcheck="false"><div class="mt-al" role="listbox" aria-multiselectable="true" aria-label="Every song"></div>
   <div class="mt-af"><span class="mt-an"></span><span class="sh-sp"></span><button data-mt="clear">Clear</button><button data-mt="put" class="sh-pri">Add</button></div></aside></div></section>`);
place.append(el);
const q=s=>el.querySelector(s),$list=q('.mt-list'),$scroll=q('.mt-scroll'),$name=q('#mtname'),$note=q('.mt-note'),$add=q('.mt-add'),$al=q('.mt-al'),$q=q('#mtq'),$pane=q('.mt-pane'),$pic=q('.mt-pic'),$tape=q('.mt-tape'),btn=k=>q(`[data-mt=${k}]`);
const set=(e,t)=>{if(e.textContent!==t)e.textContent=t};
const PIC=SH.mixPics.joinPic($pic,t=>hearFrom(t),()=>{btn('closer').setAttribute('aria-pressed',PIC.near);set(btn('closer'),PIC.near?'Whole join':'Closer')}),TAPE=SH.mixPics.tapePic($tape,k=>pick(k));

// ---------- the note under the tools: what went wrong, or a question. acts: [[label, what to do]]
const NOTE={};
function say(t,acts=[],isBad=false){NOTE.plan=false;NOTE.acts=acts;$note.hidden=!t;$note.classList.toggle('mt-bad',isBad);$note.replaceChildren(mk(`<span>${esc(t)}</span>`),...acts.map(([l],k)=>mk(`<button class="mt-btn" data-mtnote="${k}">${esc(l)}</button>`)))}
const trouble=e=>{say(e.message,[['Try again',()=>{say('');know();judge()}]],true);NOTE.plan=true;draw()};  // (gone by itself with the next answer)

// ---------- words for what the engine answers
const nameOf=id=>{const s=INFO.get(id)||SONGS.get(id)||{};return {title:s.title||(INFO.has(id)||SONGS.has(id)?'Untitled':'…'),artist:s.artist||''}};
const tempoOf=(s,to)=>{const t=s.tempo||{};if(!t.bpm)return 'No steady beat';const p=t.played&&Math.abs(t.played-t.bpm)>=.05?t.played:0;return dec(t.bpm)+(p?`${to}${dec(p)}`:'')};
function keyOf(s,to){const k=s.key||{},n=x=>x&&x.name,a=n(k.start_was)||n(k.start),b=n(k.end_was)||n(k.end);if(k.unsure||!a&&!b)return 'Key unclear';
 if(s.semis)return `${a||b}${to}${n(k.start)||n(k.end)} (${s.semis>0?'+':''}${s.semis})`;return a&&b&&a!==b?`${a}, ends in ${b}`:a||`Ends in ${b}`}
const own=s=>({...s,semis:0,say:'',tempo:{...s.tempo,played:0},key:{...s.key,start:null,end:null}});  // (as it is by itself: out of the order it is not moved)
const moved=x=>Math.abs(x||0)<.05?'stays':`${Math.abs(x).toFixed(1)}% ${x>0?'faster':'slower'}`;
function happens(j){const t=j.tempo||{};if(!j.on)return [{echo:'Echo out',cut:'Cut',fade:j.secs?`Fade over ${Math.round(j.secs)} seconds`:'Fade'}[j.blend]||'No shared beat'];
 return [j.bars?many(j.bars,'bar'):'',t.meet?`meet at ${dec(t.meet)}`:'',moved(t.change_a)==='stays'&&moved(t.change_b)==='stays'?'neither moves':`first ${moved(t.change_a)}, second ${moved(t.change_b)}`].filter(Boolean)}
// the biggest reason, less what is said already (the tempo, and how many bars)
const biggest=j=>{const w=(j.why||[]).find(w=>!(j.on&&w.what==='tempo'));return w?w.say.replace(/^\d+ (bars together|seconds to fade over)[;:,]? */,''):''};
const ABOUT={tempo:'Tempo',key:'Key',place:'Where they meet',energy:'Energy',tuning:'Tuning',style:'Style',bass:'Bass',limit:'Limit',thin:'Fullness'};
// the four words, each with a mark of its own: two songs as two rings, one inside the other, crossing, touching, apart
const ring=(a,b,x='')=>`<svg class="mt-mk" viewBox="0 0 20 10" width="20" height="10" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="${a}" cy="5" r="3.6"/><circle cx="${b}" cy="5" r="3.6" ${x}/></g></svg>`;
const MARK={Easy:['easy',ring(9,11)],Works:['works',ring(7.5,12.5)],Rough:['rough',ring(6,14)],'Off the beat':['off',ring(4.6,15.4,'stroke-dasharray="1.8 1.6"')]};
const worded=w=>{const [c,m]=MARK[w]||['off',''];return `<b class="mt-word mt-${c}">${m}${esc(w)}</b>`};
// what is worth saying of a join in the list: only what is out of the ordinary
function unusual(j){const t=j.tempo||{},o=[],up=(SONGS.get(j.b)||{}).semis,say=x=>(j.why||[]).find(w=>w.what===x);if(!j.on)o.push(happens(j)[0].toLowerCase());else{if(j.bars&&j.bars<16)o.push(many(j.bars,'bar'));if(Math.max(Math.abs(t.change_a||0),Math.abs(t.change_b||0))>1)o.push(`meets at ${dec(t.meet)}`)}
 if(up)o.push(`${up>0?'+':''}${up}`);if(j.loop)o.push('loops to make room');if(/both sing\b/.test((say('place')||{}).say||''))o.push('both sing');if(say('thin'))o.push(say('thin').say.split(':')[0]);
 if(!o.length&&j.word!=='Easy')o.push(biggest(j));return o}
// a key in a word or two, for the list
function keyShort(s){const k=s.key||{},n=x=>x&&x.name,a=n(k.start_was)||n(k.start),b=n(k.end_was)||n(k.end);if(k.unsure||!a&&!b)return 'Unclear';if(s.semis)return `${a||b} → ${n(k.start)||n(k.end)}`;return a&&b&&a!==b?`${a} / ${b}`:a||b}

// ---------- the list
const X=`<button class="mt-ic mt-x" data-mt="remove" title="Remove" aria-label="Remove">${I.x}</button>`;
function songRow(id,n){const s=n==null&&FACTS.has(id)?own(FACTS.get(id)):SONGS.get(id),f=failed(id),m=nameOf(id),i=INFO.get(id)||{},d=s&&s.duration||i.secs,w=!f&&waits(id),t=s&&s.tempo||{},p=SHAPES.get(id),h=HEARD.get(id)||[0,n==null?0:1e9];
 const cant=f?`Can’t be used: ${esc(f)}`:n==null&&!w?esc(upper(WHY[id]||'Press Suggest an order to see why')):'';
 return `<div class="mt-song${f?' mt-failed':''}" data-id="${id}"><button class="mt-grip" title="Drag to another place (Option-Up or Down moves it)" aria-label="Move ${esc(m.title)}">${I.grip}</button><span class="mt-n">${n??''}</span>
<span class="mt-nm"><b title="${esc(m.title)}">${esc(m.title)}</b><span>${esc(m.artist)}${i.ref?`${m.artist?' · ':''}<em title="Marked as a reference: used here, never sampled">Reference</em>`:''}</span></span><span class="mt-wv">${p?SH.mixPics.small(p,h[0],h[1]):''}</span>
<span class="mt-c">${d?at(d):''}</span>${w?'<span class="mt-w8">Reading</span>':s?`<span class="mt-c" title="${t.bpm?'Tempo':'No steady beat'}">${t.bpm?tempoOf(s,' → '):'–'}</span><span class="mt-k" title="${esc(s.semis?upper(s.say||''):keyOf(s,' to '))}">${esc(keyShort(s))}</span>`:'<span></span><span></span>'}${X}${cant?`<span class="mt-cant">${cant}</span>`:''}</div>`}
function joinRow(a,b){const k=pair(a,b),j=JOINS.get(k);
 if(!j){const w=[a,b].some(i=>failed(i)||waits(i));return `<div class="mt-gap">${w||NOTE.plan?'':'Working out how they join'}</div>`}
 const u=unusual(j);return `<div class="mt-join mt-j${(MARK[j.word]||['off'])[0]}" data-join="${k}"><button class="mt-play" data-mt="play" title="Play or stop this join" aria-label="Play or stop this join">${I.play}${I.stop}<i class="mt-spin"></i></button>
<div class="mt-line" role="button" tabindex="0" title="${esc(happens(j).map((t,n)=>n?t:upper(t)).join(', '))}">${worded(j.word)}<span class="mt-what">${esc(u.join(' · '))}</span></div></div>`}
// where each song lies in the whole, near enough for a picture: laid end to end, over the joins the plan has
const HEARD=new Map();  // {id: [from, to], the seconds of the song that are played}
function layOut(){HEARD.clear();const out={songs:[],joins:[],tempo:[]};let t=0,pre=null;ST.songs.forEach((id,x)=>{if(failed(id)){pre=null;return}const s=SONGS.get(id),d=s&&s.duration||(INFO.get(id)||{}).secs||0,j=JOINS.get(pair(id,ST.songs[x+1])),bpm=s&&(s.tempo.played||s.tempo.bpm)||null;
  const lap=j=>j.on&&j.tempo.meet?(j.bars||0)*(s&&s.tempo.meter||4)*60/j.tempo.meet:j.secs||0,a=pre?pre.into||0:0,n=j?lap(j):0,b=Math.max(a+1,j&&j.out_s!=null?Math.min(d,j.out_s+n):d),from=pre?pre.from:t,to=from+b-a;
  HEARD.set(id,[a,b]);out.songs.push({id,title:nameOf(id).title,from,to,a,b,bpm});const m=pre?pre.to:from,e=j?Math.max(m,to-n):to;if(pre&&!pre.j.on)out.tempo.push([m,null]);out.tempo.push([Math.min(m,e),bpm],[e,bpm]);
  if(j){pre={j,from:to-n,to,into:j.into_s};out.joins.push({k:pair(j.a,j.b),a:j.a,b:j.b,from:to-n,to,word:j.word,say:`${nameOf(j.a).title} into ${nameOf(j.b).title}, ${j.word}`});if(j.on&&j.tempo.meet)out.tempo.push([to-n,j.tempo.meet],[to,j.tempo.meet])}else{pre=null;out.tempo.push([to,null])}t=to});
 out.secs=t;return out}
let LAID={songs:[],joins:[]};
function tape(){const on=ST.songs.length>2;$tape.hidden=!on;if(!on)return;const [a,b]=(CUR||'').split('>').map(Number);LAID.songs.forEach(s=>{s.shape=SHAPES.get(s.id);s.hue=s.id===a?'a':s.id===b?'b':''});LAID.joins.forEach(j=>j.cur=j.k===CUR);TAPE.set(LAID)}
let late=false;  // something to draw came during a drag
function draw(){if(DRAG&&DRAG.on){late=true;return}LAID=layOut();el.classList.toggle('mt-blank',!all().length);
 const n=ST.songs.length,w=all().filter(waits).length,k=focusKey(),top=$scroll.scrollTop;
 if(document.activeElement!==$name&&$name.value!==ST.name)$name.value=ST.name;
 const secs=PLAN&&PLAN.length||ST.songs.reduce((t,i)=>t+((INFO.get(i)||{}).secs||0),0),min=Math.round(secs/60);
 set(q('.mt-sum'),n?`${min<60?`${min} min`:`${Math.floor(min/60)} h ${min%60} min`} · ${many(n,'song')}`:'');
 q('.mt-un').hidden=!dirty();btn('undo').disabled=!PAST.length;btn('redo').disabled=!FUTURE.length;btn('copy').disabled=!n;btn('save').disabled=!dirty()||SAVING;
 btn('suggest').disabled=BUSY||all().length<2;btn('suggest').classList.toggle('sh-pri',all().length>1&&$add.hidden);  // (one filled button at a time)
 
 set(q('.mt-stat'),BUSY?'Working out an order':w?PAUSED?`${many(w,'song')} still to be read: reading is paused in Import`:`Reading ${many(w,'song')}`:PLAN&&(PLAN.notes||[]).length?upper(PLAN.notes.join('; ')):'');q('.mt-stat').title=w&&!BUSY?'Its tempo, bars, key and loudness are being worked out':q('.mt-stat').textContent;
 $list.innerHTML=!all().length?`<div class="mt-empty"><b>Whole songs, one running into the next</b><p>A Mixtape puts songs you own in an order where each joins the next, and lets you hear every join. Add a few songs, then press Suggest an order.</p><button class="sh-pri" data-mt="add">Add songs</button></div>`
  :`<div class="mt-songs">${ST.songs.map((id,x)=>songRow(id,x+1)+(x<n-1?joinRow(id,ST.songs[x+1]):'')).join('')||'<p class="mt-none">No song is in the order yet.</p>'}</div>
<div class="mt-aside${ST.aside.length?'':' mt-noaside'}"><div class="mt-sh"><b>Not placed</b><span>${ST.aside.length||''}</span><em>${ST.aside.length?'Drag one up to use it anyway':'Drop a song here to leave it out'}</em></div>${ST.aside.map(id=>songRow(id,null)).join('')}</div>`;
 $scroll.scrollTop=top;if(k){const e=q(k);if(e)e.focus({preventScroll:true})}
 const o=order();if(!o.includes(CUR)){const at0=Math.max(0,draw.i||0);CUR=o[Math.min(at0,o.length-1)]||null}draw.i=o.indexOf(CUR);
 if(HEAR&&!ST.songs.some((b,x)=>x&&pair(ST.songs[x-1],b)===HEAR.k))stop();
 lit();if(!$add.hidden)marks()}
function focusKey(){const e=document.activeElement;if(!e||!$list.contains(e))return '';const j=e.closest('[data-join]'),s=e.closest('[data-id]');
 return j?`[data-join="${j.dataset.join}"] ${e.matches('.mt-line')?'.mt-line':'.mt-play'}`:s?`[data-id="${s.dataset.id}"] ${e.matches('.mt-grip')?'.mt-grip':'.mt-x'}`:''}

// ---------- the selected join: its line, its pane, and what sounds
function lit(){el.querySelectorAll('.mt-join').forEach(r=>{const k=r.dataset.join,h=HEAR&&HEAR.k===k?HEAR.s:'';r.classList.toggle('mt-cur',k===CUR);r.classList.toggle('mt-on',h==='play');r.classList.toggle('mt-wait',h==='wait');r.classList.toggle('mt-err',h==='bad')});
 const [a,b]=(CUR||'').split('>');$list.querySelectorAll('.mt-song').forEach(r=>{r.classList.toggle('mt-sa',r.dataset.id===a);r.classList.toggle('mt-sb',r.dataset.id===b)});tape();look2();pane()}
const cap=id=>{const m=nameOf(id),s=SONGS.get(id);return `<i></i><b>${esc(m.title)}</b><span>${esc(m.artist)}</span>${s?`<span>${esc(tempoOf(s,' → '))}</span><span>${esc(keyOf(s,' → '))}</span>`:''}`};
function pane(){const k=CUR,j=JOINS.get(k);$pane.hidden=ST.songs.length<1||!$add.hidden;$pane.classList.toggle('mt-nojoin',!j);const h=HEAR&&HEAR.k===k?HEAR:null,s=h?h.s:'',v=VIEWS.get(k),f=h&&s==='play'?h:v;
 if(!j){set(q('.mt-ht b'),ST.songs.length<2?'Add another song to hear how the two join':all().some(waits)?'The joins show here as the songs are read':'Working out how they join');set(q('.mt-ht span'),'');return}
 const [a,b]=k.split('>').map(Number);['on','wait','err'].forEach(c=>$pane.classList.toggle('mt-'+c,s==={on:'play',wait:'wait',err:'bad'}[c]));
 html(q('.mt-ht b'),worded(j.word));set(q('.mt-ht span'),s==='bad'?h.why:s==='wait'?'Preparing the sound':viewBad?`No picture of it. ${viewBad}`:happens(j).filter((t,n)=>n!==1||!j.on).map((t,n)=>n?t:upper(t)).join(' · '));
 html(q('.mt-ca'),cap(a));html(q('.mt-cb'),cap(b));$pic.setAttribute('aria-label',`${nameOf(a).title} into ${nameOf(b).title}: ${j.word}, ${happens(j).join(', ')}`);
 btn('hear').title=s==='play'?'Stop (Space)':s==='wait'?'Being prepared: press to cancel':'Play this join (Space)';btn('hear').setAttribute('aria-label',btn('hear').title);btn('next').disabled=!nextOf(k);
 set(q('.mt-t'),f?`${at(s==='play'?h.a.currentTime:0)} / ${at(f.secs)}`:'');if(s!=='play'){PIC.at(null);TAPE.at(null)}
 q('.mt-kv').hidden=!(v&&[v.view.a,v.view.b].some(x=>x.voice&&x.voice.length));
 html(q('.mt-why'),(j.why||[]).map(w=>`<dt>${ABOUT[w.what]||esc(upper(w.what))}</dt><dd>${esc(upper(w.say))}</dd>`).join(''))}
const html=(e,h)=>{if(e.mtH!==h){e.mtH=h;e.innerHTML=h}};
let raf=0;
function tick(){cancelAnimationFrame(raf);if(!HEAR||HEAR.s!=='play')return;const t=HEAR.a.currentTime,j=LAID.joins.find(j=>j.k===HEAR.k);PIC.at(t);if(j)TAPE.at(j.from+(t-HEAR.over[0])*((j.to-j.from)/(HEAR.over[1]-HEAR.over[0]||1)||1));set(q('.mt-t'),`${at(t)} / ${at(HEAR.secs)}`);raf=requestAnimationFrame(tick)}

// ================= adding songs: every song there is =================
const PICK=new Map(),CAT={n:0,rows:[],total:0,more:false};let findT=0,lastRow=-1;
function addOpen(on){$add.hidden=!on;btn('add').setAttribute('aria-expanded',on);if(on){find(0);$q.focus();$q.select()}draw()}
async function find(offset){const n=++CAT.n;if(!offset)CAT.end=false;CAT.more=true;
 try{const r=await call(`songs?q=${encodeURIComponent($q.value.trim())}&offset=${offset}&n=200`);if(n!==CAT.n)return;
  CAT.rows=offset?CAT.rows.concat(r.songs):r.songs;CAT.total=r.total;CAT.end=!r.songs.length||CAT.rows.length>=r.total;CAT.more=false;r.songs.forEach(s=>INFO.set(s.id,s));
  const h=r.songs.map((s,k)=>`<div class="mt-pick${s.why?' mt-no':''}" role="option" tabindex="-1" data-k="${offset+k}"${s.why?' aria-disabled="true"':''}><i class="mt-tick">${I.check}</i><span class="mt-nm"><b>${esc(s.title||'Untitled')}</b><span>${esc([s.artist,s.album].filter(Boolean).join(' · '))}</span></span><em></em><span class="mt-c">${s.secs?at(s.secs):''}</span></div>`).join('');
  if(offset)$al.insertAdjacentHTML('beforeend',h);else{$al.innerHTML=h||`<p class="mt-none">${$q.value.trim()?'No song matches that.':'No songs are cataloged yet. Import, Your music folder adds them.'}</p>`;$al.scrollTop=0;lastRow=-1}marks()}
 catch(e){if(n!==CAT.n)return;CAT.more=false;$al.innerHTML=`<p class="mt-none">${esc(e.message)}</p><button class="mt-btn" data-mt="again">Try again</button>`}}
function marks(){const inn=new Set(ST.songs),out=new Set(ST.aside);$al.querySelectorAll('.mt-pick').forEach(r=>{const s=CAT.rows[+r.dataset.k];if(!s)return;const has=inn.has(s.id)||out.has(s.id),on=PICK.has(s.id);
  r.classList.toggle('mt-in',has);r.classList.toggle('mt-sel',on);r.setAttribute('aria-selected',on||has);set(r.querySelector('em'),has?(inn.has(s.id)?'In the list':'Not placed'):s.why?upper(s.why):s.ref?'Reference only':'')});
 set(q('.mt-an'),PICK.size?`${many(PICK.size,'song')} ticked`:CAT.total?many(CAT.total,'song'):'');btn('clear').hidden=!PICK.size;btn('put').disabled=!PICK.size;set(btn('put'),PICK.size?`Add ${many(PICK.size,'song')}`:'Add')}
function pickRow(k,range){const can=s=>s&&!s.why&&!ST.songs.includes(s.id)&&!ST.aside.includes(s.id),s=CAT.rows[k];if(!can(s))return;const on=!PICK.has(s.id);
 for(let x=range&&lastRow>=0?Math.min(lastRow,k):k,z=range&&lastRow>=0?Math.max(lastRow,k):k;x<=z;x++){const t=CAT.rows[x];if(can(t))on?PICK.set(t.id,t):PICK.delete(t.id)}lastRow=k;marks()}
function addPicked(){const ids=[...PICK.keys()].filter(i=>!all().includes(i));PICK.clear();ids.forEach(i=>{QUEUED.delete(i);TOLD.delete(i);STUCK.delete(i)});if(!change(()=>ST.songs.push(...ids))){marks();return}
 reading(true);$scroll.scrollTop=$scroll.scrollHeight}
$q.addEventListener('input',()=>{clearTimeout(findT);CAT.n++;findT=setTimeout(()=>find(0),140)});
$al.addEventListener('scroll',()=>{if(!CAT.more&&!CAT.end&&$al.scrollTop+$al.clientHeight>$al.scrollHeight-600)find(CAT.rows.length)});
$al.addEventListener('mousedown',e=>{if(e.shiftKey)e.preventDefault()});
$al.addEventListener('click',e=>{const r=e.target.closest('.mt-pick');if(r)pickRow(+r.dataset.k,e.shiftKey)});
$add.addEventListener('keydown',e=>{const r=e.target.closest('.mt-pick');if(e.key==='ArrowDown'||e.key==='ArrowUp'){const d=e.key==='ArrowDown',n=r?(d?r.nextElementSibling:r.previousElementSibling||$q):e.target===$q&&d?$al.querySelector('.mt-pick'):null;if(n){e.preventDefault();n.focus()}}
 else if(r&&(e.key===' '||e.key==='Enter')){e.preventDefault();pickRow(+r.dataset.k,e.shiftKey)}});

// ================= moving and removing =================
// where: 'songs' or 'aside', and the place in it, counted with the song still where it was
function move(id,where,k){const from=ST.songs.includes(id)?'songs':'aside',i=ST[from].indexOf(id);if(i<0||from===where&&(k===i||k===i+1))return;
 change(()=>{ST[from].splice(i,1);ST[where].splice(from===where&&k>i?k-1:k,0,id);if(where==='aside'&&from!=='aside')WHY[id]='You left it out';if(where==='songs')delete WHY[id]})}
const remove=id=>change(()=>{['songs','aside'].forEach(w=>{ST[w]=ST[w].filter(i=>i!==id)});delete ST.semis[id];delete WHY[id]});
let DRAG=null;
$list.addEventListener('pointerdown',e=>{const r=e.target.closest('.mt-song');if(!r||e.button||e.target.closest('.mt-x'))return;DRAG={id:+r.dataset.id,x:e.clientX,y:e.clientY,p:e.pointerId,on:false}});
window.addEventListener('pointermove',e=>{const d=DRAG;if(!d||e.pointerId!==d.p)return;d.cx=e.clientX;d.cy=e.clientY;
 if(!d.on){if(Math.hypot(e.clientX-d.x,e.clientY-d.y)<5)return;d.on=true;el.classList.add('mt-dragging');$list.querySelector(`[data-id="${d.id}"]`).classList.add('mt-lift');
  d.ghost=mk(`<div class="mt-ghost">${esc(nameOf(d.id).title)}</div>`);d.mark=mk('<i class="mt-mark"></i>');B.append(d.ghost);$list.append(d.mark);dragTick()}
 e.preventDefault();aim()});
function aim(){const d=DRAG;if(!d||!d.on)return;d.ghost.style.transform=`translate(${d.cx+14}px,${d.cy-12}px)`;
 const box=$list.getBoundingClientRect(),side=$list.querySelector('.mt-aside'),where=side&&d.cy>=side.getBoundingClientRect().top?'aside':'songs',rows=[...$list.querySelectorAll(`.mt-${where} .mt-song`)];
 let k=rows.findIndex(r=>{const b=r.getBoundingClientRect();return d.cy<b.top+b.height/2});if(k<0)k=rows.length;d.where=where;d.k=k;
 const head=$list.querySelector('.mt-sh'),y=rows[k]?rows[k].getBoundingClientRect().top-2:rows.length?rows[rows.length-1].getBoundingClientRect().bottom+1:where==='aside'?head.getBoundingClientRect().bottom+1:box.top+2;d.mark.style.top=y-box.top+'px'}
// near the edge the list goes on by itself
function dragTick(){const d=DRAG;if(!d||!d.on)return;const b=$scroll.getBoundingClientRect(),v=d.cy<b.top+40?d.cy-b.top-40:d.cy>b.bottom-40?d.cy-b.bottom+40:0;if(v){$scroll.scrollTop+=Math.max(-14,Math.min(14,v/3));aim()}requestAnimationFrame(dragTick)}
function dragEnd(drop){const d=DRAG;DRAG=null;if(!d||!d.on)return;d.ghost.remove();d.mark.remove();el.classList.remove('mt-dragging');$list.querySelectorAll('.mt-lift').forEach(r=>r.classList.remove('mt-lift'));
 const n=ASKED;if(drop)move(d.id,d.where,d.k);if(late&&n===ASKED)draw();late=false}
window.addEventListener('pointerup',e=>{if(DRAG&&e.pointerId===DRAG.p)dragEnd(true)});window.addEventListener('pointercancel',()=>dragEnd(false));window.addEventListener('blur',()=>dragEnd(false));

// ================= the name, saving, opening =================
let SAVING=false,thenSave=false;
const rename=()=>{const v=$name.value.trim();$name.value=v;if(v!==ST.name)change(()=>{ST.name=v})};
$name.addEventListener('blur',()=>{rename();thenSave=false});
$name.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();const s=thenSave;$name.blur();if(s&&ST.name)save()}else if(e.key==='Escape'){$name.value=ST.name;$name.blur()}});
// expected: the updated_at it replaces (null: a new one). Another Mixtape by that name, or a newer save of this one, is asked about
async function save(expected,then){if(SAVING)return;if(!ST.name){thenSave=true;$name.focus();toast('Name it, then press Enter to save it');return}
 const name=ST.name,mine=SAVED&&SAVED.name===name;if(expected===undefined)expected=mine?SAVED.at:null;
 SAVING=true;draw();const sent=J();
 try{const r=await call('save',{name,state:JSON.parse(sent),expected},true),old=SAVED&&!mine?SAVED.name:'';SAVED={name,at:r.updated_at,J:sent};say('');draft();toast(old?`Saved as “${name}”. “${old}” is still there`:`Saved “${name}”`);if(typeof then==='function')then()}
 catch(e){if(e.changed)say(mine?`“${name}” was saved somewhere else since you opened it.`:`There is already a Mixtape called “${name}”.`,[
   [mine?'Open that one':'Open it',()=>open(name)],['Save over it',async()=>{try{const x=(await call('list')).mixtapes.find(m=>m.name===name);say('');save(x?x.updated_at:null,then)}catch(e){say(e.message,[],true)}}],
   ['Save as a copy',async()=>{try{const l=(await call('list')).mixtapes.map(m=>m.name);let k=2;while(l.includes(`${name} ${k}`))k++;say('');change(()=>{ST.name=`${name} ${k}`});save(null,then)}catch(e){say(e.message,[],true)}}],['Cancel',()=>say('')]]);
  else say(`Not saved. ${e.message}`,[['Try again',()=>save(expected,then)],['Cancel',()=>say('')]],true)}
 SAVING=false;draw()}
// what is not saved is asked about before something else takes its place
function leaveThis(go){if(!dirty()||!all().length){go();return}
 say(`${ST.name?`“${ST.name}”`:'This Mixtape'} has changes that are not saved.`,[['Save',()=>{say('');save(undefined,go)}],['Discard them',()=>{say('');go()}],['Cancel',()=>say('')]])}
let opening=0;
async function open(name){const n=++opening;try{const r=await call('open',{name});if(n!==opening)return;put(r.state,{name,at:r.updated_at});if(ST.name!==name){ST.name=name;SAVED.J=J();draft();draw()}}catch(e){if(n===opening)say(`“${name}” did not open. ${e.message}`,[['Try again',()=>open(name)],['Cancel',()=>say('')]],true)}}
async function erase(name){const s=SAVED,now=J(),why=WHY;try{await call('delete',{name},true)}catch(e){say(`Not deleted. ${e.message}`,[],true);return}put({},null);
 const t=$('toast');clearTimeout(toast.t);t.innerHTML=`Deleted “${esc(name)}” <button id="mtback">Undo</button>`;t.hidden=false;toast.t=setTimeout(()=>t.hidden=true,10000);
 $('mtback').onclick=async()=>{t.hidden=true;try{const r=await call('save',{name,state:JSON.parse(s.J),expected:null},true);leaveThis(()=>{put(JSON.parse(now),{name,at:r.updated_at},why);SAVED.J=s.J;draft();draw()})}catch(e){say(`“${name}” did not come back. ${e.message}`,[],true)}}}
async function menu(b){if(b.getAttribute('aria-expanded')==='true'){closeMenu();return}let l=[],err='';try{l=(await call('list')).mixtapes}catch(e){err=e.message}if(!here())return;
 openMenu(b,[{t:'New Mixtape',act:()=>leaveThis(()=>{put({},null);$name.focus()})},{sep:1},{head:err||(l.length?'Open':'None saved yet')},...l.map(m=>({t:m.name,note:many(m.songs,'song'),on:!!SAVED&&SAVED.name===m.name,act:()=>leaveThis(()=>open(m.name))})),
  ...(SAVED?[{sep:1},{t:`Delete “${SAVED.name}”`,act:()=>erase(SAVED.name)}]:[])],{cls:'mt-files'})}
async function copy(){const t=[ST.name,...ST.songs.map((id,k)=>{const s=SONGS.get(id),m=nameOf(id);return `${k+1}. ${[m.artist,m.title].filter(Boolean).join(' - ')}${s?` · ${tempoOf(s,' to ')}${(s.tempo||{}).bpm?' bpm':''} · ${keyOf(s,' to ')}`:''}`})].filter(Boolean).join('\n');
 try{await navigator.clipboard.writeText(t)}catch(e){const a=mk('<textarea style="position:fixed;opacity:0"></textarea>');a.value=t;B.append(a);a.select();const ok=document.execCommand('copy');a.remove();if(!ok){toast('The browser did not allow copying');return}}toast('Running order copied')}

// ================= clicks and keys =================
const DO={menu,undo:()=>step(true),redo:()=>step(false),copy,save:()=>save(),suggest,add:()=>addOpen($add.hidden),shut:()=>addOpen(false),clear:()=>{PICK.clear();marks()},put:addPicked,again:()=>find(0),
 hear:()=>toggleJoin(CUR),closer:()=>PIC.closer(!PIC.near),next:()=>{const k=nextOf(CUR);if(k){play(k);show(k)}},play:b=>toggleJoin(b.closest('[data-join]').dataset.join),remove:b=>remove(+b.closest('[data-id]').dataset.id)};
el.addEventListener('click',e=>{const n=e.target.closest('[data-mtnote]');if(n){NOTE.acts[+n.dataset.mtnote][1]();return}
 const b=e.target.closest('[data-mt]');if(b){if(!b.disabled)DO[b.dataset.mt](b);return}const l=e.target.closest('.mt-line');if(l)pick(l.closest('[data-join]').dataset.join)});
$list.addEventListener('focusin',e=>{const j=e.target.matches('.mt-line:focus-visible')&&e.target.closest('[data-join]');if(j&&!HEAR&&CUR!==j.dataset.join)pick(j.dataset.join)});
const typing=t=>!!t&&(t.isContentEditable||/^(TEXTAREA|SELECT)$/.test(t.tagName)||t.tagName==='INPUT'&&!['checkbox','radio','button','range'].includes(t.type));
let spaceDown=false,clicked=null;  // clicked: the button the mouse pressed last. It keeps the focus, but Space is not for it (reached by Tab, it is)
window.addEventListener('pointerdown',e=>{clicked=e.target.closest&&e.target.closest('button')},true);
window.addEventListener('keydown',e=>{if(!here()||e.isComposing)return;const t=e.target,on=t.closest?s=>t.closest(s):()=>null,key=e.key.toLowerCase(),mod=e.metaKey||e.ctrlKey,own=()=>{e.preventDefault();e.stopImmediatePropagation()};
 if(on('.dock,.sh-menu,#modal')||$('khelp')&&!$('khelp').hidden)return;  // (the sketch at the foot, a menu and a dialog keep their own keys)
 if(typing(t)){if(mod&&key==='s')own();else if(key==='escape'&&t===$q){own();addOpen(false)}return}  // (⌘S there would save the sketch, or the web page)
 if(mod&&!e.altKey){if(key==='z'){own();step(!e.shiftKey)}else if(key==='s'&&!e.shiftKey){own();if(dirty())save();else toast(SAVED?'Already saved':'There is nothing to save yet')}return}
 if(key==='escape'){own();if(DRAG)dragEnd(false);else if(document.querySelector('.sh-menu'))closeMenu();else if(!$add.hidden)addOpen(false);else if(PIC.near)PIC.closer(false);return}
 if(e.key==='Tab')clicked=null;const up=e.key==='ArrowUp';if(up||e.key==='ArrowDown'){const g=on('.mt-grip');
  if(e.altKey&&g){own();const id=+g.closest('[data-id]').dataset.id,w=ST.songs.includes(id)?'songs':'aside',i=ST[w].indexOf(id);if(up?i:i<ST[w].length-1)move(id,w,up?i-1:i+2);return}
  if(mod||e.altKey||e.shiftKey||on('.mt-add'))return;own();walk(up?-1:1);return}
 if(e.altKey||e.shiftKey)return;
 if(e.key==='Enter'&&on('.mt-line')){own();pick(on('[data-join]').dataset.join);return}
 if(e.key===' '){if(on('.mt-add .mt-pick')||t.tagName==='BUTTON'&&t!==clicked&&!on('.mt-join'))return;own();spaceDown=true;if(!e.repeat&&CUR)toggleJoin(CUR)}},true);
window.addEventListener('keyup',e=>{if(e.key!==' '||!spaceDown)return;spaceDown=false;e.preventDefault();e.stopImmediatePropagation()},true);  // (a focused button would act on the release)

// ================= coming and going =================
let was=false;
function sync(){const now=here();if(now===was)return;was=now;el.hidden=!now;if(!now){clearTimeout(walkT);aheadN++;stop();letGo(()=>true);if(viewC)viewC.abort();viewC=null;dragEnd(false);closeMenu();return}know();draw();judge()}
new MutationObserver(sync).observe(B,{attributes:true,attributeFilter:['data-shp']});  // (the frame writes where it is there, whichever way it went)
sync();
SH.mixtape={get state(){return ST},get plan(){return PLAN},get hearing(){return HEAR},get current(){return CUR},get picture(){return PIC},get tape(){return TAPE}};  // (for the tests and the console)
})();
