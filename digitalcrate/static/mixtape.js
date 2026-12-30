// The Mixtape (docs/plans/mixtape.md, phase 1): whole songs in an order, and every join between two of them one click away.
// A place in the new layout only: shell.js loads this and has its button. The server judges and renders (/api/mixtape/…);
// this holds the order, its undo and its draft, and shows and plays one join at a time (its pictures: mixtape-view.js).
//
// ST is what is saved, what undo steps through and what every call sends: {v, name, songs, aside, joins, semis, limits}. Any
// change to it goes through change(), which asks for the plan again. PLAN is the last answer; one to an older question is dropped.
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH||!SH.show||!SH.mixPics||!SH.mixOrders||!SH.mixSound||!SH.mixLine||!window.BEAT1)return;
const {mk,I,at,upper,openMenu,closeMenu,placeOf,place}=SH,B=document.body;
{const css=document.createElement('link');css.rel='stylesheet';css.href='studio/mixtape.css';document.head.append(css)}
const wait=ms=>new Promise(r=>setTimeout(r,ms)),many=(n,w)=>`${n.toLocaleString()} ${w}${n===1?'':'s'}`,dec=x=>String(Math.round(x*10)/10);
const here=()=>placeOf()==='mixtape';

// ---------- the server. once: never sent again by itself (a save that arrived twice would look like someone else's)
async function call(path,body,once,signal){let r;const o=body?{method:'POST',body:JSON.stringify(body),signal}:undefined;for(let k=0;;k++){try{r=await fetch('api/mixtape/'+path,o);break}
  catch(e){if(signal&&signal.aborted)throw e;if(once||k>=2)throw new Error('The server did not answer.');await wait(400*3**k)}}
 let j=null;try{j=await r.json()}catch(e){}
 if(!r.ok||!j||j.error)throw Object.assign(new Error(j&&j.error?upper(String(j.error)):'The server could not do that.'),{changed:!!(j&&j.changed)});return j}

// What nobody waits for yet (the next join, the other styles, the place under the pointer) is asked for one at a time, whatever it is, and let finish: the server
// makes it to the end whether anyone still listens or not, so another beside it only takes the computer's time away from the sound. One that is not wanted
// any more by its turn is not asked for
let SPARE=Promise.resolve();
function spare(path,body,signal){const run=SPARE.then(()=>{if(signal&&signal.aborted)throw new Error('');return call(path,{...body,ahead:true})});SPARE=run.catch(()=>{});return run}
const elsewhere=()=>!!SH.sounds&&SH.sounds().some(x=>!x.startsWith('Mixtape'));   // (a mashup, a sketch or a sample sounds: nothing is made ahead beside it)

// ================= the state, its undo and its draft =================
const fill=s=>({v:1,name:'',songs:[],aside:[],joins:[],semis:{},apart:[],...s,limits:{tempo:4,key:1,mode:'meet',bpm:null,...(s&&s.limits)}});
let ST=fill(),WHY={},SAVED=null;      // WHY: {id: why it is in Not placed}; SAVED: {name, at, J}, the one on the server this came from
let PLAN=null,JOINS=new Map(),SONGS=new Map();
const INFO=new Map(),FACTS=new Map(),PAST=[],FUTURE=[];  // INFO: as the list of every song has them; FACTS: as they were last read
const J=()=>JSON.stringify(ST),all=()=>[...ST.songs,...ST.aside],pair=(a,b)=>`${a}>${b}`;
const dirty=()=>SAVED?J()!==SAVED.J:all().length>0;
const draft=()=>{try{localStorage.setItem('dcMixtape',JSON.stringify({st:ST,why:WHY,saved:SAVED,facts:ST.aside.map(i=>FACTS.get(i)).filter(Boolean)}))}catch(e){}};
const snap=()=>({s:J(),w:JSON.stringify(WHY)});
function settle(){REV++;draft();draw();judge()}
// one gesture, one step: f changes ST (and WHY); nothing happens if it left it as it was. tag: presses of one key close together are one gesture
let tagged='',taggedAt=0;
function change(f,tag=''){const was=snap(),t=performance.now();f();if(J()===was.s)return false;if(!tag||tag!==tagged||t-taggedAt>1200){PAST.push(was);if(PAST.length>100)PAST.shift()}tagged=tag;taggedAt=t;FUTURE.length=0;settle();return true}
function step(back){tagged='';GO=null;if($('mtoffer')){clearTimeout(toast.t);$('toast').hidden=true}   // (an Undo offered for what was just done is not for what is there now)
 const from=back?PAST:FUTURE,to=back?FUTURE:PAST;if(!from.length)return;if(from[from.length-1].beat){const x=from.pop();to.push(x);beatSet(x.beat,back?x.was:x.now).catch(e=>{from.push(to.pop());draw();toast(e.message)});return}
 if(from[from.length-1].count){const x=from.pop(),here={s:snap()};to.push({...x,...here.s});countSet(x.count,back?x.was:x.now,()=>{ST=fill(JSON.parse(x.s));WHY=JSON.parse(x.w)}).catch(e=>{to.pop();from.push(x);draw();toast(e.message)});return}
 if(from[from.length-1].key){const x=from.pop();to.push(x);keySet(x.key,back?x.was:x.now).catch(e=>{from.push(to.pop());draw();toast(e.message)});return}to.push(snap());const x=from.pop();ST=fill(JSON.parse(x.s));WHY=JSON.parse(x.w);know();settle();if(CUR)follow(CUR)}
// another Mixtape in place of this one: its undo starts anew
function put(state,saved,why={}){GO=null;LEFT.clear();TRIED.clear();TAKEN.clear();MENDED.clear();anyTempo();ST=fill(state);WHY=why;SAVED=saved&&{name:saved.name,at:saved.at,J:J()};PAST.length=FUTURE.length=0;PLAN=null;JOINS=new Map();SONGS=new Map();CUR=null;stop();say('');know();settle()}
try{const d=JSON.parse(localStorage.getItem('dcMixtape')||'null');if(d&&d.st){ST=fill(d.st);WHY=d.why||{};SAVED=d.saved||null;if(SAVED)SAVED.J=JSON.stringify(fill(JSON.parse(SAVED.J)));(d.facts||[]).forEach(s=>FACTS.set(s.track,s))}}catch(e){}
// the names of songs that came without them: a draft, a saved one
async function know(){const ids=[...new Set([...all(),...ST.apart.flat()])].filter(i=>!INFO.has(i));if(!ids.length)return;
 try{for(let k=0;k<ids.length;k+=200)(await call(`songs?ids=${ids.slice(k,k+200).join(',')}&n=200`)).songs.forEach(s=>INFO.set(s.id,s));draw()}catch(e){trouble(e)}}

// ================= the plan =================
let ASKED=0,REV=0,KNOWN=-1,BUSY=false,timer=0;  // ASKED: the newest question; REV: the joins may sound different since; KNOWN: the REV the plan is of
function judge(){const n=++ASKED;clearTimeout(timer);if(!ST.songs.length&&!ST.aside.length){PLAN=null;take({});return}
 timer=setTimeout(async()=>{try{const r=await call('plan',{state:ST});if(n===ASKED)take(r.plan)}catch(e){if(n===ASKED)trouble(e)}},30)}
function take(p){PLAN=p;KNOWN=REV;JOINS=new Map((p.joins||[]).map(j=>[pair(j.a,j.b),j]));if(WANT&&JOINS.has(WANT))CUR=WANT;WANT=null;SONGS=new Map((p.songs||[]).map(s=>[s.track,s]));if(HEAR&&HEAR.k===ALL&&HEAR.rev!==REV)followAll();
 SONGS.forEach((s,i)=>FACTS.set(i,s));(p.songs_aside||[]).forEach(s=>FACTS.set(s.track,s));all().forEach(i=>{const s=INFO.get(i);if(s&&!(p.waiting||[]).includes(i))s.read=true});
 (p.not_placed||[]).forEach(x=>{WHY[x.track]=x.say});if(NOTE.plan)say('');draw();reading();shapes();ahead();again();goOn()}
// While the server still asks for second opinions about beat 1 (p.asking) the plan is asked for again now and then, and nobody
// should notice but for the notes: when that is all that is new, only the notes are changed. Should a song have changed as well,
// the joins it is in are looked up again, and the rest is left as it is
let againT=0;
function again(){clearTimeout(againT);if(PLAN&&PLAN.asking&&here())againT=setTimeout(second,10000)}
async function second(){if(!here())return;const n=ASKED,r=REV,busy=()=>n!==ASKED||r!==REV||BUSY||DRAG||HAND||!here();if(busy()){again();return}
 try{const p=(await call('plan',{state:ST},true)).plan;if(busy()){again();return}
  const old=PLAN,bare=p=>JSON.stringify(p,(k,v)=>k==='beat1'||k==='asking'?undefined:v);PLAN=p;
  if(bare(p)===bare(old)){[...p.songs,...(p.songs_aside||[])].forEach(s=>{if(SONGS.has(s.track))SONGS.set(s.track,s);FACTS.set(s.track,s);el.querySelectorAll(`.mt-b1[data-song="${s.track}"]`).forEach(b=>noted(b,s))});const [a,b]=(CUR||'').split('>').map(Number);if(b){q('.mt-ca').mtH=cap(a);q('.mt-cb').mtH=cap(b)}}
  else{WAYS.clear();const j=x=>JSON.stringify(x),had=k=>JOINS.get(k),now=new Map(p.joins.map(x=>[pair(x.a,x.b),x])),o=order(),song=i=>j({...(p.songs.find(s=>s.track===i)),beat1:0})===j({...SONGS.get(i),beat1:0}),same=k=>j(had(k))===j(now.get(k));
   o.forEach((k,x)=>{if([k,o[x-1],o[x+1]].every(y=>!y||same(y))&&k.split('>').every(i=>song(+i)))return;const e=READY.get(k),v=VIEWS.get(k);if(e){READY.delete(k);if(e.s==='asked'&&e.early)e.ac.abort()}if(v)v.rev=-1});take(p)}
  checks();{const w=PANEL1.now&&PANEL1.now.walk;if(w){unsure().forEach(i=>{if(!w.ids.includes(i))w.ids.push(i)});PANEL1.count()}}draft()}
 catch(e){}  // (nothing anyone asked for: the next time will do)
 again()}
async function suggest(){if(BUSY||all().length<2)return;const n=++ASKED;clearTimeout(timer);BUSY='Working out an order';draw();
 try{const r=await call('suggest',{state:ST});BUSY=false;
  if(n!==ASKED){draw();toast('You changed the list meanwhile, so the suggested order was left out');return}
  const was=snap(),old=[ST.songs+'',ST.aside+''],near=l=>ST.joins.filter(j=>l.indexOf(j.a)>=0&&l[l.indexOf(j.a)+1]===j.b).length,mine=near(ST.songs);
  ST=fill({...r.state,name:ST.name,joins:ST.joins,...(ST.pins?{pins:ST.pins}:{})});WHY={};const kept=near(ST.songs),told=mine?`. ${kept?`Kept ${kept===mine?many(kept,'join'):`${kept} of ${many(mine,'join')}`}`:`Did not keep the ${many(mine,'join')}`} you changed`:'';
  if(J()!==was.s){PAST.push(was);if(PAST.length>100)PAST.shift();FUTURE.length=0;REV++}
  take(r.plan);draft();const k=ST.aside.length;
  const dear=(r.plan.asked||[]).find(x=>x.what==='pin'&&x.size==='big'),pin=dear?`. Pinning “${nameOf(dear.track).title}” costs the most: the joins would fit better without it`:'';
  toast(old[0]===ST.songs+''&&old[1]===ST.aside+''?`This is already the order it would suggest${told}${pin}`:`${many(ST.songs.length,'song')} in order${k?`, ${k} not placed`:''}${told}${pin}`)}
 catch(e){BUSY=false;draw();if(n===ASKED){trouble(e);judge()}}}
// every join made of the songs' parts and close on the one before (weave.py): one step with the songs picked for it, and each can still be shaped
// like any other. GO: they are in the list, and woven as they are read: the first FEW
// together, so that there is something to hear, then the others after them. done: those woven so far, whose places and joins stay; out: those that fit nowhere yet,
// tried again when more are read. sort: some are new to it, so an order comes first; J: the list as they left it
let GO=null;const FEW=3,FAR=7;   // %: how far a song may be sped up or slowed down in a weave, to start with (a join alone: 4, which is what no weave has set yet)
function weaveThese(ids,lim){const on=new Set(ids),sort=ids.some(i=>!ST.songs.includes(i)),had=ST.songs.filter(i=>on.has(i));anew(ids);
 const made=change(()=>{ST.songs.forEach(i=>{if(!on.has(i)){delete ST.semis[i];delete WHY[i]}});ST.songs=[...had,...ids.filter(i=>!had.includes(i))];ST.aside=ST.aside.filter(i=>!on.has(i));ids.forEach(i=>{delete WHY[i]});ST.limits={...ST.limits,...lim}});
 GO={sort,made,J:J(),done:new Set(),out:[]};say('');if(made)reading(true);draw();goOn()}
function goOn(){if(!GO||BUSY||KNOWN!==REV)return;const g=GO,left=ST.songs.some(waits),read=ST.songs.filter(i=>!waits(i)&&!failed(i));
 if(left&&(read.length<FEW||read.every(i=>g.done.has(i))))return;if(!left)GO=null;if(ST.songs.length>1)weave(g,left)}
async function weave(g,left){const n=++ASKED,was=snap();clearTimeout(timer);BUSY='Weaving';draw();
 try{let st=ST,out=[];const old=()=>{if(n===ASKED)return false;BUSY=false;draw();if(left)goOn();else toast('You changed the list meanwhile, so it was not woven');return true};
  const k=ST.songs.findIndex(i=>!g.done.has(i)),keep=k<0?ST.songs.length:k,stay=keep?{keep}:{},back=g.out.filter(i=>ST.aside.includes(i)),had=g.done.size;
  if(g.sort){const r=await call('suggest',{state:{...ST,songs:[...ST.songs,...back],aside:[]},...stay});if(old())return;out=r.plan.not_placed||[];st={...r.state,aside:[...r.state.aside,...ST.aside.filter(i=>!back.includes(i))]}}  // (those left out before stay out)
  const r=await call('weave',{state:st,...stay});if(old())return;BUSY=false;const of=r.state.songs.length-1;
  ST=fill({...r.state,name:ST.name});out.forEach(x=>{WHY[x.track]=x.say});if(J()!==was.s){if(!g.made||g.J!==was.s){PAST.push(was);if(PAST.length>100)PAST.shift()}FUTURE.length=0;REV++}
  g.made=true;g.J=J();g.done=new Set(r.plan.order);g.out=out.map(x=>x.track);take(r.plan);draft();if(CUR)follow(CUR);
  if(left){if(!had&&r.woven)toast(`The first ${many(g.done.size,'song')} are woven: play them while the rest is read`);return}
  if(of<1){say('Nothing here can be woven: no two of these songs have tempos that can meet.',[['OK',()=>say('')]]);return}
  const why=new Map();r.left.forEach(x=>why.set(x.say,[...(why.get(x.say)||[]),`“${nameOf(x.a).title}” into “${nameOf(x.b).title}”`]));
  const no=[...why].map(([w,l])=>`${l.length>3?`${l.slice(0,2).join(', ')} and ${l.length-2} more`:l.join(', ')}: ${w}`).join('. '),apart=out.length?`, ${many(out.length,'song')} not placed`:'';
  if(!no)toast((r.woven<of?`${r.woven} of ${many(of,'join')} woven`:'Woven from start to end')+apart);else say(`${r.woven?`${r.woven} of ${many(of,'join')} woven`:'Nothing here can be woven'}${apart}. Not ${no}.`,[...(!g.sort&&r.left.some(x=>/beats/.test(x.say))&&ST.songs.length>2?[['Suggest an order',()=>{say('');suggest()}]]:[]),['OK',()=>say('')]])}
 catch(e){BUSY=false;if(GO===g)GO=null;draw();if(n===ASKED){trouble(e);judge()}}}
const failed=id=>PLAN&&PLAN.failed&&PLAN.failed[id]||STUCK.has(id)&&'reading it did not finish'||(INFO.get(id)||{}).why||'';
const waits=id=>!failed(id)&&!SONGS.has(id)&&(PLAN&&(PLAN.waiting||[]).includes(id)||!!INFO.get(id)&&!INFO.get(id).read);

// ---------- songs still being read: asked for once each, then looked in on until none is left
const QUEUED=new Set(),TOLD=new Set(),STUCK=new Set();let poll=0,idle=0,PAUSED=false;
async function reading(first){const w=all().filter(waits),fresh=w.filter(i=>!QUEUED.has(i));
 if(fresh.length){fresh.forEach(i=>QUEUED.add(i));idle=0;try{await call('read',{ids:fresh,first:!!first})}catch(e){fresh.forEach(i=>QUEUED.delete(i));trouble(e);return}}
 if(w.length&&!poll&&here())poll=setTimeout(look,1000)}
// again, for songs that could not be read
function retry(ids){ids.forEach(i=>{STUCK.delete(i);TOLD.delete(i);QUEUED.delete(i);const s=INFO.get(i);if(s){s.why=null;s.read=false}if(PLAN){if(PLAN.failed)delete PLAN.failed[i];PLAN.waiting=[...(PLAN.waiting||[]).filter(x=>x!==i),i]}});draw();reading(true)}
async function look(){const w=()=>all().filter(waits);if(!here()||!w().length){poll=0;return}
 try{const r=await call('read');if(PAUSED!==!!r.paused){PAUSED=!!r.paused;draw()}const news=w().filter(i=>!TOLD.has(i)&&((r.done||[]).includes(i)||r.failed&&r.failed[i]));
  if(news.length){if(!BUSY){news.forEach(i=>TOLD.add(i));renew();judge()}idle=0}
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
// play, or bad with why); CUR: the join that is selected, shown and what the keys are on. ahead() has the current and the next one ready before they are asked for,
// and the other ways offered from this song into the next (others()). WAYS: what came of a join for a whole state, so that going from one way to another and back asks nothing
const FILES=new Map(),READY=new Map(),WAYS=new Map(),KEEP=14;let HEAR=null,CUR=null,turn=0,aheadT=0,aheadN=0;
SH.mixPlays=()=>!!HEAR&&HEAR.s==='play';   // (studio.js tells the server that something plays)
const order=()=>ST.songs.slice(1).map((b,k)=>pair(ST.songs[k],b)).filter(k=>JOINS.has(k));
const nextOf=k=>{const o=order();return o[o.indexOf(k)+1]};
const file=k=>{const e=READY.get(k);return e&&e.rev===REV&&e.s==='ready'?e:null};
function shelve(key,u){FILES.set(key,u);for(const [x,v] of FILES){if(FILES.size<=KEEP)break;if(HEAR&&HEAR.u===v||x===key)continue;FILES.delete(x);URL.revokeObjectURL(v);READY.forEach((e,k)=>{if(e.u===v)READY.delete(k)})}}
// the songs themselves are known otherwise than they were: what came before is of no use
let GEN=0;function renew(){REV++;GEN++;WAYS.clear()}
const wayOf=(k,joins)=>k+JSON.stringify({...ST,joins}),keepWay=(w,r)=>{WAYS.delete(w);WAYS.set(w,r);if(WAYS.size>40)WAYS.delete(WAYS.keys().next().value)};
async function fetched(r,signal){let u=FILES.get(r.key);if(u)FILES.delete(r.key);else{const f=await fetch(r.url,{signal}).catch(()=>null);if(!f||!f.ok)throw new Error('The audio of this join did not arrive.');const x=await f.blob();u=FILES.get(r.key)||URL.createObjectURL(x)}shelve(r.key,u);return u}
function prepare(k,early){const was=READY.get(k);if(was&&was.rev===REV&&was.s!=='bad'&&(early||was.s==='ready'||was.s==='asked'&&!was.early))return was.p;if(was&&was.s==='asked'&&was.rev!==REV)was.ac.abort();
 const [a,b]=k.split('>').map(Number),e={rev:REV,s:'asked',early:!!early,ac:new AbortController()};READY.set(k,e);
 e.p=(async()=>{const way=wayOf(k,ST.joins),had=WAYS.get(way),r=had&&FILES.has(had.key)?had:await (early?spare('preview',{state:ST,a,b},e.ac.signal):call('preview',{state:ST,a,b},false,e.ac.signal));if(!r.url){e.s='none';return e}
  const u=await fetched(r,e.ac.signal);if(e.rev===REV)keepWay(way,r);Object.assign(e,{s:'ready',u,secs:r.secs,over:r.over||[0,0],from:r.from,view:r.view});seen(k,e.rev,r);if(k===CUR)lit();return e})();
 e.p.catch(()=>{e.s='bad'});return e.p}
// a request nobody waits for any more is let go of: the browser keeps only a few open, and the plan needs one
const letGo=f=>READY.forEach((e,k)=>{if(e.s==='asked'&&f(e,k)){READY.delete(k);e.ac.abort()}});
function ahead(){clearTimeout(aheadT);aheadT=setTimeout(async()=>{const o=order();if(!here()||LINEUP||elsewhere()||!o.length||HEAR&&HEAR.k===ALL)return;const k=HEAR&&HEAR.k||(o.includes(CUR)?CUR:o[0]),two=[k,nextOf(k)],n=++aheadN;
 letGo((e,x)=>e.early&&(e.rev!==REV||!two.includes(x)));for(const x of two)if(x&&n===aheadN&&here()&&JOINS.has(x))await Promise.resolve(prepare(x,true)).catch(()=>{});if(n===aheadN)others(k)},250)}  // (one that fails says so when it is asked for)
// the other ways the row under the picture has from this song into the next, made while this one is heard
let OTHERS=null;
function others(k){const sig=k+REV;if(KNOWN!==REV||!JOINS.has(k)||OTHERS&&OTHERS.sig===sig)return;noOthers();const o=OTHERS=Object.assign(new AbortController(),{sig}),now=nowOf(k).blend,w=JOINS.get(k).ways,i=w?w.indexOf(nowOf(k).who):-1;if(i>=0)new Set([1,-1].map(d=>w[(i+d+w.length)%w.length])).forEach(x=>readied(k,asTake(k,x),o));waysOf(k).forEach(x=>{if(x!==now)readied(k,inWay(k,x),o)});if(JOINS.get(k).takes)readied(k,asTake(k,(nowOf(k).take||0)+1),o)}
async function readied(k,joins,o){const [a,b]=k.split('>').map(Number),way=wayOf(k,joins);if(WAYS.has(way)&&FILES.has(WAYS.get(way).key))return;
 try{const r=await spare('preview',{state:{...ST,joins},a,b},o.signal);if(!r.url)return;await fetched(r,o.signal);if(OTHERS===o)keepWay(way,r)}catch(e){}}
function noOthers(){if(OTHERS){OTHERS.abort();OTHERS=null}}
// ---------- its picture: asked for by itself, as it is there long before the sound; an answer with the sound brings it too
const VIEWS=new Map();let viewC=null,viewT=0,viewBad='';
function seen(k,rev,r){if(!r.view||rev!==REV&&VIEWS.has(k))return;   // (made before the last change and late: the picture doesn't go back to it)
 VIEWS.delete(k);VIEWS.set(k,{rev,k,key:r.key,view:r.view,secs:r.secs,over:r.over||[0,0],from:r.from});for(const x of VIEWS.keys()){if(VIEWS.size<=24)break;VIEWS.delete(x)}if(k===CUR)look2()}
function look2(){if(HAND)return;const k=CUR,v=VIEWS.get(k);viewBad='';if(!v){PIC.set(null)}else PIC.set(framed(v));DECK.paint();  // (of an older order: it stays until the new one is there)
 q('.mt-kb').hidden=!!(v&&v.view.lanes);q('.mt-kv').hidden=!(v&&!v.view.lanes&&[v.view.a,v.view.b].some(x=>x.voice&&x.voice.length));$pic.classList.toggle('mt-late',!v&&!!k);if(k&&(!v||v.rev!==REV)){if(viewC&&viewC.k===k&&viewC.rev===REV)return;if(viewC)viewC.abort();clearTimeout(viewT);const c=viewC=Object.assign(new AbortController(),{k,rev:REV});
  viewT=setTimeout(async()=>{if(!JOINS.has(k)||!here()||LINEUP&&!JOINS.get(k).hand){if(viewC===c)viewC=null;return}   // (in the Timeline only one made of parts needs its own picture)
   const [a,b]=k.split('>').map(Number);try{const r=await call('preview',{state:ST,a,b,view:true},false,c.signal);if(viewC===c)viewC=null;if(c.rev===REV)seen(k,c.rev,r)}
   catch(e){if(viewC===c)viewC=null;if(!c.signal.aborted&&k===CUR&&!VIEWS.has(k)){viewBad=e.message;pane()}}},40)}}
const framed=v=>{const j=JOINS.get(v.k)||{};return {...v,meet:j.tempo&&j.tempo.meet,bars:j.bars,clutter:j.clutter}};
function stop(){turn++;PANEL1.quiet();if(PASS)passEnd();if(!HEAR)return;const a=HEAR.a,k=HEAR.k;HEAR=null;LIVE.quiet();letGo((e,x)=>x===k&&!e.early);if(a){a.onended=a.onerror=null;a.pause()}lit()}
// everything else that sounds stops first (shell-playing.js)
const hush=()=>SH.stopAll();
// mid: from just before the middle of the transition, where one in stems is heard as it is named
const inMid=(over,t)=>{const n=nowOf(CUR).bars||16,[a,b]=over,at=u=>a+u*(b-a),s=at(3/8-1/n);return t!=null&&t>=s&&t<at(5/8-1.5/n)?t:Math.max(0,s)};
async function play(k,mid){
 hush();stop();const n=turn;if(!JOINS.has(k))return;CUR=k;HEAR={k,s:'wait'};lit();
 try{const e=await prepare(k);if(n!==turn)return;const a=new Audio(e.u);HEAR={k,s:'play',a,u:e.u,secs:e.secs,over:e.over,from:e.from,view:e.view};if(mid)a.currentTime=inMid(e.over);
  a.onended=()=>{if(n===turn)stop()};a.onerror=()=>{if(n===turn)bad(k,'This audio could not be played.')};lit();await a.play();tick();ahead()}
 catch(e){if(n===turn)bad(k,e.name==='NotAllowedError'?'It is ready: press play again.':e.message)}}
function bad(k,why){stop();READY.delete(k);HEAR={k,s:'bad',why};lit()}
// it was changed while it sounds: the old one goes on until the new one is there, which goes on from the same place of the music
let flow=0;
async function follow(k,mid){const h=HEAR,n=++flow;if(!h||h.k!==k||h.s==='bad')return;if(h.s==='wait'){play(k,mid);return}const live=()=>LIVE.on===h.a&&LIVE.sig===liveSig(k);if(live())LIVE.deck((entry(k)||{}).deck);h.next=true;pane();
 try{const e=await prepare(k);if(n!==flow||HEAR!==h)return;if(e.u===h.u||live()){if(live()){LIVE.deck((entry(k)||{}).deck);Object.assign(h,{over:e.over,from:e.from,view:e.view})}h.next=false;pane();return}const a=new Audio(e.u);await new Promise((ok,no)=>{a.onloadedmetadata=ok;a.onerror=()=>no(new Error('This audio could not be played.'))});if(n!==flow||HEAR!==h)return;
  const t0=SH.mixPics.across(h.view,e.view,h.a.currentTime);a.currentTime=Math.max(0,Math.min(e.secs-.1,mid?inMid(e.over,t0):t0));await a.play();if(n!==flow||HEAR!==h){a.pause();return}
  const t=turn;LIVE.quiet();h.a.onended=h.a.onerror=null;h.a.pause();HEAR={k,s:'play',a,u:e.u,secs:e.secs,over:e.over,from:e.from,view:e.view};a.onended=()=>{if(t===turn)stop()};a.onerror=()=>{if(t===turn)bad(k,'This audio could not be played.')};lit();tick()}
 catch(e){if(n===flow&&HEAR===h){h.next=false;pane();toast(`The change is not to be heard: ${e.message}`)}}}
// from a place in it (t: seconds, in the picture): the one that sounds goes there, another starts there
async function hearFrom(t){if(!CUR)return;if(HEAR&&HEAR.k===ALL&&HEAR.a){const v=PIC.data,j=HEAR.a.plan.joins.find(j=>pair(j.a,j.b)===CUR);if(v&&j){HEAR.a.currentTime=j.from+t-v.over[0];return}}if(!HEAR||HEAR.s!=='play')await play(CUR);if(HEAR&&HEAR.a)HEAR.a.currentTime=Math.max(0,SH.mixPics.across(PIC.data&&PIC.data.view,HEAR.view,t))}
const toggleJoin=k=>{if(HEAR&&HEAR.k===k&&HEAR.s!=='bad')stop();else play(k)};
{const _stop=stopAll;stopAll=function(){stop();return _stop.apply(this,arguments)}}  // anything else that starts to play stops the join
// ---------- all of it, from start to end or from any place (mixtape-sound.js). Changed while it plays, the old one goes on until the new one is there
const ALL='*';
// the same place in another layout of the Mixtape, by the joins both have. p, q: {length, joins [{a, b, from, to}]}
function carry(t,p,q){const at=new Map(q.joins.map(j=>[pair(j.a,j.b),j])),l=[[0,0]];p.joins.forEach(j=>{const k=at.get(pair(j.a,j.b));if(k)[[j.from,k.from],[j.to,k.to]].forEach(x=>{const y=l[l.length-1];if(x[0]>y[0]&&x[1]>y[1])l.push(x)})});const z=l[l.length-1];l.push([Math.max(p.length,z[0]+.01),Math.max(q.length,z[1]+.01)]);
 const n=Math.max(1,l.findIndex(x=>x[0]>=t)),[a,b]=[l[n-1],l[n]];return Math.max(0,Math.min(q.length,a[1]+(t-a[0])/(b[0]-a[0])*(b[1]-a[1])))}
const asked=async()=>{const state=JSON.parse(J());return [await call('whole',{state}),state]};
// STAND: the player of the Mixtape as it is, kept while it stays so: the next click has nothing to ask first
let STAND=null;
function soundOf(p,state){const of={state,songs:p.songs};return SH.mixSound.player(p,{piece:async(k,ahead)=>(await (ahead?spare:call)('whole',{...of,piece:k,key:p.pieces[k].key})).url,
 stretch:async(t,ahead)=>{const r=await (ahead?spare:call)('whole',{...of,from:+t.toFixed(3),secs:10});return r.url||r.dropped?r:null}})}
async function standing(){if(STAND&&STAND.rev===REV)return STAND;const rev=REV,[p,state]=await asked(),s={rev,a:soundOf(p,state)};if(rev===REV)STAND=s;return s}
function begin(h,a,n,rev){const on=()=>n===turn&&HEAR===h&&h.a===a;h.rev=rev;h.keys=a.plan.pieces.map(p=>p.key)+'';h.a=a;a.on={wait:w=>{if(on()){h.s=w?'wait':'play';lit();if(!w)tick()}},end:()=>{if(on())stop()},bad:e=>{if(on())badAll(e)}};a.loop=repeats(a.plan);
 h.r=FROM&&FROM.rev===rev?FROM.r:null;if(!h.r&&rev===REV)call('timeline',{state:JSON.parse(J())}).then(r=>{if(h.rev===rev&&r.songs)h.r=r}).catch(()=>{})}   // (where its songs lie: a change is followed by them)
function badAll(e){const t=HEAR&&HEAR.a?HEAR.a.currentTime:0;stop();say(e.message,[['Try again',()=>{say('');playAll(t)}],['OK',()=>say('')]],true)}
async function playAll(t=0){hush();stop();const n=turn;if(ST.songs.length<2)return;const h=HEAR={k:ALL,s:'wait'};lit();if(AC.state!=='running')AC.resume();
 try{const s=await standing();if(n!==turn)return;begin(h,s.a,n,s.rev);h.a.start(typeof t==='function'?t(h.a.plan):t)}catch(e){if(n===turn)badAll(e)}}
let flowAll=0;
async function followAll(){const h=HEAR,n=++flowAll,t=turn,rev=h.rev=REV;try{const [p,state]=await asked();if(n!==flowAll||HEAR!==h||!h.a)return;if(p.pieces.map(x=>x.key)+''===h.keys){STAND={rev,a:h.a};h.next=false;lit();return}h.next=true;lit();const old=h.a,a=soundOf(p,state);
  // it goes on with the same music, wherever that is now. In a stretch that repeats it stays: where that music is out of it, at the same place of it
  let r=null;if(h.r)try{r=await call('timeline',{state})}catch(e){}if(n!==flowAll||HEAR!==h)return;const l=old.loop,m=l&&l.map(x=>carry(x,old.plan,p)),to=x=>{const y=r&&bySong(x,h.r,r),z=carry(x,old.plan,p);return y==null||l&&x>=l[0]-.1&&x<l[1]&&!(y>=m[0]-.1&&y<m[1]-.1)?z:y};
  a.loop=m;if(!await a.take(old,to,()=>n===flowAll&&HEAR===h)){a.pause();return}h.next=false;old.on={};begin(h,a,t,rev);h.r=r;h.s=a.playing?'play':'wait';STAND={rev,a};lit();tick()}
 catch(e){if(n===flowAll&&HEAR===h){h.next=false;lit();toast(`The change is not to be heard: ${e.message}`)}}}
const laid=()=>({length:LAID.secs,joins:LAID.joins});
const toggleAll=()=>{if(HEAR&&HEAR.k===ALL)stop();else playAll()};
// from a place in the strip (its seconds)
const allFrom=t=>{if(HEAR&&HEAR.k===ALL&&HEAR.a)HEAR.a.currentTime=carry(t,laid(),HEAR.a.plan);else playAll(p=>carry(t,laid(),p))};

// ---------- saved as audio: one file, made in the background, shown in Finder when it is there
let SENT=null,sentT=0,sentN=0;
async function send(){if(SENT){try{await call('render',{stop:true},true)}catch(e){}sent();return}try{SENT=await call('render',{state:ST},true);sent()}catch(e){say(e.message,[['OK',()=>say('')]],true)}draw()}
async function sent(first){clearTimeout(sentT);const n=++sentN;try{const r=await call('render');if(n!==sentN)return;if(!r.id||first&&(r.path||r.fault)){SENT=null;return}SENT=r;if(r.path||r.fault){SENT=null;if(r.path)toast(`Saved as audio: ${r.name}`);else if(r.fault!=='stopped')say(`Not saved as audio: ${r.fault}.`,[['Try again',()=>{say('');send()}],['OK',()=>say('')]],true);else toast('Stopped. No file was made')}}catch(e){}
 draw();if(SENT)sentT=setTimeout(sent,800)}
// select another join; if one is sounding, the sound goes on with the one selected, once the walk pauses
let walkT=0;
function pick(k,slow){if(!JOINS.has(k)||k===CUR){show(k);return}const one=HEAR&&HEAR.k!==ALL,on=one&&HEAR.s!=='bad';if(one)stop();CUR=k;clearTimeout(walkT);
 if(on){HEAR={k,s:'wait'};const n=turn;walkT=setTimeout(()=>{if(n===turn&&here())play(k)},slow?180:0)}lit();show(k);ahead()}
function walk(d){const o=order();if(!o.length)return;const i=o.indexOf(CUR);pick(o[i<0?0:Math.max(0,Math.min(o.length-1,i+d))],true)}
function show(k){const r=el.querySelector(`[data-join="${k}"]`);if(!r)return;r.scrollIntoView({block:'nearest'});if($list.contains(document.activeElement))r.querySelector('.mt-line').focus({preventScroll:true})}

// ================= the place =================
const CHEV='<svg class="sh-dn" viewBox="0 0 8 8" width="8" height="8" aria-hidden="true"><path d="M1 2.4h6L4 6.4z" fill="currentColor"/></svg>';
const el=mk(`<section id="mixtape" class="mt" aria-label="Mixtape" hidden>
 <header class="mt-top mt-card"><div class="mt-head"><input id="mtname" class="mt-name" type="text" placeholder="Untitled" aria-label="Name of the Mixtape" title="Click to name it" spellcheck="false" autocomplete="off" maxlength="80"><button data-mt="menu" class="mt-ic" aria-haspopup="menu" title="Open, new, delete" aria-label="Open, new, delete">${CHEV}</button><span class="sh-well mt-views" role="radiogroup" aria-label="View"><button data-mt="vlist" role="radio" title="The songs in a list, and one transition at a time, large">Transitions</button><button data-mt="vline" role="radio" title="The whole mix from start to end: click anywhere to play from there">Timeline</button></span><span class="mt-sum"></span><span class="mt-fit" hidden></span><span class="mt-un" hidden>Unsaved</span><button data-mt="all" class="mt-btn mt-all" title="Play the whole Mixtape. Click the picture under it to start anywhere">${I.play}${I.stop}<i class="mt-spin"></i><b></b></button><span class="mt-at"></span><button data-mt="thisone" class="mt-btn mt-this" hidden></button><button data-mt="unloop" class="mt-btn mt-this" title="A stretch marked in the Timeline is played again and again. Click to stop repeating" hidden>Repeating: stop</button><button data-mt="check" class="mt-quiet mt-check" title="Songs whose first beat of the bar isn’t certain: listen to each for a moment, one after the other" hidden></button><span class="sh-sp"></span>
   <button data-mt="undo">Undo</button><button data-mt="redo">Redo</button><button data-mt="copy" title="Artist, title, tempo and key of each song">Copy as text</button><button data-mt="send" title="The whole Mixtape as one WAV file">Export audio</button><button data-mt="als" class="mt-btn" title="The whole Mixtape as an Ableton Live set: a track per song. It says what comes before it writes anything">Ableton…</button><button data-mt="save" class="mt-btn">Save</button></div>
  <div class="mt-note" role="alert" hidden></div><div class="mt-tape" role="img" aria-label="The whole Mixtape: every song as long as it plays, and where they overlap" hidden></div></header>
 <section class="mt-line2 mt-card" aria-label="Timeline" hidden></section>
 <div class="mt-body"><section class="mt-side mt-card" aria-label="The songs in order"><div class="mt-tools"><button data-mt="add" class="mt-btn" aria-expanded="false">Add songs</button><button data-mt="suggest" class="mt-btn">Suggest an order</button><button data-mt="orders" class="mt-btn" aria-expanded="false" title="Several orders of these songs, best first, to look at and hear before you choose">Other orders</button><button data-mt="weave" class="mt-btn" aria-haspopup="dialog" title="Pick songs whose tempos can meet. Each then runs under the next for long, parts of the one with parts of the other">Weave</button><span class="mt-stat" role="status"></span><button data-mt="wipe" class="mt-wipe" title="Take every song out of the list">Clear</button></div>
   <div class="mt-scroll"><div class="mt-list"></div></div></section>
  <section class="mt-pane mt-card" aria-label="The selected join" hidden><div class="mt-hd"><button data-mt="hear" class="mt-play mt-big">${I.play}${I.stop}<i class="mt-spin"></i></button><span class="mt-ways"><button data-mt="kind" class="mt-btn mt-kind" aria-expanded="false" aria-controls="mtkinds" title="Every way to go from one song into the next, to try one after the other"><b></b>${CHEV}</button><span class="mt-take" role="group"><button data-mt="takeb"><svg viewBox="0 0 9 10" width="9" height="10" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 1.5 2.5 5 6 8.5"/></svg></button><b></b><span class="mt-cells"></span><button data-mt="taken"><svg viewBox="0 0 9 10" width="9" height="10" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 1.5 6.5 5 3 8.5"/></svg></button></span><span class="mt-rank" role="status"></span></span>
    <span class="sh-sp"></span><button data-mt="bridge" class="mt-btn" title="Look for a song that joins well with both, to go between them" hidden>Find a bridge</button><button data-mt="fix" class="mt-btn" aria-haspopup="menu" title="Say what sounds wrong, and it is put right a step at a time">Fix${CHEV}</button><button data-mt="next" class="mt-txt" title="The next join">Next</button></div>
   <div class="mt-ht"><span class="mt-no"></span><b></b><span class="mt-say"></span><span class="mt-t"></span></div>
   <div class="mt-main"><div class="mt-kinds" id="mtkinds" role="radiogroup" aria-label="Kind of transition" hidden><div></div></div><div class="mt-mid"><div class="mt-cap mt-ca"></div><div class="mt-pic" role="group" aria-label=""></div><div class="mt-cap mt-cb"></div></div></div>
   <div class="mt-deck" role="group" aria-label="The controls of this transition" hidden><div class="mt-dauto"><button data-mt="rec" class="mt-ic mt-rec" aria-pressed="false" aria-label="Record" title="Record (R): it plays, and what you do to the controls meanwhile becomes their automation"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="currentColor"/></svg></button><button data-mt="reauto" class="mt-ic mt-re" aria-label="Re-enable automation" title="Re-enable automation: every control you moved goes on by itself again" disabled><svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5.6 2.4 2.6 5.4l3 3M2.8 5.4h7a3.6 3.6 0 0 1 0 7.2H8.6"/><circle cx="5.4" cy="12.6" r="1.7" fill="currentColor" stroke="none"/></svg></button></div><div class="mt-dset"></div></div>
   <div class="mt-foot"><button data-mt="why" class="mt-txt" aria-expanded="false">Why${CHEV}</button></div>
   <div class="mt-because" hidden><dl class="mt-why"></dl><div class="mt-key"><span class="mt-kb"><i class="mt-k1"></i><i class="mt-k2"></i><i class="mt-k3"></i>Low, mid, high</span><span><i class="mt-kf"></i>Faint: turned down</span><span class="mt-kv"><i></i>Singing</span></div></div></section>
  <aside class="mt-ords mt-card" aria-label="Other orders" hidden></aside>
  <aside class="mt-offers mt-card" aria-label="Songs that fit" hidden></aside>
  <aside class="mt-add mt-card" aria-label="Add songs" hidden><div class="mt-ah"><b>Add songs</b><span class="sh-sp"></span><button data-mt="shut" class="mt-ic" title="Close" aria-label="Close">${I.x}</button></div>
   <input id="mtq" type="search" placeholder="Search artist, album or title" aria-label="Search every song" autocomplete="off" spellcheck="false"><div class="mt-al" role="listbox" aria-multiselectable="true" aria-label="Every song"></div>
   <div class="mt-af"><span class="mt-an"></span><span class="sh-sp"></span><button data-mt="clear">Clear</button><button data-mt="put" class="sh-pri">Add</button></div></aside></div>
 <dialog class="mt-dlg mt-card" aria-labelledby="mtwt"><div class="mt-din"><div class="mt-ah"><b id="mtwt">Weave</b><span class="sh-sp"></span><button data-mt="wshut" class="mt-ic" title="Close" aria-label="Close">${I.x}</button></div>
  <div class="mt-bpm" role="group" aria-label="Tempo"><label><span>BPM</span><input id="mtbpm" data-slide type="range" min="60" max="180" step="1" value="120" title="The tempo the songs to weave are around"></label><output for="mtbpm"></output><button data-mt="anybpm" class="mt-ic" title="Any tempo" aria-label="Any tempo">${I.x}</button><label><span>±</span><input id="mtfar" data-slide type="range" min="0" max="15" step="0.5" value="${FAR}" title="How far from it a song may be, and so how much it may be sped up or slowed down to meet its neighbors"></label><output for="mtfar"></output><input id="mtkey" type="number" min="0" max="3" step="1" value="1" title="How far a song may be moved in key to fit its neighbors, in semitones"></div>
  <input id="mtwq" type="search" placeholder="Search artist, album or title" aria-label="Search the songs in this range" autocomplete="off" spellcheck="false"><div class="mt-al" role="listbox" aria-multiselectable="true" aria-label="Songs to weave"></div>
  <div class="mt-af"><span class="mt-an"></span><span class="sh-sp"></span><button data-mt="wall"></button><button data-mt="wnone">Clear</button><button data-mt="wgo" class="sh-pri">Weave</button></div></div></dialog></section>`);
place.append(el);
const q=s=>el.querySelector(s),$list=q('.mt-list'),$scroll=q('.mt-scroll'),$name=q('#mtname'),$note=q('.mt-note'),$add=q('.mt-add'),$q=q('#mtq'),$dlg=q('.mt-dlg'),$pane=q('.mt-pane'),$pic=q('.mt-pic'),$tape=q('.mt-tape'),$ords=q('.mt-ords'),btn=k=>q(`[data-mt=${k}]`);
// the songs to weave: around a tempo (AROUND.on; else of any), so far from it that two at the ends of the range still meet with neither moved further than that
const $bpm=q('#mtbpm'),$far=q('#mtfar'),$semi=q('#mtkey'),AROUND={on:false,his:false};SH.num($semi,{label:'Key ±'});
const around=()=>{if(!AROUND.on)return null;const f=1+$far.value/100;return[$bpm.value/f,$bpm.value*f]};
const set=(e,t)=>{if(e.textContent!==t)e.textContent=t};
const PIC=SH.mixPics.joinPic($pic,t=>hearFrom(t),()=>{const b=btn('closer');b.setAttribute('aria-pressed',PIC.near);b.setAttribute('aria-label',PIC.near?'Whole join':'Closer')},{can:()=>holds(CUR),turns:()=>turning(CUR),pace:b=>pace(b),says:p=>partSays(p),to:(...a)=>handTo(...a),drop:keep=>handDrop(keep)}),TAPE=SH.mixPics.tapePic($tape,k=>edit(k),t=>{if(ST.songs.length>1)allFrom(t)});

// closer: a glass on the picture, there while the pointer is
{const b=mk('<button data-mt="closer" class="mt-ic mt-zoom" aria-pressed="false" aria-label="Closer" title="Four bars over the whole width, to compare single hits, and back (or pinch, or Command and scroll)"><svg viewBox="0 0 14 14" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="6" cy="6" r="4"/><path d="M9.1 9.1 12.4 12.4"/></svg></button>');b.addEventListener('pointerdown',e=>e.stopPropagation());$pic.append(b)}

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
const biggest=j=>{const w=(j.why||[]).find(w=>w.what!=='apart'&&!(j.on&&w.what==='tempo'));return w?w.say.replace(/^\d+ (bars together|seconds to fade over)[;:,]? */,''):''};
const ABOUT={tempo:'Tempo',key:'Key',place:'Where they meet',energy:'Energy',tuning:'Tuning',style:'Style',bass:'Bass',limit:'Limit',thin:'Fullness',clutter:'Clash',clash:'Clash'};
// the four words, each with a mark of its own: two songs as two rings, one inside the other, crossing, touching, apart
const ring=(a,b,x='')=>`<svg class="mt-mk" viewBox="0 0 20 10" width="20" height="10" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="${a}" cy="5" r="3.6"/><circle cx="${b}" cy="5" r="3.6" ${x}/></g></svg>`;
const MARK={Easy:['easy',ring(9,11)],Works:['works',ring(7.5,12.5)],Rough:['rough',ring(6,14)],'Off the beat':['off',ring(4.6,15.4,'stroke-dasharray="1.8 1.6"')]};
const worded=w=>{const [c,m]=MARK[w]||['off',''];return `<b class="mt-word mt-${c}">${m}${esc(w)}</b>`};
// what is worth saying of a join in the list: only what is out of the ordinary
function unusual(j){const t=j.tempo||{},o=[],up=(SONGS.get(j.b)||{}).semis,say=x=>(j.why||[]).find(w=>w.what===x);if(!j.on)o.push(happens(j)[0].toLowerCase());else{if(j.bars&&j.bars<16)o.push(many(j.bars,'bar'));if(Math.max(Math.abs(t.change_a||0),Math.abs(t.change_b||0))>1)o.push(`meets at ${dec(t.meet)}`)}
 if(up)o.push(`${up>0?'+':''}${up}`);if(j.loop)o.push('loops to make room');if(/both sing\b/.test((say('place')||{}).say||''))o.push('both sing');if(say('thin'))o.push(say('thin').say.split(':')[0]);
 if(!o.length&&j.word!=='Easy')o.push(biggest(j));if(entry(pair(j.a,j.b))&&!j.who)o.push('changed by you');if(isApart(j.a,j.b))o.unshift('you keep these apart');return o}
// a key in a word or two, for the list
function keyShort(s){const k=s.key||{},n=x=>x&&x.name,a=n(k.start_was)||n(k.start),b=n(k.end_was)||n(k.end);if(k.unsure||!a&&!b)return 'Unclear';if(s.semis)return `${a||b} → ${n(k.start)||n(k.end)}`;return a&&b&&a!==b?`${a} / ${b}`:a||b}

const unsure=()=>all().filter(i=>{const s=SONGS.get(i)||FACTS.get(i);return !failed(i)&&!waits(i)&&s&&s.beat1&&s.beat1.sure===false});
const B1=[['Check beat 1','The first beat of its bars isn’t certain: listen for a moment and say'],['Beat 1','Listen to where its bars start, and move it if it is wrong']],sureOf=s=>+(s.beat1.sure!==false);
const NOBEAT=s=>`<button class="mt-quiet mt-setb mt-ask1" data-setbeat="${s.track}" title="Tap along or type its tempo, and hear whether it fits">Set the beat…</button>`,mineBeat=s=>(s.fixed||[]).includes('bpm');
const beatBtn=s=>!s.beat1&&s.tempo&&!s.tempo.bpm?NOBEAT(s):s.beat1?`<button class="mt-quiet mt-b1${sureOf(s)?'':' mt-ask1'}" data-mt="beat" data-song="${s.track}" title="${B1[sureOf(s)][1]}">${B1[sureOf(s)][0]}</button>`:'';
// the same button, told of news in place: it may have the focus, or a panel
function noted(b,s){if(!s.beat1)return;if(b.closest('.mt-cap'))b.hidden=!!sureOf(s);b.classList.toggle('mt-ask1',!sureOf(s));set(b,B1[sureOf(s)][0]);b.title=B1[sureOf(s)][1]}
const checks=()=>{const c=unsure().length;btn('check').hidden=c<2;set(btn('check'),c<2?'':`${c} songs to check`)};

// ---------- the list
const DOTS='<svg viewBox="0 0 16 4" width="14" height="4" aria-hidden="true"><g fill="currentColor"><circle cx="2" cy="2" r="1.5"/><circle cx="8" cy="2" r="1.5"/><circle cx="14" cy="2" r="1.5"/></g></svg>',PINNED={first:'Pinned first',last:'Pinned last',here:'Pinned here'},pinOf=id=>(ST.pins||{})[id];
const X=`<button class="mt-ic mt-x" data-mt="remove" title="Remove" aria-label="Remove">${I.x}</button>`;
function songRow(id,n){const s=n==null&&FACTS.has(id)?own(FACTS.get(id)):SONGS.get(id),f=failed(id),m=nameOf(id),i=INFO.get(id)||{},d=s&&s.duration||i.secs,w=!f&&waits(id),t=s&&s.tempo||{},p=SHAPES.get(id),h=HEARD.get(id)||[0,n==null?0:1e9];
 const cant=f?`Can’t be used: ${esc(f)} <button class="mt-again" data-mt="retry">Try again</button>`:n==null&&!w?esc(upper(WHY[id]||'Press Suggest an order to see why')):'';
 return `<div class="mt-song${f?' mt-failed':''}" data-id="${id}"><button class="mt-grip" title="Drag to another place (Option-Up or Down moves it)" aria-label="Move ${esc(m.title)}">${I.grip}</button><span class="mt-n">${n??''}</span>
<span class="mt-nm"><b title="${esc(m.title)}">${esc(m.title)}</b><span class="mt-by"><span>${pinOf(id)?`<em title="Suggest an order keeps it there">${PINNED[pinOf(id)]}</em>${m.artist||i.ref?' · ':''}`:''}${esc(m.artist)}${i.ref?`${m.artist?' · ':''}<em title="Marked as a reference: used here, never sampled">Reference</em>`:''}</span>${s?beatBtn(s):''}</span></span><span class="mt-wv">${p?SH.mixPics.small(p,h[0],h[1]):''}</span>
<span class="mt-c">${d?at(d):''}</span>${w?'<span class="mt-w8">Reading</span>':s?`<span class="mt-c" title="${t.bpm?'Tempo':'No steady beat'}">${t.bpm?tempoOf(s,' → '):'–'}</span><span class="mt-k" title="${esc(s.semis?upper(s.say||''):keyOf(s,' to '))}">${esc(keyShort(s))}</span>`:'<span></span><span></span>'}<span class="mt-do">${n!=null&&ST.songs.length>1&&!w?`<button class="mt-swap" data-mt="swap" title="Songs that would fit in its place. Hear them first">Swap</button>`:''}<span><button class="mt-ic mt-dots" data-mt="facts" data-song="${id}" aria-haspopup="menu" title="Its key, tempo and beat 1, and where Suggest an order keeps it" aria-label="More about ${esc(m.title)}">${DOTS}</button>${X}</span></span>${cant?`<span class="mt-cant">${cant}</span>`:''}</div>`}
function joinRow(a,b){const k=pair(a,b),j=JOINS.get(k);
 if(!j){const w=[a,b].some(i=>failed(i)||waits(i));return `<div class="mt-gap">${w||NOTE.plan?'':'Working out how they join'}</div>`}
 const u=unusual(j);return `<div class="mt-join mt-j${(MARK[j.word]||['off'])[0]}" data-join="${k}"><button class="mt-play" data-mt="play" title="Play or stop this join" aria-label="Play or stop this join">${I.play}${I.stop}<i class="mt-spin"></i></button>
<div class="mt-line" role="button" tabindex="0" title="${esc(happens(j).map((t,n)=>n?t:upper(t)).join(', '))}. Left and Right move it by four bars, with Option by one; with Shift they make it shorter or longer">${worded(j.word)}${j.who?`${minis(j.who)}<span class="mt-rk">${rankOf(k,j)}</span>`:''}<span class="mt-what">${esc(u.join(' · '))}</span></div><button class="mt-edit" data-mt="edit" title="Change where it starts, how long it is and its style">Edit</button></div>`}
// where each song lies in the whole, near enough for a picture: laid end to end, over the joins the plan has
const HEARD=new Map();  // {id: [from, to], the seconds of the song that are played}
function layOut(L=ST.songs){const own=L===ST.songs;if(own)HEARD.clear();const out={songs:[],joins:[],tempo:[]};let t=0,pre=null;L.forEach((id,x)=>{if(failed(id)){pre=null;return}const s=SONGS.get(id),d=s&&s.duration||(INFO.get(id)||{}).secs||0,j=JOINS.get(pair(id,L[x+1])),bpm=s&&(s.tempo.played||s.tempo.bpm)||null;
  const lap=j=>j.on&&j.tempo.meet?(j.bars||0)*(s&&s.tempo.meter||4)*60/j.tempo.meet:j.secs||0,a=pre?pre.into||0:0,n=j?lap(j):0,b=Math.max(a+1,j&&j.out_s!=null?Math.min(d,j.out_s+n):d),from=pre?pre.from:t,to=from+b-a;
  if(own)HEARD.set(id,[a,b]);out.songs.push({id,title:nameOf(id).title,from,to,a,b,bpm});const m=pre?pre.to:from,e=j?Math.max(m,to-n):to;if(pre&&!pre.j.on)out.tempo.push([m,null]);out.tempo.push([Math.min(m,e),bpm],[e,bpm]);
  if(j){pre={j,from:to-n,to,into:j.into_s};out.joins.push({k:pair(j.a,j.b),a:j.a,b:j.b,from:to-n,to,word:j.word,say:`${nameOf(j.a).title} into ${nameOf(j.b).title}, ${j.word}`});if(j.on&&j.tempo.meet)out.tempo.push([to-n,j.tempo.meet],[to,j.tempo.meet])}else{pre=null;out.tempo.push([to,null])}t=to});
 out.secs=t;return out}
let LAID={songs:[],joins:[]};
function tape(){if(LOOK)return;   // (another order is looked at: that is what the strip shows)
 const on=ST.songs.length>2&&!LINEUP;$tape.hidden=!on;if(!on)return;const [a,b]=(CUR||'').split('>').map(Number);LAID.songs.forEach(s=>{s.shape=SHAPES.get(s.id);s.hue=s.id===a?'a':s.id===b?'b':''});LAID.joins.forEach(j=>j.cur=j.k===CUR);TAPE.set(LAID)}
let late=false;  // something to draw came during a drag
function draw(){if(DRAG&&DRAG.on){late=true;return}LAID=layOut();el.classList.toggle('mt-blank',!all().length);
 const n=ST.songs.length,w=all().filter(waits).length,k=focusKey(),top=$scroll.scrollTop;
 if(document.activeElement!==$name&&$name.value!==ST.name)$name.value=ST.name;
 const secs=PLAN&&PLAN.length||ST.songs.reduce((t,i)=>t+((INFO.get(i)||{}).secs||0),0),min=Math.round(secs/60);
 set(q('.mt-sum'),n?`${min<60?`${min} min`:`${Math.floor(min/60)} h ${min%60} min`} · ${many(n,'song')}`:'');
 q('.mt-un').hidden=!dirty();btn('undo').disabled=!PAST.length;btn('redo').disabled=!FUTURE.length;btn('copy').disabled=!n;btn('save').disabled=!dirty()||SAVING;
 checks();
 const fit=PLAN&&KNOWN===REV?PLAN.fit:null;q('.mt-fit').hidden=fit==null;if(fit!=null){set(q('.mt-fit'),`Fit ${fit}`);q('.mt-fit').title=ORD.SURE}
 btn('orders').disabled=!!BUSY||all().length<2;
 btn('weave').disabled=!!BUSY;btn('wipe').hidden=!all().length;btn('all').disabled=n<2;{const e=btn('als');e.disabled=n<2&&!ALS.now;set(e,ALS.label);e.classList.toggle('mt-abl',!ALS.now)}const e=btn('send');e.disabled=n<2&&!SENT;set(e,SENT?`Exporting ${Math.min(SENT.done+1,SENT.of)} of ${SENT.of}: stop`:'Export audio');
 btn('suggest').disabled=!!BUSY||all().length<2;btn('suggest').classList.toggle('sh-pri',all().length>1&&$add.hidden&&!ORD.on&&!OFFERS.on);  // (one filled button at a time)
 
 set(q('.mt-stat'),BUSY?BUSY:w?PAUSED?`${many(w,'song')} still to be read: reading is paused in Import`:GO&&GO.done.size?`Reading ${w} more`:`Reading ${many(w,'song')}${GO?', then weaving':''}`:PLAN&&(PLAN.notes||[]).length?upper(PLAN.notes.join('; ')):'');q('.mt-stat').title=w&&!BUSY?'Its tempo, bars, key and loudness are being worked out':q('.mt-stat').textContent;
 $list.innerHTML=!all().length?`<div class="mt-empty"><b>Whole songs, one running into the next</b><p>A Mixtape puts songs you own in an order where each joins the next, and lets you hear every join. Add a few songs, then press Suggest an order. Or press Weave, and pick them by tempo.</p><button class="sh-pri" data-mt="add">Add songs</button></div>`
  :`<div class="mt-songs">${ST.songs.map((id,x)=>songRow(id,x+1)+(x<n-1?joinRow(id,ST.songs[x+1]):'')).join('')||'<p class="mt-none">No song is in the order yet.</p>'}</div>
<div class="mt-aside${ST.aside.length?'':' mt-noaside'}"><div class="mt-sh"><b>Not placed</b><span>${ST.aside.length||''}</span><em>${ST.aside.length?'Drag one up to use it anyway':'Drop a song here to leave it out'}</em></div>${ST.aside.map(id=>songRow(id,null)).join('')}</div>`;
 $scroll.scrollTop=top;if(k){const e=q(k);if(e)e.focus({preventScroll:true})}
 const o=order();if(!o.includes(CUR)){const at0=Math.max(0,draw.i||0);CUR=o[Math.min(at0,o.length-1)]||null}draw.i=o.indexOf(CUR);
 if(HEAR&&!HEAR.order&&(HEAR.k===ALL?n<2:!ST.songs.some((b,x)=>x&&pair(ST.songs[x-1],b)===HEAR.k)))stop();
 lit();if(!$add.hidden)ADD.marks();PANEL1.place();ORD.news();OFFERS.news();if(LOOK)faint()}
// another order, looked at and not taken: the songs and the strip as they would be, faint, but for those that move. LOOK {songs, aside, moved}
let LOOK=null;
function peek(o){const was=LOOK;LOOK=o;el.classList.toggle('mt-look',!!o);if(o)faint();else if(was)draw()}
function faint(){const o=LOOK,top=$scroll.scrollTop,gap=(a,b)=>JOINS.has(pair(a,b))?joinRow(a,b):'<div class="mt-gap"></div>';$list.innerHTML=`<div class="mt-songs">${o.songs.map((id,x)=>songRow(id,x+1)+(x<o.songs.length-1?gap(id,o.songs[x+1]):'')).join('')}</div>${o.aside.length?`<div class="mt-aside"><div class="mt-sh"><b>Not placed</b><span>${o.aside.length}</span></div>${o.aside.map(id=>songRow(id,null)).join('')}</div>`:''}`;
 $list.querySelectorAll('.mt-song').forEach(r=>r.classList.toggle('mt-moved',o.moved.has(+r.dataset.id)));$scroll.scrollTop=top;if($tape.hidden)return;const L=layOut(o.songs);L.songs.forEach(s=>{s.shape=SHAPES.get(s.id);s.hue=o.moved.has(s.id)?'b':''});TAPE.set(L);TAPE.at(null)}
// ---------- the other orders (mixtape-orders.js), in the place of the join while they are open
const ORD=SH.mixOrders({box:$ords,state:()=>ST,call:(p,b)=>call(p,b),nameOf,mark:w=>`<b class="mt-word mt-${(MARK[w]||['off'])[0]}">${esc(w)}</b>`,look:peek,hearing:()=>HEAR,readable:()=>all().filter(i=>!waits(i)&&!failed(i)).length>1,
 use:o=>{if(change(()=>{ST.songs=[...o.songs];ST.aside=[...o.aside];ST.songs.forEach(i=>{delete WHY[i]})})){const now=J();offer('This is the order now','Undo',()=>{if(J()===now)step(true)})}},hear:hearWeakest});
function ordersOpen(on){if(on&&!$add.hidden)addOpen(false);if(on)OFFERS.open(null);btn('orders').setAttribute('aria-expanded',on);ORD.open(on);draw()}
// a transition of an order that is not taken (its weakest; an offer's): made for it alone, and nothing of the list changes
function hearWeakest(o){return hearOf(o,o.weakest,o.songs+'')}
async function hearOf(o,{a,b},id){if(HEAR&&HEAR.order===id){stop();return}hush();stop();const n=turn,k=pair(a,b);HEAR={k,s:'wait',order:id};lit();
 try{const r=await call('preview',{state:{...ST,songs:o.songs,aside:o.aside},a,b});if(n!==turn)return;const u=await fetched(r);if(n!==turn)return;const s=new Audio(u);HEAR={k,s:'play',a:s,u,secs:r.secs,over:r.over||[0,0],from:r.from,view:r.view,order:id};s.onended=()=>{if(n===turn)stop()};s.onerror=()=>{if(n===turn){stop();toast('This audio could not be played.')}};lit();await s.play()}
 catch(e){if(n===turn){stop();toast(e.message)}}}
// ---------- the whole of it as a Live set: static/mixtape-set.js
const ALS=SH.mixSet({state:()=>ST,call:(p,b,once)=>call(p,b,once),nameOf,styleOf:b=>(STYLES[b]||[b])[0],say:(...a)=>say(...a),draw:()=>draw()});el.append(ALS.box);
// ---------- songs that could go in (mixtape-offers.js): in a song's place, or between two that don't join well
const OFFERS=SH.mixOffers({box:q('.mt-offers'),state:()=>ST,call:(p,b)=>call(p,b),nameOf,mark:w=>`<b class="mt-word mt-${(MARK[w]||['off'])[0]}">${esc(w)}</b>`,hear:(o,j,id)=>{learn(o);hearOf(o,j,id)},hearing:()=>HEAR,shut:()=>offersOpen(null),
 take:(o,{id})=>{if(HEAR&&HEAR.order)stop();learn(o);WANT=pair(o.joins[0].a,o.joins[0].b);const was=id!=null&&nameOf(id).title;
  if(!change(()=>{ST.songs=[...o.songs];ST.aside=[...o.aside];ST.songs.forEach(i=>{delete WHY[i]});if(id!=null){WHY[id]=`You swapped it for “${o.title}”`;unpin(id)}}))return;offersOpen(null);const now=J();offer(id!=null?`“${o.title}” is in, “${was}” is under Not placed`:`“${o.title}” is between the two`,'Undo',()=>{if(J()===now)step(true)})}});
const learn=o=>{if(!INFO.has(o.track))INFO.set(o.track,{id:o.track,artist:o.artist,title:o.title,secs:o.secs,bpm:o.bpm,ref:o.ref,read:true})};
function offersOpen(x){if(!x&&HEAR&&String(HEAR.order||'').startsWith('offer '))stop();if(x){if(!$add.hidden)addOpen(false);if(ORD.on)ordersOpen(false);if(LINEUP)viewTo(false)}OFFERS.open(x);draw()}
let WANT=null;  // (a join to select once the plan has it)
function focusKey(){const e=document.activeElement;if(!e||!$list.contains(e))return '';const j=e.closest('[data-join]'),s=e.closest('[data-id]');
 return j?`[data-join="${j.dataset.join}"] ${e.matches('.mt-line')?'.mt-line':'.mt-play'}`:s?`[data-id="${s.dataset.id}"] ${e.matches('.mt-grip')?'.mt-grip':e.matches('.mt-b1')?'.mt-b1':e.matches('.mt-setb')?'.mt-setb':e.matches('.mt-swap')?'.mt-swap':e.matches('.mt-dots')?'.mt-dots':'.mt-x'}`:''}

// ---------- the selected join: its line, its pane, and what sounds
function lit(){ORD.marks();OFFERS.marks();el.querySelectorAll('.mt-join').forEach(r=>{const k=r.dataset.join,h=HEAR&&HEAR.k===k?HEAR.s:'';r.classList.toggle('mt-cur',k===CUR);r.classList.toggle('mt-on',h==='play');r.classList.toggle('mt-wait',h==='wait');r.classList.toggle('mt-err',h==='bad')});
 const [a,b]=(CUR||'').split('>');$list.querySelectorAll('.mt-song').forEach(r=>{r.classList.toggle('mt-sa',r.dataset.id===a);r.classList.toggle('mt-sb',r.dataset.id===b)});const h=HEAR&&HEAR.k===ALL?HEAR:null,e=btn('all');['on','wait'].forEach(c=>e.classList.toggle('mt-'+c,!!h&&h.s===(c==='on'?'play':'wait')));set(e.querySelector('b'),!h?'Play all':h.s==='wait'?'Preparing':'Stop');if(!h)set(q('.mt-at'),'');else set(q('.mt-at'),h.a?`${at(h.a.currentTime)} / ${at(h.a.plan.length)}${h.next?' · preparing the change':''}`:'');if(!h)btn('thisone').hidden=true;tape();if(LINEUP)lineUp();look2();pane()}
const cap=id=>{const m=nameOf(id),s=SONGS.get(id);return `<i></i><b>${esc(m.title)}</b><span>${esc(m.artist)}</span>${s?`<button class="mt-quiet mt-facts" data-mt="facts" data-song="${id}" aria-haspopup="menu" title="${esc(keyOf(s,' to '))}${yourKey(s)?', as you corrected it':''}. Click to correct the key, the tempo or beat 1, or to keep it in its place">${esc([tempoOf(s,' → '),keyShort(s).replace('Unclear','Key unclear')].filter(Boolean).join(' · '))}${CHEV}</button>${beatBtn(s).replace('data-mt=',`${s.beat1&&sureOf(s)?'hidden ':''}data-mt=`)}`:''}`};
function pane(){const k=CUR,j=JOINS.get(k);$pane.hidden=ST.songs.length<1||!$add.hidden||ORD.on||OFFERS.on;const o=order();set(q('.mt-no'),j?`Transition ${o.indexOf(k)+1} of ${o.length}`:'');$pane.classList.toggle('mt-nojoin',!j);const h=HEAR&&HEAR.k===k?HEAR:null,s=h?h.s:'',v=VIEWS.get(k),f=h&&s==='play'?h:v;
 if(!j){set(q('.mt-say'),'');set(q('.mt-t'),'');set(q('.mt-ht b'),ST.songs.length<2?'Add another song to hear how the two join':all().some(waits)?'The joins show here as the songs are read':'Working out how they join');q('.mt-ht b').mtH=null;return}
 const [a,b]=k.split('>').map(Number);['on','wait','err'].forEach(c=>$pane.classList.toggle('mt-'+c,s==={on:'play',wait:'wait',err:'bad'}[c]));
 html(q('.mt-ht b'),worded(j.word));doing=s==='bad'?h.why:s==='wait'?'Preparing the sound':h&&h.next?'Preparing the change':viewBad?`No picture of it. ${viewBad}`:'';
 html(q('.mt-ca'),cap(a));html(q('.mt-cb'),cap(b));$pic.setAttribute('aria-label',`${nameOf(a).title} into ${nameOf(b).title}: ${j.word}, ${happens(j).join(', ')}`);
 btn('hear').title=s==='play'?'Stop (Space)':s==='wait'?'Being prepared: press to cancel':'Play this join (Space)';btn('hear').setAttribute('aria-label',btn('hear').title);btn('next').disabled=!nextOf(k);btn('bridge').hidden=!/^(Rough|Off the beat)$/.test(j.word);
 set(q('.mt-t'),f?`${at(s==='play'?h.a.currentTime:0)} / ${at(f.secs)}`:'');if(s!=='play'&&!(HEAR&&HEAR.k===ALL)){PIC.at(null);TAPE.at(null)}
 shaping(k,j);const clash=j.clutter&&j.clutter.what!=='voices'&&!(j.why||[]).some(w=>/^cl(utter|ash)$/.test(w.what))?[{what:'clutter',say:`the chords of the two songs clash from bar ${Math.floor(j.clutter.from)+1} to ${Math.ceil(j.clutter.to)} of the join`}]:[];
 html(q('.mt-why'),`<dt>What happens</dt><dd>${esc(happens(j).filter((t,n)=>n!==1||!j.on).map((t,n)=>n?t:upper(t)).join(' · '))}</dd>`+[...(j.why||[]).filter(w=>w.what!=='apart'),...clash].map(w=>`<dt>${ABOUT[w.what]||esc(upper(w.what))}</dt><dd>${esc(upper(w.say))}</dd>`).join(''))}
let doing='';  // what is going on with it, while something is: said in the place of the reason
const html=(e,h)=>{if(e.mtH!==h){e.mtH=h;e.innerHTML=h}};
let raf=0;
function tick(){cancelAnimationFrame(raf);if(PASS)passOn();DECK.paint();if(!HEAR||HEAR.s!=='play'||HEAR.order||!here())return;if(HEAR.k===ALL){tickAll(HEAR);raf=requestAnimationFrame(tick);return}const t=HEAR.a.currentTime,j=LAID.joins.find(j=>j.k===HEAR.k);if(LINEUP){const j=lined().joins.find(j=>pair(j.a,j.b)===HEAR.k);if(j)LINE.at(Math.max(0,j.from+t-HEAR.over[0]));raf=requestAnimationFrame(tick);return}PIC.at(SH.mixPics.across(HEAR.view,PIC.data&&PIC.data.view,t));if(j)TAPE.at(j.from+(t-HEAR.over[0])*((j.to-j.from)/(HEAR.over[1]-HEAR.over[0]||1)||1));set(q('.mt-t'),`${at(t)} / ${at(HEAR.secs)}`);raf=requestAnimationFrame(tick)}

// the join it has come to is the one that is shown, until you look at another
function tickAll(h){const t=h.a.currentTime,p=h.a.plan;if(LINEUP)LINE.at(carry(t,p,lined()));const off=j=>Math.max(j.from-t,t-j.to,0),j=p.joins.reduce((a,b)=>off(b)<=off(a)?b:a),k=!h.stay&&!LINEUP&&off(j)<=8&&pair(j.a,j.b);if(k&&k!==h.at&&JOINS.has(k)&&!HAND&&!(DRAG&&DRAG.on)){h.at=k;if(k!==CUR){CUR=k;lit()}}
 if(!LINEUP){TAPE.at(carry(t,p,laid()));const c=p.joins.find(j=>pair(j.a,j.b)===CUR),v=PIC.data,x=c&&v?v.over[0]+t-c.from:-1;PIC.at(v&&x>=0&&x<=v.secs?x:null)}set(q('.mt-at'),`${at(t)} / ${at(p.length)}${h.next?' · preparing the change':''}`);
 const n=p.joins.find(j=>j.to>t&&JOINS.has(pair(j.a,j.b))),b=btn('thisone');b.hidden=!n;if(n){h.near=pair(n.a,n.b);const x=n.from<=t?'Change this transition':'Change the next transition';if(b.textContent!==x)b.textContent=x;const w=`${nameOf(n.a).title} into ${nameOf(n.b).title}${n.from>t?`, in ${at(n.from-t)}`:', now'}`;if(b.title!==w)b.title=w}}
// ================= the Timeline: all of it, large (mixtape-timeline.js) =================
// Another view of the same Mixtape: nothing of it lives there but what is in view, the line and the stretch that repeats. LINEUP: it is the one shown.
// FROM: where everything lies, as the server has it ({rev, r}); until it says so, or without it, as the strip has it
let LINEUP=(()=>{try{return localStorage.getItem('dcMixView')==='timeline'}catch(e){return false}})(),FROM=null,fromless=false,asking=-1,LINED={length:0,joins:[]};
const lined=()=>LINED,$line=q('.mt-line2'),LINE=SH.mixLine($line,{
 play:t=>{const p=LINED;if(HEAR&&HEAR.k===ALL&&HEAR.a)HEAR.a.currentTime=carry(t,p,HEAR.a.plan);else playAll(x=>carry(t,p,x))},stop:()=>stop(),
 near:t=>nearTo(t),
 loop:l=>{btn('unloop').hidden=!l;if(HEAR&&HEAR.k===ALL&&HEAR.a)HEAR.a.loop=repeats(HEAR.a.plan)},select:k=>pick(k),open:k=>edit(k),walk:d=>{walk(d);const j=LINED.joins.find(j=>pair(j.a,j.b)===CUR);if(j)LINE.show(j.from-4,j.to+4)},
 hold:k=>{if(k!==CUR)pick(k);return holds(k)},can:()=>CUR?holds(CUR):{},to:(...a)=>handTo(...a),drop:keep=>handDrop(keep),put:(id,before)=>move(id,'songs',before==null?ST.songs.length:ST.songs.indexOf(before)),view:k=>VIEWS.get(k),says:p=>partSays(p),
 waves:async(ids,fine)=>{const r=await call(`waves?ids=${ids.join(',')}${fine?`&rate=1000&from=${fine[0]}&to=${fine[1]}`:''}`),un=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0));return new Map(Object.entries(r.waves||{}).map(([i,w])=>[+i,{rate:w.rate,from:w.from||0,bands:w.bands.map(un)}]))}});
// a place that will likely be played next, made ready: where the pointer rests, and where the line stands
const nearTo=async t=>{if(ST.songs.length<2||elsewhere()||KNOWN!==REV||HEAR&&(HEAR.k!==ALL||!HEAR.a)||!HEAR&&SH.sounds().length)return;try{const p=LINED,a=HEAR?HEAR.a:(await standing()).a;if(LINEUP)a.near(carry(t,p,a.plan))}catch(e){}};let nearT=0;
// the stretch that repeats, in the times of plan p
function repeats(p){const l=LINE.loop;return l&&l.map(t=>carry(t,LINED,p))}
function lineUp(){clearTimeout(nearT);if(!HEAR)nearT=setTimeout(()=>{if(LINEUP&&here()&&!HEAR)nearTo(LINE.head)},700);btn('unloop').hidden=!LINE.loop;LINE.state(HEAR&&!HEAR.order&&HEAR.s!=='bad'?HEAR.s:'');$line.hidden=false;const n=ST.songs.length;if(KNOWN===REV&&n>1&&!fromless&&!(FROM&&FROM.rev===REV)&&asking!==REV)askLine();
 if(n>1&&FROM&&FROM.rev!==REV&&!fromless)return;   // (as it was, until the new one is there)
 const r=n>1&&FROM&&!fromless?FROM.r:null,at=new Map(LAID.songs.map(s=>[s.id,s])),[a,b]=(CUR||'').split('>').map(Number),was=LINED;
 const songs=(r?r.songs.map(s=>({id:s.track,from:s.from,to:s.to,map:s.map,loud:s.loud})):LAID.songs.map(s=>({id:s.id,from:s.from,to:s.to,map:[[s.from,s.a],[s.to,s.b]]}))).map(s=>{const m=nameOf(s.id),f=SONGS.get(s.id);return {...s,title:m.title,by:m.artist,facts:f?[tempoOf(f,' → '),keyShort(f).replace('Unclear','')].filter(Boolean).join(' · '):'',shape:SHAPES.get(s.id),secs:(at.get(s.id)||{}).b,hue:s.id===a?'a':s.id===b?'b':''}});
 const joins=(r?r.joins:LAID.joins).filter(j=>JOINS.has(pair(j.a,j.b))).map(j=>{const k=pair(j.a,j.b),x=JOINS.get(k);return {k,a:j.a,b:j.b,from:j.from,to:j.to,word:x.word,bars:x.bars,say:`${nameOf(j.a).title} into ${nameOf(j.b).title}, ${x.word}`,name:`${nameOf(j.a).title} into ${nameOf(j.b).title}`,parts:!!x.hand,at:{voice:x.voice,music:x.music,swap:x.swap,drums:x.drums},cur:k===CUR}});
 LINED={length:r?r.length:LAID.secs||0,joins,r};const now=LINED;LINE.set({key:JSON.stringify([r?REV:0,now.length,joins.map(j=>[j.k,j.from,j.to,j.at])]),length:now.length,songs,joins,bars:r&&r.bars||[],n},was.length?t=>carry(t,was,now):null,was.r&&r?t=>bySong(t,was.r,r)??carry(t,was,now):null)}
async function askLine(){const rev=asking=REV;try{const r=await call('timeline',{state:ST});if(rev!==REV)return;if(!r.songs||!r.length)throw 0;FROM={rev,r};if(HEAR&&HEAR.k===ALL&&HEAR.rev===rev&&!HEAR.next)HEAR.r=r}catch(e){if(rev!==REV)return;fromless=true}finally{if(asking===rev)asking=-1}if(LINEUP&&here())lineUp()}
// where in new layout b the song goes on that is heard at second t of a (the one that comes, from the middle of an overlap on), or null. a, b: /timeline's answers
function bySong(t,a,b){const l=a.songs.filter(s=>s.from<=t&&t<s.to);if(!l.length)return null;const s=l.length>1&&t>(l[1].from+l[0].to)/2?l[1]:l[0],to=b.songs.find(x=>x.track===s.track);if(!to)return null;
 const at=(m,t,i,o)=>{for(let k=0;k<m.length-1;k++){const p=m[k],q=m[k+1];if(q[i]>p[i]&&t>=p[i]-1e-6&&t<=q[i])return p[o]+(t-p[i])*(q[o]-p[o])/(q[i]-p[i])}return null},u=at(s.map,t,0,1);return u==null?null:at(to.map,u,1,0)}
// the styles, Fix and what is said of it are the same buttons in both views: they go to the one that is shown
const LENT=[['.mt-ways','ways'],['[data-mt=fix]','fix'],['.mt-say','say'],['.mt-kinds','ways'],['.mt-deck','deck']].map(([s,slot])=>{const e=q(s),home=document.createComment('');e.before(home);return {e,home,slot:$line.querySelector(`[data-slot=${slot}]`)}});
function lend(on){LENT.forEach(x=>on?x.slot.append(x.e):x.home.after(x.e))}
// from one view to the other: what plays goes on, and so does everything else
function viewTo(on){if(on===LINEUP)return;LINEUP=on;try{localStorage.setItem('dcMixView',on?'timeline':'transitions')}catch(e){}closeMenu();lend(on);kindsOpen(!on&&kindsKept());if(on){aheadN++;noOthers();letGo(e=>e.early);if(!$add.hidden)addOpen(false);if(ORD.on)ordersOpen(false);PANEL1.close();if(PIC.near)PIC.closer(false)}views();draw();if(on)LINE.opened();else ahead();tick()}
function views(){$line.hidden=!LINEUP;q('.mt-body').hidden=LINEUP;[['vlist',!LINEUP],['vline',LINEUP]].forEach(([k,on])=>{btn(k).classList.toggle('sh-on',on);btn(k).setAttribute('aria-checked',on)})}
// this transition, to be changed: its picture, with what can be held lit up. While all of it plays, the picture stays with it (stay) and the change is heard as it plays
function edit(k){if(!JOINS.has(k))return;if(LINEUP)viewTo(false);if(!$add.hidden)addOpen(false);if(ORD.on)ordersOpen(false);if(OFFERS.on)offersOpen(null);if(HEAR&&HEAR.k===ALL)HEAR.stay=true;pick(k);PIC.show()}

// ================= every song there is, to tick some of: adding to the list, and what to weave =================
// has(s): it can't be ticked, it is there already; said(P): what is said of the ticks; lo, hi: the range of tempos, where there is one
function picker(box,{has=()=>false,said,span=()=>null,by=[]}){const $al=box.querySelector('.mt-al'),$q=box.querySelector('input[type=search]'),PICK=new Map(),CAT={n:0,rows:[],total:0,unread:0,more:false};let findT=0,lastRow=-1;
 const ranged=()=>!!span(),within=s=>{const r=span();return !r||!!s.bpm&&s.bpm>=r[0]&&s.bpm<=r[1]};
 async function find(offset){const n=++CAT.n;if(!offset)CAT.end=false;CAT.more=true;
  try{const r=await call(`songs?q=${encodeURIComponent($q.value.trim())}${ranged()?`&lo=${span()[0].toFixed(3)}&hi=${span()[1].toFixed(3)}`:''}&offset=${offset}&n=200`);if(n!==CAT.n)return;
   CAT.rows=offset?CAT.rows.concat(r.songs):r.songs;CAT.total=r.total;CAT.unread=r.unread||0;CAT.end=!r.songs.length||CAT.rows.length>=r.total;CAT.more=false;r.songs.forEach(s=>{INFO.set(s.id,s);if(PICK.has(s.id))PICK.set(s.id,s)});
   const h=r.songs.map((s,k)=>`<div class="mt-pick${s.why?' mt-no':''}" role="option" tabindex="-1" data-k="${offset+k}"${s.why?' title="It could not be read last time: tick it to try again"':''}><i class="mt-tick">${I.check}</i><span class="mt-nm"><b>${esc(s.title||'Untitled')}</b><span>${esc([s.artist,s.album].filter(Boolean).join(' · '))}</span></span><em></em><span class="mt-c">${s.secs?at(s.secs):''}</span><span class="mt-c"${s.bpm!=null?` title="${s.bpm?'Tempo':'No steady beat'}"`:''}>${s.bpm?dec(s.bpm):s.bpm===0?'–':''}</span></div>`).join('');
   if(offset)$al.insertAdjacentHTML('beforeend',h);else{$al.innerHTML=h||`<p class="mt-none">${ranged()?`No song ${$q.value.trim()?'that matches ':''}has a tempo in that range.`:$q.value.trim()?'No song matches that.':'No songs are cataloged yet. Import, Your music folder adds them.'}</p>`;$al.scrollTop=0;lastRow=-1}marks()}
  catch(e){if(n!==CAT.n)return;CAT.more=false;$al.innerHTML=`<p class="mt-none">${esc(e.message)}</p><button class="mt-btn" data-mt="again">Try again</button>`}}
 function marks(){const inn=new Set(ST.songs),out=new Set(ST.aside);$al.querySelectorAll('.mt-pick').forEach(r=>{const s=CAT.rows[+r.dataset.k];if(!s)return;const no=has(s),on=PICK.has(s.id);
   r.classList.toggle('mt-in',no);r.classList.toggle('mt-sel',on);r.setAttribute('aria-selected',on||no);set(r.querySelector('em'),inn.has(s.id)?'In the list':out.has(s.id)?'Not placed':s.why?upper(s.why):s.ref?'Reference only':'')});said(P)}
 function tick(k,range){const can=s=>s&&!has(s),s=CAT.rows[k];if(!can(s))return;const on=!PICK.has(s.id);
  for(let x=range&&lastRow>=0?Math.min(lastRow,k):k,z=range&&lastRow>=0?Math.max(lastRow,k):k;x<=z;x++){const t=CAT.rows[x];if(can(t))on?PICK.set(t.id,t):PICK.delete(t.id)}lastRow=k;marks()}
 const P={PICK,CAT,find,marks,ranged,within,all(){CAT.rows.forEach(s=>{if(!has(s))PICK.set(s.id,s)});marks()},none(){PICK.clear();marks()},open(){find(0);$q.focus();$q.select()}};
 [$q,...by].forEach(e=>e.addEventListener('input',()=>{clearTimeout(findT);CAT.n++;CAT.end=false;marks();findT=setTimeout(()=>find(0),140)}));
 $al.addEventListener('scroll',()=>{if(!CAT.more&&!CAT.end&&$al.scrollTop+$al.clientHeight>$al.scrollHeight-600)find(CAT.rows.length)});
 $al.addEventListener('mousedown',e=>{if(e.shiftKey)e.preventDefault()});
 $al.addEventListener('click',e=>{const r=e.target.closest('.mt-pick');if(r)tick(+r.dataset.k,e.shiftKey)});
 box.addEventListener('keydown',e=>{const r=e.target.closest('.mt-pick');if(e.key==='ArrowDown'||e.key==='ArrowUp'){const d=e.key==='ArrowDown',n=r?(d?r.nextElementSibling:r.previousElementSibling||$q):e.target===$q&&d?$al.querySelector('.mt-pick'):null;if(n){e.preventDefault();n.focus()}}
  else if(r&&(e.key===' '||e.key==='Enter')){e.preventDefault();tick(+r.dataset.k,e.shiftKey)}});
 return P}
// a song that could not be read is tried again when it is picked again
function anew(ids){ids.forEach(i=>{QUEUED.delete(i);TOLD.delete(i);STUCK.delete(i);const s=INFO.get(i);if(s&&s.why){s.why=null;s.read=false}})}
const ADD=picker($add,{has:s=>ST.songs.includes(s.id)||ST.aside.includes(s.id),said:({PICK,CAT})=>{const n=PICK.size;set(q('.mt-add .mt-an'),n?`${many(n,'song')} ticked`:CAT.total?many(CAT.total,'song'):'');btn('clear').hidden=!n;btn('put').disabled=!n;set(btn('put'),n?`Add ${many(n,'song')}`:'Add')}});
function addOpen(on){if(on&&ORD.on)ordersOpen(false);if(on)OFFERS.open(null);$add.hidden=!on;btn('add').setAttribute('aria-expanded',on);if(on)ADD.open();draw()}
function addPicked(){const ids=[...ADD.PICK.keys()].filter(i=>!all().includes(i));ADD.PICK.clear();anew(ids);if(!change(()=>ST.songs.push(...ids))){ADD.marks();return}
 reading(true);$scroll.scrollTop=$scroll.scrollHeight}
// what to weave: the songs of the list are ticked from the start, and what is ticked is what the list becomes. A range counts only the ticks inside it
const MOST=200,inRange=()=>[...WV.PICK.values()].filter(WV.within);
const WV=picker($dlg,{span:around,by:[$bpm,$far],said(P){tempoSaid();const n=[...P.PICK.values()].filter(P.within).length,no=P.PICK.size-n,un=P.ranged()&&P.CAT.unread,free=P.CAT.end&&P.CAT.total<=MOST&&P.CAT.rows.some(s=>!P.PICK.has(s.id));
 set(q('.mt-dlg .mt-an'),n>MOST?`${many(n,'song')} ticked. A Mixtape holds ${MOST}`:[n?`${many(n,'song')} ticked`:P.CAT.total?many(P.CAT.total,'song'):'',no?`${no.toLocaleString()} outside ${rangeSaid()}`:!n&&P.ranged()?rangeSaid():'',!n&&un?`${un.toLocaleString()} more ${un===1?'has':'have'} no tempo yet`:''].filter(Boolean).join(' · '));
 btn('anybpm').hidden=!P.ranged();btn('wall').hidden=!free;set(btn('wall'),`Tick all ${P.CAT.total}`);btn('wnone').hidden=!P.PICK.size;btn('wgo').disabled=n<2||n>MOST;set(btn('wgo'),n>1?`Weave ${many(n,'song')}`:'Weave')}});
function weaveOpen(){if(BUSY)return;WV.PICK.clear();ST.songs.forEach(i=>WV.PICK.set(i,INFO.get(i)||{id:i}));$far.value=ST.limits.tempo===4?FAR:ST.limits.tempo;$semi.value=ST.limits.key;middle();$dlg.showModal();SH.syncAll();WV.open();if(ST.songs.length)fresher(ST.songs)}
async function fresher(ids){try{const r=await call(`songs?ids=${ids.join(',')}&n=200`);r.songs.forEach(s=>{INFO.set(s.id,s);if(WV.PICK.has(s.id))WV.PICK.set(s.id,s)});if(middle())WV.find(0);WV.marks()}catch(e){}}  // (a tempo that was not known before it was read)
function weaveGo(){const ids=inRange().map(s=>s.id);if(ids.length<2)return;$dlg.close();weaveThese(ids,{tempo:+$far.value,key:$semi.value===''?1:+$semi.value})}
function anyTempo(his=false){AROUND.on=false;AROUND.his=his;tempoSaid()}
const rangeSaid=()=>{const[a,b]=around();return`${Math.round(a)}–${Math.round(b)} bpm`};
function tempoSaid(){const[a,b]=$dlg.querySelectorAll('.mt-bpm output');set(a,AROUND.on?$bpm.value:'Any');set(b,`${+$far.value}%`);$bpm.classList.toggle('mt-any',!AROUND.on);$bpm.setAttribute('aria-valuetext',AROUND.on?`${$bpm.value} bpm`:'Any tempo');$far.setAttribute('aria-valuetext',`${+$far.value}%`);btn('anybpm').hidden=!AROUND.on;SH.syncAll()}
// it opens around the middle of the songs in the list, unless that would leave one of them out (or the tempo is as you set it): true when it moved
function middle(){if(AROUND.his)return false;const was=around()+'',bpm=[...WV.PICK.values()].map(s=>s.bpm),known=bpm.filter(Boolean);AROUND.on=true;
 if(known.length)$bpm.value=Math.sqrt(Math.min(...known)*Math.max(...known));else $bpm.value=120;if(!WV.PICK.size||![...WV.PICK.values()].every(WV.within))AROUND.on=!WV.PICK.size;tempoSaid();return was!==around()+''}
$bpm.addEventListener('input',()=>{AROUND.on=AROUND.his=true},true);
$dlg.addEventListener('pointerdown',e=>{if(e.target===$dlg)$dlg.close()});

// ================= moving and removing =================
// where: 'songs' or 'aside', and the place in it, counted with the song still where it was
function move(id,where,k){const from=ST.songs.includes(id)?'songs':'aside',i=ST[from].indexOf(id);if(i<0||from===where&&(k===i||k===i+1))return;
 change(()=>{ST[from].splice(i,1);ST[where].splice(from===where&&k>i?k-1:k,0,id);if(where==='aside'&&from!=='aside')WHY[id]='You left it out';if(where==='songs')delete WHY[id]})}
const remove=id=>change(()=>{['songs','aside'].forEach(w=>{ST[w]=ST[w].filter(i=>i!==id)});delete ST.semis[id];delete WHY[id];unpin(id)});
function unpin(id){if(!ST.pins)return;delete ST.pins[id];if(!Object.keys(ST.pins).length)delete ST.pins}
// where Suggest an order and Other orders keep a song: 'first', 'last' or 'here'; the same again takes the pin out. One song at most is first, and one last
function pin(id,at){change(()=>{const had=pinOf(id);unpin(id);if(had===at)return;const p={...ST.pins};if(at!=='here')Object.keys(p).forEach(i=>{if(p[i]===at)delete p[i]});p[id]=at;ST.pins=p})}
// all of them at once
function wipe(){const n=all().length;if(!n)return;GO=null;change(()=>{ST.songs=[];ST.aside=[];ST.joins=[];ST.semis={};WHY={};delete ST.pins});const now=J();offer(`${many(n,'song')} taken out`,'Undo',()=>{if(J()===now)step(true);else toast('The list has changed since: Undo, at the top, goes back a step at a time')})}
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

// ================= shaping the selected join =================
// What is set by hand is an entry in ST.joins, {a, b, and out + into, bars, blend, swap (the bass), voice, music, drums: the bar each changes
// hands on, who: whose voice, music, bass and drums are heard in the middle of one in stems (A, B, or - for no music; not set: the best), mute: the parts left out ('a music': the old song's music), moves: which song goes to the other's tempo, glide: over how many bars; only those set}. It outlives its songs
// being moved apart. The plan has the rest: what was made of it (j.out…), what there is room for, and what was suggested.
const STYLES={slow:['Slow blend','Both for a long time, the bass changing hands in the middle'],xfade:['Crossfade','One goes down as the other comes up'],filter:['Filter sweep','The old one thins out from the bottom, the new one opens from it'],
 echo:['Echo out','The old one stops on a beat and rings on over the new one'],cut:['Cut','One stops, the other starts on the beat'],fade:['Long fade','The two melt into each other, bass and all'],
 eq:['EQ blend','The highs change hands first, then the mids, then the lows'],bassline:['Bass swap','Both play in full, and the bass goes from one to the other on a line'],loop:['Loop','A few bars of the old one go round under the new one'],
 stems:['Stems','Parts of the one play with parts of the other: whose voice, music, bass and drums, you can step through'],
 one:['One part at a time','The drums change first, then the bass, the music and the voice, spread over the whole transition'],   // (stems, going about it the other way: ONE)
 chords:['Chord loop','A few bars of the new one’s chords go round under the old voice'],quiet:['Breakdown','The old beat stops, a breath, then the new one starts'],drop:['Drop swap','The old one builds up, and the new one drops']};
const WHOLE=['slow','xfade','filter','eq','bassline','loop','echo','cut','fade'],PARTED=['stems','one','chords','quiet','drop'];
const BYPART=['bassline','loop',...PARTED],PLACED=['loop','quiet','drop'],LINES={voice:'Voice',music:'Music',swap:'Bass',drums:'Drums'};  // PLACED: they look for a place of their own in the songs
const entry=k=>ST.joins.find(j=>pair(j.a,j.b)===k);
const nowOf=k=>{const j=JOINS.get(k)||{},s=j.suggested||{},e=entry(k)||{},o={};['out','into','bars','swap','blend','voice','music','drums','moves','glide','take','deck'].forEach(x=>o[x]=KNOWN===REV?j[x]:e[x]??s[x]??j[x]);if(!STYLES[o.blend]&&o.blend)o.blend='stems';o.who=o.blend!=='stems'?null:KNOWN===REV?j.who:e.who||(j.ways||[])[0]||null;o.mute=(KNOWN===REV?j.mute:e.mute)||[];if(KNOWN!==REV){o.take=e.take||0;o.deck=e.deck||null}return o};  // (the plan says what was made of a choice; until it does, the choice)
const holds=k=>{const j=JOINS.get(k),r=j&&j.room;if(!r)return {};const some=x=>x&&x[1]>x[0];return {move:j.out!=null&&j.into!=null&&some(r.out),start:!!j.bars&&j.out!=null&&j.into!=null&&some(r.start),end:!!j.bars&&some(r.end),slide:j.into!=null&&some(r.into),swap:j.swap!=null&&j.bars>1&&!out(j,'b bass'),...Object.fromEntries(['voice','music','drums'].map(x=>[x,!!j.hand&&j[x]!=null&&j.bars>1&&!out(j,'b '+x)]))}};  // (a part that is left out has no line to hold)
const out=(j,x)=>(j.mute||[]).includes(x);
// what a move by d bars makes of a join (now: how it is). The start goes by four bars, in step with the suggested one, and both
// songs go along; the new song, once it is at its very beginning, stays there. start, end: how long both are heard, from either end, in
// fours as well: the other end stays where it is
function shaped(k,now,kind,d,one){const j=JOINS.get(k),r=j.room,s=j.suggested||j,in2=(v,[a,b])=>Math.max(a,Math.min(b,v));
 if(kind==='move'){const lo=r.out[0]-now.out,hi=r.out[1]-now.out;let m=one?Math.round(d):(s.out??now.out)+4*Math.round((now.out+d-(s.out??now.out))/4)-now.out;if(one)m=in2(m,[lo,hi]);else{while(m>hi)m-=4;while(m<lo)m+=4;if(m>hi)m=0}return {out:now.out+m,into:in2(now.into+m,r.into)}}
 if(kind==='start'||kind==='end'){const [lo,hi]=r[kind],x=now.bars+(kind==='end'?d:-d),n=j.blend==='loop'?4:one?Math.max(1,j.count||1):4;let to=n*Math.round(x/n);while(to>hi)to-=n;while(to<lo)to+=n;return longer(k,now,to>hi?now.bars:to,kind==='start')}
 if(kind==='slide')return {out:now.out,into:in2(now.into-Math.round(d),r.into)};
 return {[kind]:in2(Math.round(now[kind]+d),[1,now.bars])}}
// a join made so long, from its start (the new song still comes in at the same bar of its own) or from its end. The lines set by hand stay where
// they are in the music, and so does the bass of two whole songs
function longer(k,now,bars,start){const by=start?bars-now.bars:0,e=entry(k)||{},f=now.out==null||now.into==null?{bars}:{out:now.out-by,into:now.into,bars};
 if(bars!==now.bars)Object.keys(LINES).forEach(x=>{if(now[x]!=null&&(e[x]!=null||x==='swap'&&!JOINS.get(k).hand))f[x]=Math.max(Math.min(1,now[x]),Math.min(bars,now[x]+by))});return f}
// what is in the way of a longer one
const wall=(k,end)=>{const [a,b]=k.split('>').map(i=>nameOf(+i).title);return {a:`${a} ${end==='start'?'starts':'ends'} here`,b:`there is no more of ${b}`,before:'the transition before it is in the way',after:'the next transition is in the way'}[JOINS.get(k).room.stop?.[end]]||'that is as far as it goes'};
const same=(f,now)=>Object.keys(f).every(x=>f[x]===now[x]);
// ST.joins with f set for this pair: all of it as suggested is no choice at all
function joinsWith(k,f){const [a,b]=k.split('>').map(Number),s=(JOINS.get(k)||{}).suggested,e={...(entry(k)||{a,b}),...f},was=nowOf(k).blend,now=f.blend;
 if(now&&now!==was){['voice','music','drums',...(BYPART.includes(was)||BYPART.includes(now)?['swap']:[]),...(PLACED.includes(was)||PLACED.includes(now)?['out','into','bars']:[])].forEach(x=>{if(!(x in f))delete e[x]});if(!BYPART.includes(now))delete e.mute;['take','deck'].forEach(x=>{if(!(x in f))delete e[x]})}
 Object.keys(LINES).forEach(x=>{if(e[x]===null)delete e[x]});if((now||was)!=='stems')delete e.who;else{if('who' in f){delete e.mute;delete e.take}else if(!e.who&&was==='stems'&&(e.deck||Object.keys(LINES).some(x=>e[x]!=null)||['out','into','bars'].some(x=>x in f)))e.who=nowOf(k).who;if(!e.who)delete e.who;else if(!e.blend)e.blend='stems'}if(!e.take)delete e.take;if(e.deck&&!Object.keys(e.deck).length||!e.deck)delete e.deck;if((e.take||e.deck)&&!e.blend)e.blend=was;if(e.mute&&!e.mute.length)delete e.mute;  // (the lines of another style mean nothing in this one)
 Object.keys(LINES).forEach(x=>{if(e[x]!=null&&e.bars&&e[x]>e.bars)delete e[x]});
 const set=Object.keys(e).filter(x=>x!=='a'&&x!=='b');return [...ST.joins.filter(j=>pair(j.a,j.b)!==k),...(s&&set.every(x=>e[x]===s[x])?[]:[e])]}
function shape(k,f,tag){if(change(()=>{ST.joins=joinsWith(k,f)},tag))follow(k)}
function nudge(kind,dir,one){const k=CUR;if(!holds(k)[kind])return;const now=nowOf(k),edge=kind==='start'||kind==='end',f=shaped(k,now,kind,(edge||kind==='move')&&!one?4*dir:dir,one);if(same(f,now))toast(edge&&(dir>0)===(kind==='end')?upper(wall(k,kind)):'That is as far as it goes');else shape(k,f,kind+k)}
// by hand, in the picture: it follows at once, each picture asked for when the one before has come; the sound waits for the hand to let go
let HAND=null;  // {k, now, f, shown: the last picture that came}
function handTo(kind,d,one){if(PASS)passEnd();const k=CUR,h=HAND||(HAND={k,now:nowOf(k)}),n=h.now,f=shaped(k,n,kind,d,one);if(!h.f||!same(f,h.f)){h.f=f;tryOut(h)}
 const b=nameOf(+k.split('>')[1]).title;if(kind==='start'||kind==='end'){const [lo,hi]=JOINS.get(k).room[kind],x=n.bars+(kind==='end'?d:-d),by=f.bars-n.bars,say=many(f.bars,'bar');return {start:kind==='start'?-by:0,end:kind==='end'?by:0,say:x>=Math.max(f.bars,hi-3)+(one?1:2)?`${say}: ${wall(k,kind)}`:say}}
 if(same(f,n)&&Math.abs(d)>=(kind==='move'&&!one?4:2))return {swap:LINES[kind]?n[kind]:null,say:'As far as it goes'};
 return kind==='move'?{start:f.out-n.out,end:f.out-n.out,say:`From bar ${f.out+1}${f.into-n.into!==f.out-n.out?`, ${b} from ${f.into?`bar ${f.into+1}`:'its start'}`:''}`}:kind==='slide'?{say:`${b} from bar ${f.into+1}`}:{swap:f[kind],say:`${LINES[kind]} at bar ${f[kind]}`}}
async function tryOut(h){if(h.busy||LINEUP)return;h.busy=true;const [a,b]=h.k.split('>').map(Number);let got=null;while(HAND===h&&got!==h.f){const f=got=h.f;
  try{const r=await call('preview',{state:{...ST,joins:joinsWith(h.k,f)},a,b,view:true});if(HAND!==h||!r.view)break;h.shown={rev:-1,k:h.k,key:r.key,view:r.view,secs:r.secs,over:r.over||[0,0],from:r.from};PIC.set({...framed(h.shown),bars:f.bars??h.now.bars,clutter:null})}catch(e){break}}h.busy=false}
function handDrop(keep){if(PASS)return false;const h=HAND;HAND=null;if(!h){PIC.release();return false}const on=keep&&h.f&&!same(h.f,h.now);if(on){if(h.shown)VIEWS.set(h.k,h.shown);shape(h.k,h.f)}else look2();PIC.release();return !!on}
// ---------- its controls (mixtape-deck.js). The transition moves them. One that is moved by hand stays there all the way through, {at}, until its automation is let again: the transition's own, or what was played, which waits in {auto}
const deckAt=()=>{const v=VIEWS.get(CUR);if(!v)return null;const [a,b]=v.over,h=HEAR&&HEAR.a&&!HEAR.order&&HEAR.s==='play'?HEAR:null;let t=b-a>.1?(a+b)/2:a-.05;
 if(h&&h.k===CUR)t=SH.mixPics.across(h.view,v.view,h.a.currentTime);else if(h&&h.k===ALL){const c=h.a.plan.joins.find(j=>pair(j.a,j.b)===CUR),x=c?a+h.a.currentTime-c.from:-1;if(x>=0&&x<=v.secs)t=x}return {v,t}};
const dkNow=()=>HAND&&HAND.f&&HAND.f.deck||(entry(CUR)||{}).deck||{},isOver=m=>!!m&&typeof m.at==='number',MOVES=new WeakMap(),moves=p=>{if(!p)return false;if(!MOVES.has(p))MOVES.set(p,p.some(([,y])=>Math.abs(y-p[0][1])>.004));return MOVES.get(p)};
const dkName=c=>{const s=DECK.side(c);return `${DECK.what(c)}${s?`, ${nameOf(+CUR.split('>')[s==='a'?0:1]).title}`:''}`},liveHere=()=>LIVE.on&&HEAR&&LIVE.on===HEAR.a&&HEAR.k===CUR&&LIVE.at!=null;
const without=(d,c,k=true)=>{const {[c]:m,...rest}=d||{};return k&&m&&m.auto?{...rest,[c]:m.auto}:rest};   // (k: what was played before is let again)
const DOT=new Map(),DECK=SH.mixDeck(q('.mt-deck'),{title:s=>nameOf(+(CUR||'').split('>')[s==='a'?0:1]).title,latch:()=>!!PASS,
 value:c=>{const m=dkNow()[c];return isOver(m)&&!(PASS&&PASS.has(c))?m.at:(liveHere()?LIVE.where(c):null)??DECK_AT(c)},
 mine:c=>{const m=dkNow()[c];return Array.isArray(m)||isOver(m)&&!!m.auto},
 auto:c=>{const m=dkNow()[c],v=VIEWS.get(CUR),r=isOver(m)?'off':Array.isArray(m)?'on':v&&v.rev===REV?moves((v.view.desk||{})[c])?'on':'':DOT.get(c)?'on':'';DOT.set(c,r);return r},   // (until its picture has come, as it was)
 hold:(c,v)=>{goLive(CUR);if(PASS){PASS.put(c,passU(),v,true);return}if(!HAND||!HAND.knobs)HAND={k:CUR,now:nowOf(CUR),knobs:{}};HAND.knobs[c]=v},
 to:(c,v)=>{const h=HAND;if(PASS){PASS.put(c,passU(),v);LIVE.hold(c,v);h.f={deck:PASS.deck()};tryOut(h);set(q('.mt-say'),`Recording: ${dkName(c)}`);return}if(!h||!h.knobs||h.knobs[c]==null)return;
  const had=(h.now.deck||{})[c],auto=Array.isArray(had)?had:had&&had.auto,at=Math.round(v*1e4)/1e4;h.f={deck:{...(h.f?h.f.deck:h.now.deck),[c]:auto?{at,auto}:{at}}};LIVE.deck(h.f.deck);tryOut(h);reShown();
  set(q('.mt-say'),`${dkName(c)}: held at ${Math.round(v*100)}%`)},
 drop:(c,keep,v)=>{if(PASS){PASS.put(c,passU(),v);LIVE.deck(PASS.deck());LIVE.hold(c,null);return}const h=HAND;if(!h||!h.knobs||h.knobs[c]==null)return;delete h.knobs[c];if(!keep&&h.f){const was=(h.now.deck||{})[c];h.f={deck:{...h.f.deck,[c]:was}};if(was==null)delete h.f.deck[c]}if(Object.keys(h.knobs).length)return;
  HAND=null;if(h.f&&JSON.stringify(h.f.deck)!==JSON.stringify(h.now.deck||{})){if(h.shown)VIEWS.set(h.k,h.shown);shape(h.k,h.f,'deck'+c+h.k)}else{LIVE.deck(h.now.deck);look2();pane()}},
 restore:dkBack,erase:dkGone,
 menu:(el,c)=>{const d=(entry(CUR)||{}).deck||{},m=d[c];if(PASS)return;openMenu(el,[{head:dkName(c)},{t:'Re-enable automation',off:!isOver(m),act:()=>dkBack(c)},{t:'Delete automation',note:'What you recorded. The transition moves it again',off:!(Array.isArray(m)||m&&m.auto),act:()=>dkGone(c)}])}});
function dkTo(deck){if(liveHere())LIVE.deck(deck);shape(CUR,{deck})}   // (heard at once, before the plan has it)
function dkBack(c){const d=(entry(CUR)||{}).deck;if(!PASS&&d&&isOver(d[c]))dkTo(without(d,c))}
function dkGone(c){const d=(entry(CUR)||{}).deck;if(!PASS&&d&&d[c]!=null)dkTo(without(d,c,false))}
// Re-enable: lit while any of them is held
function reShown(){btn('reauto').disabled=!!PASS||!Object.values(dkNow()).some(isOver)}
function reauto(){const d=(entry(CUR)||{}).deck;if(PASS||!d)return;dkTo(Object.keys(d).reduce((x,c)=>isOver(d[c])?without(x,c):x,d))}
function DECK_AT(c){const x=deckAt(),p=x&&(x.v.view.desk||{})[c];return p?SH.mixPics.valueAt(p,x.t):DECK.fader(c)?.5:/p$|echo/.test(c)?0:1}
// ---------- moved while it is heard: the page mixes it itself from then on (mixtape-live.js), until it stops or becomes another transition
const LIVE=SH.mixLive((p,b)=>call(p,b)),liveSig=k=>{const n=nowOf(k);return k+JSON.stringify([{...n,take:n.take||0,deck:0},ST.semis,ST.limits,ST.songs,GEN])};
const liveOpen=k=>{const [a,b]=k.split('>').map(Number);return LIVE.open(liveSig(k),{state:ST,a,b})},movable=k=>!!((JOINS.get(k)||{}).controls||[]).length;
async function goLive(k){const h=HEAR;if(!h||h.k!==k||h.s!=='play'||!h.a||h.order||h.next||!movable(k))return false;if(LIVE.on===h.a)return true;try{await liveOpen(k)}catch(e){if(e.message&&HEAR===h)toast(`It is heard when you let go: ${e.message}`);return false}if(HEAR!==h)return false;return LIVE.start(h.a,PASS?PASS.deck():HAND&&HAND.f&&HAND.f.deck||(entry(k)||{}).deck)}
q('.mt-deck').addEventListener('pointerenter',()=>{const h=HEAR;if(h&&h.k===CUR&&h.s==='play'&&!h.order&&!h.next&&LIVE.on!==h.a&&movable(CUR))liveOpen(CUR).catch(()=>{})});   // (the hand is on its way)
// Record: it plays from a little before the transition, or goes on from where it is, and what is done to the controls is written along it: one step, however many of them
const LEAD=4;let PASS=null,READYING=false;
const passU=()=>{const x=LIVE.how&&LIVE.how.span;return x&&HEAR&&HEAR.a?Math.max(0,Math.min(1,(HEAR.a.currentTime-x[0])/Math.max(x[1]-x[0],1e-3))):0};
function recShown(){const b=btn('rec');b.classList.toggle('mt-recon',!!PASS);b.classList.toggle('mt-recwait',READYING);b.setAttribute('aria-pressed',!!PASS);reShown()}
async function record(){if(PASS){passEnd();return}if(READYING)return;const k=CUR;if(!movable(k))return;READYING=true;recShown();
 try{const on=()=>HEAR&&HEAR.k===k&&HEAR.s==='play'&&!HEAR.order,was=on();await liveOpen(k);if(CUR!==k||was&&!on())return;if(!was)await play(k);for(let i=0;on()&&HEAR.next&&i<150;i++)await wait(100);if(!on()||CUR!==k)return;
  const h=HEAR,[s,e]=LIVE.how.span;if(!was||h.a.currentTime>e-1)h.a.currentTime=Math.max(0,s-LEAD);if(!await goLive(k)){if(on())toast('It could not be made ready to record');return}if(HEAR!==h)return;
  const now=nowOf(k);PASS=Object.assign(SH.mixPass({...(entry(k)||{}).deck},LIVE.own),{k,u:0});HAND={k,now,pass:true};set(q('.mt-say'),'Recording: move the controls');tick()}
 catch(e){if(e.message)toast(`It could not be made ready to record: ${e.message}`)}finally{READYING=false;recShown()}}
function passOn(){const u=passU();if(u<PASS.u-.02||u>=1){passEnd();return}PASS.u=u;DECK.held.forEach((v,c)=>PASS.put(c,u,v))}
function passEnd(){const p=PASS,h=HAND,names=p.names();PASS=null;HAND=null;recShown();if(!names.length){DECK.free();look2();pane();toast('Nothing was moved, so nothing is recorded');return}const deck=p.deck();LIVE.deck(deck);DECK.held.forEach((_,c)=>LIVE.hold(c,null));DECK.free();if(h.shown)VIEWS.set(h.k,h.shown);shape(p.k,{deck});toast(`Recorded: ${names.map(c=>{const s=DECK.side(c);return DECK.what(c)+(s?` of ${nameOf(+p.k.split('>')[s==='a'?0:1]).title}`:'')}).join(', ')}`)}
// two songs that are not to be neighbors, whichever comes first. Only Suggest an order goes by it: nothing is moved until it is asked for
const isApart=(a,b)=>ST.apart.some(([x,y])=>x===a&&y===b||x===b&&y===a);
const meet=(a,b)=>change(()=>{ST.apart=ST.apart.filter(([x,y])=>!(x===a&&y===b||x===b&&y===a))});
function keepApart(){if(!CUR)return;const [a,b]=CUR.split('>').map(Number);if(isApart(a,b)){meet(a,b);return}change(()=>{ST.apart=[...ST.apart,[a,b]]});offer('Suggest an order will keep them apart','Suggest an order',suggest)}
function apartMenu(b){openMenu(b,[{head:'Songs kept apart'},...ST.apart.map(([x,y])=>({t:`${nameOf(x).title} and ${nameOf(y).title}`,note:'Let them meet',act:()=>{meet(x,y);if(ST.apart.length)apartMenu(b)}}))],{cls:'mt-files'})}
// the kind of transition: a button that names it, and beside the picture the list of them all, always in the same order. It stays open while they are tried
let sayOf='',KINDS=false;const TRIED=new Map();  // TRIED: {join: the last other kind it was}, made ready with those that suit it best
function waysOf(k){const j=JOINS.get(k),l=(j.styles||[]).slice(0,3).map(x=>x.blend),x=TRIED.get(k);if(x&&!l.includes(x)&&!(j.cant||{})[x])l.push(x);return l}
const $kinds=q('.mt-kinds');
// open beside the picture from the start, until it is closed there (kept); over the Timeline only when it is asked for
const kindsKept=()=>{try{return localStorage.getItem('dcMixKinds')!=='0'}catch(e){return true}};
function kindsOpen(on,mine){if(mine&&!LINEUP)try{localStorage.setItem('dcMixKinds',on?'1':'0')}catch(e){}KINDS=on;$kinds.hidden=!on;btn('kind').setAttribute('aria-expanded',on);if(on){const b=$kinds.querySelector('.sh-on');if(b)b.scrollIntoView({block:'nearest'})}if(!on&&!doing)set(q('.mt-say'),sayOf)}
// one part at a time (ways.one): the drums change first, then the bass, the music and the voice, over the whole transition. To the engine it is a way of stems (a who of its own, ONE,
// never among j.ways); here it is a kind beside it. j.one: why these two can't have it
const ONE='one',kindOf=now=>now.who===ONE?ONE:now.blend,lineOf=p=>p==='bass'?'swap':p,inTurn=now=>['drums','bass','music','voice'].sort((x,y)=>now[lineOf(x)]-now[lineOf(y)]);
const refused=(k,j,now)=>(entry(k)||{}).who===ONE&&now.who!==ONE?`One part at a time can’t be done here: ${j.one||'the two have no beat to share'}. You hear the best fit instead`:'';
const kindRow=(j,now,b)=>{const no=(j.cant||{})[b===ONE?'stems':b]||(b===ONE?j.one:null),[t,d]=STYLES[b],s=(j.suggested||{}).blend===b,x=(j.styles||[]).find(x=>x.blend===b),n=WHOLE.indexOf(b)+1,on=b===kindOf(now),off=no&&!on;return `<button role="radio" aria-checked="${on}" class="${on?'sh-on':off?'mt-cant2':''}"${off?' aria-disabled="true"':''} data-mt="blend" data-b="${b}" data-say="${esc(`${t}: ${off?no:x&&x.say||d.replace(/^./,c=>c.toLowerCase())}`)}"${n?` title="Key ${n}"`:''}><b>${t}</b>${s?'<i>Suggested</i>':''}</button>`};
function shaping(k,j){const now=nowOf(k),s=j.suggested||{},$row=q('.mt-ways'),l=j.styles||[];$row.hidden=!l.length;q('.mt-foot').hidden=!l.length;btn('fix').hidden=!l.length;if(!l.length){if(KINDS)kindsOpen(false);DECK.set([]);sayOf=happens(j).map((t,n)=>n?t:upper(t)).join(' · ');set(q('.mt-say'),doing||sayOf);return}
 const x=l.find(x=>x.blend===now.blend),why=now.who?refused(k,j,now)||shared(k,now.who):j.does&&now.take===j.take?j.does:(now.blend===s.blend?'Suggested. ':'')+(x&&x.say?upper(x.say):(STYLES[now.blend]||[])[1]||'');set(btn('kind').firstChild,(STYLES[kindOf(now)]||[now.blend])[0]);
 if(!KINDS&&!LINEUP&&kindsKept())kindsOpen(true);   // (closed by a join that has none)
 taking(k,j,now);DECK.set(j.controls||[]);DECK.paint();reShown();
 html($kinds.firstChild,`<h4>Whole songs</h4>${WHOLE.map(b=>kindRow(j,now,b)).join('')}<h4>Made of their parts</h4>${PARTED.map(b=>kindRow(j,now,b)).join('')}`);
 const put=MENDED.get(k);sayOf=put&&put.of===J1(entry(k))?put.say:why;if(doing||!$kinds.querySelector('[data-say]:hover'))set(q('.mt-say'),doing||sayOf);q('.mt-say').title=doing||sayOf;
 const val={move:now.out!=null?`From bar ${now.out+1}`:'',start:now.bars?many(now.bars,'bar'):'',end:now.bars?many(now.bars,'bar'):'',slide:now.into!=null?`From its bar ${now.into+1}`:'',};Object.keys(LINES).forEach(x=>val[x]=now[x]!=null?`At bar ${now[x]}`:'');[...Object.entries(PIC.grips),...[...$line.querySelectorAll('[data-lh]')].map(g=>[g.dataset.lh,g])].forEach(([x,g])=>{g.setAttribute('aria-valuetext',val[x]);g.setAttribute('aria-valuenow',{move:now.out,start:now.bars,end:now.bars,slide:now.into,...now}[x]??0)})}
$kinds.addEventListener('mouseover',e=>{const b=e.target.closest('[data-say]');if(b&&!doing)set(q('.mt-say'),b.dataset.say)});$kinds.addEventListener('mouseleave',()=>set(q('.mt-say'),doing||sayOf));
// one the pointer rests on is made ready, so that choosing it is heard at once
let restT=0;$kinds.addEventListener('mouseover',e=>{clearTimeout(restT);const b=e.target.closest('button:not([aria-disabled])'),k=CUR;if(b&&b.dataset.b!==kindOf(nowOf(k)))restT=setTimeout(()=>{if(k===CUR&&KNOWN===REV&&OTHERS&&OTHERS.sig===k+REV)readied(k,inWay(k,b.dataset.b),OTHERS)},180)});
window.addEventListener('pointerdown',e=>{if(KINDS&&LINEUP&&here()&&!e.target.closest('.mt-kinds,.mt-ways'))kindsOpen(false)},true);   // (over the Timeline it is in the way)
// from one of the ways to another: a way that was shaped by hand is found again as it was left. LEFT: {join: {style: what was set by hand, or null}}
const LEFT=new Map(),J1=x=>JSON.stringify(x||null);
function inWay(k,b){const had=(LEFT.get(k)||{})[b],s=(JOINS.get(k)||{}).suggested||{};return had?[...ST.joins.filter(j=>pair(j.a,j.b)!==k),had]:had===null&&s.blend===b?ST.joins.filter(j=>pair(j.a,j.b)!==k):b===ONE||b==='stems'&&nowOf(k).blend===b?joinsWith(k,{...Object.fromEntries(ownOf(k).map(x=>[x,null])),blend:'stems',who:b===ONE?ONE:null}):joinsWith(k,{blend:b})}
// whose voice, music, bass and drums are heard while the two overlap (ways.py): every way there is, best first, stepped through like the takes of another kind, or
// a part at a time. who: a letter each, A the old song's, B the new one's, - neither's
const PARTNAME={voice:'Voice',music:'Music',bass:'Bass',drums:'Drums'},PARTS4=Object.keys(PARTNAME),nth=n=>n+(n%100>10&&n%100<14?'th':['th','st','nd','rd'][n%10]||'th');
const rankOf=(k,j=JOINS.get(k)||{})=>{const w=j.ways||[],e=entry(k)||{},i=w.indexOf(nowOf(k).who);return Object.keys(LINES).some(x=>e[x]!=null)?'Changed by you':nowOf(k).who===ONE?'':i>0?`${nth(i+1)} of ${w.length}`:'Best fit'};
const minis=who=>who===ONE?'<span class="mt-onerow">One part at a time</span>':`<span class="mt-mini" aria-hidden="true">${[...who].map(x=>`<i class="mt-m${x==='-'?'0':x}"></i>`).join('')}</span>`;
function shared(k,who){if(who===ONE){const [x,...l]=inTurn(nowOf(k)).map(p=>PARTNAME[p]);return `${x} first, then ${l.map(t=>t.toLowerCase()).join(', ').replace(/, (?=[^,]*$)/,' and ')}, one part at a time`}const [a,b]=k.split('>').map(i=>nameOf(+i).title).map(t=>t.length>36?t.slice(0,34).trim()+'…':t),of=x=>PARTS4.filter((p,i)=>who[i]===x),l=x=>x.length<2?x.join(''):`${x.slice(0,-1).join(', ')} and ${x[x.length-1]}`;return `${upper(l(of('B')))} from ${b}, ${l(of('A'))} from ${a}${who[1]==='-'?'. No music in the middle':''}`}
// this one with one part from the other song (or, where that is a way, the music from neither); '': there is none
function swapped(j,who,n){const w=j.ways||[],l='AB-',c=[1,2].map(d=>l[(l.indexOf(who[n])+d)%3]);return c.map(x=>who.slice(0,n)+x+who.slice(n+1)).find(x=>w.includes(x))||''}
function taking(k,j,now){const w=now.who,g=q('.mt-take'),[a,b]=k.split('>').map(i=>nameOf(+i).title),b1=btn('takeb'),b2=btn('taken'),tip=(e,t)=>{e.title=t;e.setAttribute('aria-label',t)};g.hidden=!(j.takes||w);g.setAttribute('aria-label',w?'Whose parts are heard':'Take');g.classList.toggle('mt-parts',!!w);$pane.classList.toggle('mt-ab',!!w&&w!==ONE);b1.hidden=b2.hidden=w===ONE;
 q('.mt-take b').hidden=!!w;q('.mt-cells').hidden=q('.mt-rank').hidden=!w;tip(b1,w?'The way before this':'The take before this');tip(b2,w?'The next way to share out the parts, best first':'Another take of it: the same kind, moving differently');b1.disabled=!w&&!now.take;b2.disabled=false;
 if(!w){set(q('.mt-take b'),`Take ${(now.take||0)+1}`);return}
 if(w===ONE){html(q('.mt-cells'),inTurn(now).map(p=>{const at=now[lineOf(p)],say=`${PARTNAME[p]}: ${p==='voice'?'changes':'goes over around'} bar ${Math.round(at)} of the transition. Drag the line in its row to move it`;return `<button data-mt="part" class="mt-m0" title="${esc(say)}" aria-label="${esc(say)}" aria-disabled="true">${PARTNAME[p]}<em>${Math.round(at)}</em></button>`}).join(''));html(q('.mt-rank'),rankOf(k,j));return}
 html(q('.mt-cells'),PARTS4.map((p,n)=>{const x=w[n],to=swapped(j,w,n),t=PARTNAME[p],say=to?`${t}: ${x==='-'?'from neither':`from ${x==='A'?a:b}`}. Click for ${to[n]==='-'?'none':`${to[n]==='A'?a:b}’s`}`:new Set((j.ways||[]).map(y=>y[n])).size<2?`Only ${x==='A'?a:b} has ${p==='voice'?'a voice':p} here`:'One part has to come from the other song';return `<button data-mt="part" data-n="${n}" class="mt-m${x==='-'?'0':x}" title="${esc(say)}" aria-label="${esc(say)}"${to?'':' aria-disabled="true"'}>${t}<em>${x==='-'?'–':x}</em></button>`}).join(''));
 const r=rankOf(k,j);html(q('.mt-rank'),r==='Best fit'?`<b>${r}</b> of ${(j.ways||[]).length}`:r)}
// the takes of a kind: each is found again as it was left (your moves, and the lines you dragged), and another one is always there. TAKEN: {join: {kind and number: what was set by hand}}
const TAKEN=new Map(),OWN=['deck','voice','music','drums'],ownOf=k=>[...OWN,...((JOINS.get(k)||{}).hand?['swap']:[])];
function asTake(k,n){const now=nowOf(k),had=(TAKEN.get(k)||{})[now.blend+n]||{},w=typeof n==='string';return joinsWith(k,{...Object.fromEntries(ownOf(k).map(x=>[x,had[x]??null])),...(w?{who:n===JOINS.get(k).ways[0]&&!Object.keys(had).length?null:n}:{take:n})})}
function goTake(d){const k=CUR,j=JOINS.get(k)||{},now=nowOf(k),l=j.ways,n=(now.take||0)+d;if(now.who===ONE)return;if(now.who&&l)goWay(l[(Math.max(0,l.indexOf(now.who))+d+l.length)%l.length]);else if(j.takes&&n>=0&&n<=9999)takeOn(k,n)}
function partTo(b){const j=JOINS.get(CUR),n=+b.dataset.n,to=j&&nowOf(CUR).who!==ONE&&swapped(j,nowOf(CUR).who,n);if(to)goWay(to);else toast(b.title)}
// (one that plays goes on where it is, in the middle; from anywhere else, or if nothing plays, it starts just before that. The Timeline plays on as it does)
function goWay(w){const k=CUR;if(takeOn(k,w,true)&&!LINEUP&&(!HEAR||HEAR.k!==ALL)&&!(HEAR&&HEAR.k===k&&HEAR.s!=='bad'))play(k,true)}
function takeOn(k,n,mid){const now=nowOf(k),e=entry(k)||{},joins=asTake(k,n);TAKEN.set(k,{...TAKEN.get(k),[now.blend+(now.who||now.take||0)]:Object.fromEntries(ownOf(k).filter(x=>e[x]!=null).map(x=>[x,e[x]]))});if(!change(()=>{ST.joins=joins}))return false;follow(k,mid);return true}
function way(k,b){const was=refused(k,JOINS.get(k)||{},nowOf(k))?ONE:kindOf(nowOf(k));if(b===was)return;const joins=inWay(k,b);LEFT.set(k,{...LEFT.get(k),[was]:entry(k)||null});TRIED.set(k,was);if(change(()=>{ST.joins=joins}))follow(k)}
// whether there is anything to choose about the tempo of the two
const turning=k=>{const j=JOINS.get(k);if(!j)return false;const T=j.tempo||{},n=nowOf(k);return !!(j.on&&T.meet&&(n.moves!=null||n.glide!=null||Math.abs(T.change_a||0)>=.05||Math.abs(T.change_b||0)>=.05))};
// the name of a part's row; where a part of either is left out (as could once be chosen) it says so
const partSays=p=>{const [a,b]=(CUR||'').split('>').map(Number),m=nowOf(CUR).mute,x=m.includes('a '+p),y=m.includes('b '+p),t=PARTNAME[p];return x&&y?`${t} out`:x?`${t}: ${nameOf(b).title}`:y?`${t}: ${nameOf(a).title}`:t};
// what sounds wrong: the server says what to change (mend.py), the mildest thing first; asked again it goes a step further
const WRONG=[['chords','The chords clash','One song’s music waits, then both do'],['early','It comes in too early','Eight bars later'],['late','It comes in too late','Eight bars earlier'],['voice','A voice is cut off','The voices change between two lines'],['busy','Too much at once','Shorter, then with fewer parts']];
function fixes(b){const k=CUR,j=JOINS.get(k),s=j.suggested||{},[a,c]=k.split('>').map(Number),clash=(j.why||[]).some(w=>(w.what==='clutter'||w.what==='key')&&(w.size==='some'||w.size==='big'));
 openMenu(b,[{head:'What’s wrong?'},...WRONG.map(([x,t,note])=>({t,note:x==='chords'&&clash?'They do clash here. '+note:note,act:()=>mend(k,x)})),{sep:1},...[[a,'mt-ca'],[c,'mt-cb']].filter(([i])=>SONGS.has(i)).map(([i,at])=>({t:`${nameOf(i).title} is in another key`,note:`Now ${keyShort(SONGS.get(i)).replace('Unclear','unclear')}`,act:()=>facts(q(`.${at} .mt-facts`),LINEUP?btn('fix'):undefined)})),
  {sep:1},isApart(a,c)?{t:'Let them meet',note:'You keep these two apart',act:keepApart}:{t:'These two don’t suit each other',note:'Suggest an order will never put one next to the other',act:keepApart},...(entry(k)?[{t:'Start over',note:`Back to what was suggested: ${[STYLES[s.blend]&&STYLES[s.blend][0],s.bars&&many(s.bars,'bar'),s.out!=null&&`from bar ${s.out+1}`].filter(Boolean).join(', ')}`,act:()=>{LEFT.delete(k);TAKEN.delete(k);if(change(()=>{ST.joins=ST.joins.filter(j=>pair(j.a,j.b)!==k)}))follow(k)}}]:[])],{cls:'mt-stylesm'})}
// what a change was, said under the ways for as long as the join is left like that. {join: {say, of: what was set}}
const MENDED=new Map();
async function mend(k,what){const n=REV,[a,b]=k.split('>').map(Number);try{const r=await call('fix',{state:ST,a,b,what});if(n!==REV)return;if(!r.set){toast(r.say);return}MENDED.set(k,{say:r.say,of:J1(joinsWith(k,r.set).find(j=>pair(j.a,j.b)===k))});shape(k,r.set)}catch(e){toast(e.message)}}
// which song goes to the other's tempo, and over how many bars it gets there
const GLIDES=[0,4,8,16,32];
function pace(b){const j=JOINS.get(CUR),k=CUR,now=nowOf(k),m=now.moves||'both',g=now.glide??8,[a,c]=k.split('>').map(i=>nameOf(+i).title);
 openMenu(b,[{head:'Who moves'},...[['both','Both','They meet in between'],['a',a,'All the way to the next song’s tempo'],['b',c,'It starts at the first song’s tempo']].map(([x,t,note])=>({t,note,on:x===m,act:()=>shape(k,{moves:x})})),
  {sep:1},{head:'How long that takes'},...GLIDES.map(n=>({t:n?many(n,'bar'):'At once',note:n===8?'Usual':n?'':'On the line, with no glide',on:n===g,act:()=>shape(k,{glide:n})}))],{cls:'mt-stylesm'})}

// ================= beat 1 =================
// Where a song's bars start, settled by ear in a small panel (beat1.js, which Mashup has too). It belongs to the song and is kept
// by the server at once, not in the Mixtape; undo takes it back all the same (its step: {beat: id, was, now}).
async function beatSet(id,moved){const r=await call('beat1',{id,moved},true);[SONGS,FACTS].forEach(m=>{const s=m.get(id);if(s)m.set(id,{...s,beat1:r.beat1})});if(r.one!=null)window.dispatchEvent(new CustomEvent('beat1',{detail:{track:id,one:r.one,beat1:r.beat1}}));renew();draw();judge()}
const PANEL1=BEAT1.panel({into:el,hush:()=>{hush();stop()},has:id=>all().includes(id),listen:(id,moved)=>call('beat1/listen',{id,moved}),
 song:id=>{const s=SONGS.get(id)||FACTS.get(id);return s&&{title:nameOf(id).title,beat1:s.beat1,of:s.tempo&&s.tempo.meter}},
 keep:async(id,moved,b)=>{await beatSet(id,moved);PAST.push({beat:id,was:b.was.by==='you'?b.was.moved:null,now:moved});if(PAST.length>100)PAST.shift();FUTURE.length=0;tagged='';draw()},
 mine:e=>!!(e.target.closest&&e.target.closest('.mt-b1,.mt-facts,#shtray')),
 // under the song's row, or by its name at the join (on: 'mt-ca', 'mt-cb')
 at(b,w,h){const row=$list.querySelector(`.mt-song[data-id="${b.id}"]`),e=LINEUP?btn('fix'):b.on&&!$pane.hidden&&q('.'+b.on+' .mt-facts')||row;if(!e)return null;
  const r=e.getBoundingClientRect(),v=$scroll.getBoundingClientRect(),x=e===row?r.left+38:r.left-20,top=e===row?Math.max(v.top,Math.min(v.bottom,r.bottom)):r.bottom;
  return [Math.max(10,Math.min(innerWidth-w-10,x)),top+6+h<innerHeight-60?top+6:Math.max(10,(e===row?Math.max(v.top,r.top):r.top)-h-6)]}});
// a song in which no beat was found: its own panel (setbeat.js). What it keeps counts here at once
const setBeat=id=>{const b=mk(`<button data-setbeat="${id}" hidden></button>`);document.body.append(b);b.click();b.remove()};
window.addEventListener('songbeat',e=>{const id=e.detail.track;if(!all().includes(id)||e.detail.ready)return;[SONGS,FACTS].forEach(m=>m.delete(id));if(WHY[id])WHY[id]=e.detail.yours?'its beat is set now: press Suggest an order to place it':'no steady beat found';know();VIEWS.clear();renew();draft();draw();judge()});
function beatOpen(id,on='',walk=null){closeMenu();if(!on){const r=$list.querySelector(`[data-id="${id}"]`);if(r)r.scrollIntoView({block:'nearest'})}PANEL1.open(id,on,walk)}
$scroll.addEventListener('scroll',PANEL1.place);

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
// a message with one thing to do about it
function offer(text,label,go){const t=$('toast');clearTimeout(toast.t);t.innerHTML=`${esc(text)} <button id="mtoffer">${esc(label)}</button>`;t.hidden=false;toast.t=setTimeout(()=>t.hidden=true,10000);$('mtoffer').onclick=()=>{t.hidden=true;go()}}
let opening=0;
async function open(name){const n=++opening;try{const r=await call('open',{name});if(n!==opening)return;put(r.state,{name,at:r.updated_at});if(ST.name!==name){ST.name=name;SAVED.J=J();draft();draw()}}catch(e){if(n===opening)say(`“${name}” did not open. ${e.message}`,[['Try again',()=>open(name)],['Cancel',()=>say('')]],true)}}
async function erase(name){const s=SAVED,now=J(),why=WHY;try{await call('delete',{name},true)}catch(e){say(`Not deleted. ${e.message}`,[],true);return}put({},null);
 offer(`Deleted “${name}”`,'Undo',async()=>{try{const r=await call('save',{name,state:JSON.parse(s.J),expected:null},true);leaveThis(()=>{put(JSON.parse(now),{name,at:r.updated_at},why);SAVED.J=s.J;draft();draw()})}catch(e){say(`“${name}” did not come back. ${e.message}`,[],true)}})}
async function menu(b){if(b.getAttribute('aria-expanded')==='true'){closeMenu();return}let l=[],err='';try{l=(await call('list')).mixtapes}catch(e){err=e.message}if(!here())return;
 openMenu(b,[{t:'New Mixtape',act:()=>leaveThis(()=>{put({},null);$name.focus()})},...(ST.songs.length?[{t:'Copy as text',note:'The running order: artist, title, tempo, key',act:copy}]:[]),{sep:1},{head:err||(l.length?'Open':'None saved yet')},...l.map(m=>({t:m.name,note:many(m.songs,'song'),on:!!SAVED&&SAVED.name===m.name,act:()=>leaveThis(()=>open(m.name))})),
  ...(ST.apart.length?[{sep:1},{t:`Songs kept apart (${ST.apart.length})`,act:()=>apartMenu(b)}]:[]),...(SAVED?[{sep:1},{t:`Delete “${SAVED.name}”`,act:()=>erase(SAVED.name)}]:[])],{cls:'mt-files'})}
async function copy(){const t=[ST.name,...ST.songs.map((id,k)=>{const s=SONGS.get(id),m=nameOf(id);return `${k+1}. ${[m.artist,m.title].filter(Boolean).join(' - ')}${s?` · ${tempoOf(s,' to ')}${(s.tempo||{}).bpm?' bpm':''} · ${keyOf(s,' to ')}`:''}`})].filter(Boolean).join('\n');
 try{await navigator.clipboard.writeText(t)}catch(e){const a=mk('<textarea style="position:fixed;opacity:0"></textarea>');a.value=t;B.append(a);a.select();const ok=document.execCommand('copy');a.remove();if(!ok){toast('The browser did not allow copying');return}}toast('Running order copied')}
// ================= the key of a song =================
// As you say it is, for the song and not for this Mixtape alone (kept by the server at once, like beat 1; its undo step: {key: id, was, now})
const NOTES=['C','C#','D','Eb','E','F','F#','G','Ab','A','Bb','B'],yourKey=s=>(s.fixed||[]).includes('key');
const keyNow=s=>{const k=s.key||{},n=x=>x&&x.name,a=n(k.start_was)||n(k.start),b=n(k.end_was)||n(k.end);return a===b?a:null};
async function keySet(id,k){const r=await call('key',{id,key:k},true);renew();draw();judge();if(HEAR&&HEAR.k!==ALL&&HEAR.k.split('>').includes(String(id)))follow(HEAR.k);return r}
async function keyIs(id,k){try{const r=await keySet(id,k);if(JSON.stringify(r.was??null)===JSON.stringify(k))return;PAST.push({key:id,was:r.was??null,now:k});if(PAST.length>100)PAST.shift();FUTURE.length=0;tagged='';draw();toast(k?`${nameOf(id).title} is in ${k}, in every Mixtape`:`${nameOf(id).title}: its key as it was found`)}catch(e){toast(e.message)}}
// Counted at double or half the tempo it was read at: for the song too, in every Mixtape. Its bars are twice or half as many then, so joins shaped by hand with it
// no longer mean the same bars: they go in the same step, after asking (its undo step: {count: id, was, now, s, w: the state on the other side of it})
const yourCount=s=>(s.fixed||[]).includes('count');
async function countSet(id,n,then){const r=await call('count',{id,count:n},true);then();know();VIEWS.clear();renew();draft();draw();judge();if(HEAR&&HEAR.k!==ALL&&!HEAR.order&&HEAR.k.split('>').includes(String(id)))follow(HEAR.k);return r}
function countIs(id,n){const mine=ST.joins.filter(j=>j.a===id||j.b===id),name=nameOf(id).title,go=async()=>{say('');let was;try{const r=await countSet(id,n,()=>{was=snap();ST.joins=ST.joins.filter(j=>j.a!==id&&j.b!==id)});
   PAST.push({count:id,was:r.was??null,now:n,...was});if(PAST.length>100)PAST.shift();FUTURE.length=0;tagged='';draw();toast(n?`“${name}” is counted at ${dec(r.bpm)} bpm, in every Mixtape`:`“${name}”: its tempo as it was found`)}catch(e){toast(e.message)}};
 if(!mine.length){go();return}
 say(`“${name}” would have ${n===2?'twice as many':n===.5?'half as many':'other'} bars, so ${mine.length===1?'the join you shaped with it no longer fits and is':`the ${mine.length} joins you shaped with it no longer fit and are`} worked out again. Undo brings ${mine.length===1?'it':'them'} back.`,[[n===2?'Double the tempo':n===.5?'Halve the tempo':'As it was found',go],['Cancel',()=>say('')]])}
const pinItems=id=>[{head:'In the order'},...[['first','Keep it first'],['last','Keep it last'],...(ST.songs.includes(id)?[['here','Keep it here']]:[])].map(([at,t])=>({t,on:pinOf(id)===at,note:pinOf(id)===at?'Click to let it go':at==='here'?'Suggest an order leaves it at this place':'When you press Suggest an order',act:()=>pin(id,at)}))];
function facts(b,by=b){const id=+b.dataset.song,s=SONGS.get(id)||FACTS.get(id);if(!s||waits(id)){openMenu(by,pinItems(id),{cls:'mt-keysm'});return}const bpm=(s.tempo||{}).bpm,counts=!bpm?[]:yourCount(s)?[{t:'As it was found',note:`You had it counted at ${dec(bpm)}`,act:()=>countIs(id,null)}]:[[.5,'Half the tempo'],[2,'Double the tempo']].filter(([n])=>bpm*n>=40&&bpm*n<=250).map(([n,t])=>({t,note:`${dec(bpm*n)} instead of ${dec(bpm)}`,act:()=>countIs(id,n)}));
 if(mineBeat(s))counts.splice(0,9,{t:'Set the beat…',note:`${dec(bpm)}, as you set it`,act:()=>setBeat(id)});const now=keyNow(s),m=/^([A-G][#b]?)(m?)$/.exec(now||''),of=m?NOTES.indexOf(m[1])<0?{'C#':1,Db:1,'D#':3,'Gb':6,'G#':8,'A#':10}[m[1]]:NOTES.indexOf(m[1]):-1,at=(n,min)=>NOTES[(n+12)%12]+(min?'m':'');
 const near=of<0?[]:m[2]?[[at(of),'Same home note, major'],[at(of+3),'The same notes, major']]:[[at(of,1),'Same home note, minor'],[at(of-3,1),'The same notes, minor']],box=mk('<div class="mt-keys"></div>');
 NOTES.forEach((n,i)=>['','m'].forEach(x=>{const e=mk(`<button role="menuitemradio" aria-checked="${of===i&&!!m[2]===!!x}" class="${of===i&&!!m[2]===!!x?'sh-on':''}">${n+x}</button>`);e.onclick=()=>{closeMenu();keyIs(id,n+x)};box.append(e)}));
 openMenu(by,[{head:`The key of ${nameOf(id).title}`},...near.map(([t,note])=>({t,note:`${note}: often mixed up`,act:()=>keyIs(id,t)})),...(yourKey(s)?[{t:'As it was found',note:'Take your correction back',act:()=>keyIs(id,null)}]:[]),{sep:1},box,...(s.beat1?[{sep:1},{t:'Beat 1',note:'Hear where its bars start, and move it if it is wrong',act:()=>beatOpen(id,b.closest('.mt-ca')?'mt-ca':b.closest('.mt-cb')?'mt-cb':'')}]:[]),...(counts.length?[{sep:1},{head:'Its tempo'},...counts]:[]),{sep:1},...pinItems(id)],{cls:'mt-keysm'})}

// ================= clicks and keys =================
const DO={reauto,menu,vlist:()=>viewTo(false),vline:()=>viewTo(true),unloop:()=>LINE.key({key:'Escape'},()=>{}),orders:()=>ordersOpen(!ORD.on),swap:b=>{const id=+b.closest('[data-id]').dataset.id;offersOpen(OFFERS.q&&OFFERS.q.id===id?null:{id})},bridge:()=>{const [a,b]=CUR.split('>').map(Number);offersOpen({a,b})},offers:()=>offersOpen(null),edit:b=>edit(b.closest('[data-join]').dataset.join),thisone:()=>{if(HEAR&&HEAR.near)edit(HEAR.near)},beat:b=>{const c=b.closest('.mt-cap'),id=+b.dataset.song;if(PANEL1.now&&PANEL1.now.id===id)PANEL1.close();else beatOpen(id,c?c.matches('.mt-ca')?'mt-ca':'mt-cb':'')},check:()=>{const ids=unsure();if(ids.length)beatOpen(ids[0],'',{ids,i:0})},facts,fix:fixes,kind:()=>kindsOpen(!KINDS,true),rec:()=>record(),takeb:()=>goTake(-1),taken:()=>goTake(1),part:b=>partTo(b),blend:b=>b.matches('[aria-disabled]')?toast(b.dataset.say):way(CUR,b.dataset.b),why:b=>{const w=q('.mt-because');w.hidden=!w.hidden;b.setAttribute('aria-expanded',!w.hidden);if(!w.hidden)w.scrollIntoView({block:'nearest'})},retry:b=>retry([+b.closest('[data-id]').dataset.id]),undo:()=>step(true),redo:()=>step(false),copy,save:()=>save(),suggest,weave:weaveOpen,wshut:()=>$dlg.close(),wall:WV.all,wnone:WV.none,wgo:weaveGo,wipe,all:toggleAll,send,als:ALS.press,add:()=>addOpen($add.hidden),shut:()=>addOpen(false),clear:ADD.none,put:addPicked,again:b=>(b.closest('.mt-dlg')?WV:ADD).find(0),anybpm:()=>{anyTempo(true);WV.find(0)},
 hear:()=>toggleJoin(CUR),closer:()=>PIC.closer(!PIC.near),next:()=>{const k=nextOf(CUR);if(k){play(k);show(k)}},play:b=>toggleJoin(b.closest('[data-join]').dataset.join),remove:b=>remove(+b.closest('[data-id]').dataset.id)};
el.addEventListener('click',e=>{const n=e.target.closest('[data-mtnote]');if(n){NOTE.acts[+n.dataset.mtnote][1]();return}
 const b=e.target.closest('[data-mt]');if(b){if(!b.disabled)DO[b.dataset.mt](b);return}const l=e.target.closest('.mt-line');if(l)pick(l.closest('[data-join]').dataset.join)});
$list.addEventListener('focusin',e=>{const j=e.target.matches('.mt-line:focus-visible')&&e.target.closest('[data-join]');if(j&&!HEAR&&CUR!==j.dataset.join)pick(j.dataset.join)});
const typing=t=>!!t&&(t.isContentEditable||/^(TEXTAREA|SELECT)$/.test(t.tagName)||t.tagName==='INPUT'&&!['checkbox','radio','button','range'].includes(t.type));
const saveKey=()=>{if(dirty())save();else toast(SAVED?'Already saved':'There is nothing to save yet')};
let spaceDown=false,clicked=null;  // clicked: the button the mouse pressed last. It keeps the focus, but Space is not for it (reached by Tab, it is)
window.addEventListener('pointerdown',e=>{clicked=e.target.closest&&e.target.closest('button')},true);
window.addEventListener('keydown',e=>{if(!here()||e.isComposing)return;const t=e.target,on=t.closest?s=>t.closest(s):()=>null,key=e.key.toLowerCase(),mod=e.metaKey||e.ctrlKey,own=()=>{e.preventDefault();e.stopImmediatePropagation()};
 if($dlg.open){if(key==='escape'){if(!on('.sh-type')){own();$dlg.close()}}else if(mod&&key==='s')own();else if(!mod&&key!=='tab'&&!on('button,input,.mt-pick,.sh-num'))e.stopImmediatePropagation();return}  // (what to weave: nothing behind it hears a key)
 if(ALS.open){if(mod&&key==='s')own();else if(key!=='escape'&&key!=='tab'&&!on('button'))e.stopImmediatePropagation();return}  // (what it comes to: nothing behind it hears a key; Escape closes it)
 if(on('.dock,.sh-menu,#modal')||$('khelp')&&!$('khelp').hidden)return;  // (the sketch at the foot, a menu and a dialog keep their own keys)
 if(DECK.key(e)){own();return}
 if(PANEL1.key(e))return;  // (the panel has the keys while it is open)
 if(typing(t)){if(mod&&key==='s'&&!e.shiftKey&&!e.altKey){own();if(t===$name)rename();saveKey()}else if(key==='escape'&&t===$q){own();addOpen(false)}return}
 if(LINEUP&&e.key===' '&&(!HEAR||HEAR.s==='bad')&&SH.mashupPlays?.()){own();SH.stopAll();spaceDown=true;return}
 if(LINEUP&&!mod&&!document.querySelector('.sh-menu')&&!(on('[data-lh]')&&(e.key==='ArrowLeft'||e.key==='ArrowRight'))&&!(t.tagName==='BUTTON'&&t!==clicked&&(e.key===' '||e.key==='Enter'))&&LINE.key(e,own)){if(e.key===' ')spaceDown=true;return}
 if(mod&&!e.altKey){if(key==='z'){own();step(!e.shiftKey)}else if(key==='s'&&!e.shiftKey){own();saveKey()}return}
 if(key==='escape'){own();if(PASS)passEnd();else if(HAND)PIC.cancel();else if(DRAG)dragEnd(false);else if(document.querySelector('.sh-menu'))closeMenu();else if(!$add.hidden)addOpen(false);else if(ORD.on)ordersOpen(false);else if(OFFERS.on)offersOpen(null);else if(PIC.near)PIC.closer(false);else if(KINDS){kindsOpen(false,true);btn('kind').focus({preventScroll:true})}return}
 if(e.key==='Tab')clicked=null;const up=e.key==='ArrowUp';if(up||e.key==='ArrowDown'){const g=on('.mt-grip');
  if(e.altKey&&g){own();const id=+g.closest('[data-id]').dataset.id,w=ST.songs.includes(id)?'songs':'aside',i=ST[w].indexOf(id);if(up?i:i<ST[w].length-1)move(id,w,up?i-1:i+2);return}
  if(mod||e.altKey||e.shiftKey||on('.mt-add,.mt-ords,.mt-offers'))return;own();walk(up?-1:1);return}
 const right=e.key==='ArrowRight';if(right||e.key==='ArrowLeft'){if(mod||on('.mt-add'))return;own();const h=on('[data-h],[data-lh]');nudge(h?h.dataset.h||h.dataset.lh:e.shiftKey?'end':'move',right?1:-1,e.altKey);return}  // (what is held in the picture, reached by Tab, moves by the same keys)
 if(e.altKey||e.shiftKey)return;
 if(e.key==='Enter'&&on('.mt-line')){own();pick(on('[data-join]').dataset.join);return}
 if(e.key===' '){if(on('.mt-add .mt-pick')||t.tagName==='BUTTON'&&t!==clicked&&!on('.mt-join'))return;own();spaceDown=true;if(!e.repeat){if((!HEAR||HEAR.s==='bad')&&SH.mashupPlays?.())SH.stopAll();else if(HEAR&&(HEAR.k===ALL||HEAR.order))stop();else if(CUR)toggleJoin(CUR)}return}
 if(key==='r'&&!e.repeat&&JOINS.has(CUR)&&!on('.mt-add')){own();record();return}
 if(/^[1-9]$/.test(e.key)&&JOINS.has(CUR)&&!on('.mt-add')){own();const b=WHOLE[e.key-1],j=JOINS.get(CUR);if((j.styles||[]).length&&!(j.cant||{})[b])way(CUR,b)}},true);
window.addEventListener('keyup',e=>{if(e.key!==' '||!spaceDown)return;spaceDown=false;e.preventDefault();e.stopImmediatePropagation()},true);  // (a focused button would act on the release)

// ================= coming and going =================
lend(LINEUP);views();kindsOpen(!LINEUP&&kindsKept());
let was=false;
function sync(){const now=here();if(now===was)return;was=now;el.hidden=!now;if(!now){clearTimeout(walkT);aheadN++;noOthers();if(PASS)passEnd();if(HEAR&&HEAR.a){flow++;flowAll++;HEAR.next=false}else stop();letGo(()=>true);   // (what sounds goes on, with its Stop in the top bar; what was only being made is dropped)
 if(viewC)viewC.abort();viewC=null;clearTimeout(againT);PIC.cancel();PANEL1.close();dragEnd(false);closeMenu();if($dlg.open)$dlg.close();ALS.shut();return}know();draw();judge();sent(true);if(!ALS.now)ALS.look(true);LINE.opened();tick()}
new MutationObserver(sync).observe(B,{attributes:true,attributeFilter:['data-shp']});  // (the frame writes where it is there, whichever way it went)
sync();
SH.mixtape={stop,get heard(){if(!HEAR||HEAR.s==='bad')return null;return HEAR.k===ALL?ST.name:HEAR.k.split('>').map(i=>nameOf(+i).title).join(' into ')},get state(){return ST},get plan(){return PLAN},get hearing(){return HEAR},get sending(){return SENT},carry,meetAt:SH.mixSound.meetAt,get line(){return LINE},get timeline(){return LINEUP},get current(){return CUR},get picture(){return PIC},get tape(){return TAPE},get orders(){return ORD},get offers(){return OFFERS},get set(){return ALS},get beat(){return PANEL1.now},get live(){return LIVE},get recording(){return !!PASS},record:()=>{if(here())record()},midi:(c,v)=>here()&&DECK.midi(c,v),
 get settled(){return KNOWN===REV&&!BUSY&&!HAND&&(!CUR||LINEUP&&!(JOINS.get(CUR)||{}).hand||(VIEWS.get(CUR)||{}).rev===REV)},get ready(){return [...READY].filter(([k])=>file(k)).map(([k])=>k)}};  // (for the tests and the console)
})();
