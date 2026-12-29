// A Vocal Chopper's voices: a chip for each song's phrase it is cut from, and the one place to change it. A chip plays its phrase as it is
// sung, in the mix's time and key; Next puts the next voice that suits the mix in its place; Choose… opens a list of them (the server's:
// api/stems/voices, those you kept first), with a field for any song or vocal of yours, and the bars it takes of its song.
//
// Changing one voice leaves the others, the pattern and every setting: its keys take the new words (mx-chopper.js vcKeep), and in a chopper
// of whole words only their notes are chosen again (mx-words.js). One undo step.
//
// Heard by itself (hear): from the next bar line while the mix plays, the chopper's own line held back meanwhile (vcHush); at once when it doesn't.
(window.MASHUP=window.MASHUP||{}).chopVoices=function({clean=()=>'',MX,AC,api,phrase,state,barLenM,chain,apply,skIsVC,vcBars,vcDealN,vcHush,vcWas,vcLoopName,vcLoopCol,vcPickHTML,skNum,hpush,skChanged,sync,draw,UN,TR,role,L,lyS,lyLoad,lyMark,lySvg,F_}){
 const el=(k,v)=>document.querySelector(`[data-xk="${CSS.escape(k)}"]${v||''}`),at=x=>`${x.track??x.bounce}:${x.bar0||0}:${x.n||0}`;
 const songOf=t=>(MX.songs||[]).find(s=>s.track===t);
 // ---------- which voices suit: kept while the rest of the mix, its tempo and key are as they were
 // LISTS {track id: {key, list, more, got: how many the server gave, wait}}, USED {track id: the songs Next has put in}
 const LISTS=new Map(),USED=new Map();
 const keyOf=id=>{const o=state();Object.keys(o.slots).forEach(k=>{if(k===id||k.startsWith(id+'~'))delete o.slots[k]});return JSON.stringify(o)};
 function list(id,more){const key=keyOf(id),p=MX.slots[id];let l=LISTS.get(id);if(!l||l.key!==key)LISTS.set(id,l={key,list:[],more:true,got:0,wait:null});
  if(l.wait||l.list.length&&!more||!l.more)return l.wait||Promise.resolve(l);
  const rec=(MX.recent[id]||[]).filter(Number.isInteger).slice(-30);if(!l.avoid)l.avoid=rec;   // (the same songs left out from page to page)
  return l.wait=api('api/stems/voices',{state:state(),slot:id,n:8,avoid:l.avoid,offset:l.got,bars:vcDealN(p)}).then(r=>{const had=new Set(l.list.map(at));l.got+=(r.voices||[]).length;l.more=!!r.more&&!!(r.voices||[]).length;l.list.push(...(r.voices||[]).filter(v=>!had.has(at(v))));return l}).finally(()=>{l.wait=null})}
 // a song by name: its bars that suit, asked for when it is heard or taken
 async function whole(id,v){if(v.bar0!=null||v.bounce)return v;const p=MX.slots[id],r=await api('api/stems/pick',{stem:'vocals',slot:id,state:state(),track:v.track,n:vcDealN(p),free_tempo:true,...(p.words?{words:1}:{})});if(!r||!r.part)throw Error('it has no vocal that fits here');
  return Object.assign(v,{bar0:r.part.bar0,n:r.part.n||vcDealN(p),k:r.part.k||1,semis:r.part.semis||0})}

 // ---------- in its place
 // BUSY 'id:j' while it is looked for; TURN: the latest change asked for: an answer to one before it is dropped; WAIT: Next pressed meanwhile (the last
 // press of it), done as soon as this one is known. LIMIT ms: no answer by then is none
 let BUSY=null,TURN=0,WAIT=null;const LIMIT=30000,within=x=>{let t;return Promise.race([x,new Promise((_,no)=>{t=setTimeout(()=>no(Error('the server did not answer')),LIMIT)})]).finally(()=>clearTimeout(t))};
 // what you did with a voice, kept with the mix you did it in (the server's: mix/singers.py voice_log); nothing waits for it
 const seen=v=>({track:v.track,bar0:v.bar0||0,n:v.n||4,semis:v.semis||0,kept:!!v.kept});
 function note(id,did,v,was,from){if(v&&v.track!=null&&!v.bounce)api('api/stems/voiced',{state:state(),slot:id,did,voice:seen(v),...(was&&was.track!=null?{instead:{track:was.track,bar0:was.bar0||0,n:was.n||4}}:{}),...(from?{offered:from.filter(x=>x.track!=null&&x.bar0!=null&&!x.bounce).map(seen)}:{})}).catch(()=>{})}
 async function use(id,j,v,did='choose'){const put=MX._put,p=MX.slots[id],from=did==='choose'?SHOWN.slice():null;if(!skIsVC(p)||!p.loops[j]||p.lock)return false;stop();const me=++TURN;BUSY=`${id}:${j}`;draw();
  try{await within(whole(id,v))}catch(e){if(me===TURN){BUSY=null;toast(e.message);draw();waiting()}return false}
  if(me!==TURN)return false;BUSY=null;if(put!==MX._put||MX.slots[id]!==p||!p.loops[j]){draw();waiting();return false}
  const l={track:v.track??null,bar0:v.bar0||0,n:v.n||vcDealN(p),k:1,semis:p.words?0:v.semis||0,artist:v.artist||'',title:v.title||''};if(v.bounce)l.bounce=v.bounce;if(v.words)l.words=v.words;
  note(id,did,v,p.loops[j],from);UN.t=0;vcWas(p,j);p.loops[j]=l;if(!(p.chops||[]).length)p._roll1=1;if(!j){p.artist=l.artist;p.title=l.title}if(MX.vcPick&&MX.vcPick.id===id)MX.vcPick=null;
  if(l.track!=null){const rec=MX.recent[id]||(MX.recent[id]=[]);rec.push(l.track);if(rec.length>80)rec.splice(0,rec.length-80);try{localStorage.setItem('dcStemsRecent',JSON.stringify(MX.recent))}catch(e){}}
  hpush(id);p._loading=true;skChanged(id,true);waiting();return true}
 const waiting=()=>{if(WAIT&&!BUSY){const w=WAIT;WAIT=null;next(...w)}};
 // the next that suits, none of a song it has or has had; without the list: a deal, as the die was
 async function next(id,j){if(BUSY){WAIT=[id,j];return}const p=MX.slots[id],put=MX._put;if(!skIsVC(p)||!p.loops[j]||p.lock)return;const me=++TURN;BUSY=`${id}:${j}`;draw();let v=null;
  try{for(let l=await within(list(id));;l=await within(list(id,true))){const no=new Set([...(USED.get(id)||[]),...p.loops.map(x=>x.track)]);v=l.list.find(x=>!no.has(x.track));if(v||!l.more)break}}catch(e){}
  if(v){if(!USED.has(id))USED.set(id,new Set());USED.get(id).add(v.track);v={...v}}
  else if(me===TURN){USED.delete(id);try{const r=await within(api('api/stems/pick',{stem:'vocals',slot:id,state:state(),avoid:(MX.recent[id]||[]).filter(Number.isInteger).slice(-60),n:vcDealN(p),deal:'dice',fav:!!MX.favOnly,free_tempo:true,...(p.words?{words:1}:{})}));v=r&&r.part;if(!v)toast('No other voice suits this mix.')}catch(e){toast('No other voice came: '+e.message)}}
  if(me===TURN){BUSY=null;if(v&&put===MX._put&&MX.slots[id]===p&&p.loops[j])await use(id,j,v,'next');else draw()}
  waiting()}

 // ---------- heard by itself. PLAY {k: what is heard ('id:j', or 'id:j:' and the voice in the list), id, src, g, t, end, t0: the clock's, on}
 let PLAY=null,TOK=0,WATCH=0;
 function stop(){const x=PLAY;TOK++;PLAY=null;clearInterval(WATCH);if(!x)return;const now=AC.currentTime;if(x.g){try{x.g.gain.cancelScheduledValues(now);x.g.gain.setTargetAtTime(0,now,.01);x.src.stop(now+.08)}catch(e){}vcHush(x.id,null,now)}lit()}
 // the source bars of a voice as a loop of the mix: as many of its bars to one of the mix's as need the least stretching. A whole song: from where it is first sung
 function span(p,v,j){let bar0=v.bar0||0,n=v.n||vcBars(p);if(n>16){const m=p._vm,b=m&&(m.bits||[]).find(b=>b[0]===j),bar=b&&m.lbar[j];bar0=bar>0?Math.floor(b[3]/bar+1e-3):0;n=4}
  const bpm=(songOf(v.track)||{}).bpm,k=bpm?[.5,1,2].sort((a,b)=>Math.abs(Math.log(bpm/(MX.bpm*a)))-Math.abs(Math.log(bpm/(MX.bpm*b))))[0]:1;return {...v,bar0,n:Math.max(1,Math.round(n/k)),k}}
 async function hear(k,id,j,v){if(PLAY&&PLAY.k===k){stop();return}stop();const tok=++TOK,p=MX.slots[id];PLAY={k,id};lit();if(AC.state!=='running')AC.resume();
  let buf;try{const w=span(p,await whole(id,v),j);buf=await phrase({...w,semis:w.semis||0})}catch(e){if(tok===TOK){PLAY=null;lit();toast(`This voice can’t be heard: ${e.message}`)}return}
  if(tok!==TOK||MX.slots[id]!==p)return;chain(id);apply(id);const g=AC.createGain(),src=AC.createBufferSource(),bar=barLenM(),on=MX.on,t=on?MX.t0+Math.ceil((AC.currentTime+.12-MX.t0)/bar)*bar:AC.currentTime+.05,end=t+buf.duration;
  src.buffer=buf;src.connect(g);g.connect(p.mute||MX.order.some(s=>MX.slots[s]&&MX.slots[s].solo)&&!p.solo?MX.master:p._c.in);g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(1,t+.004);g.gain.setValueAtTime(1,end-.03);g.gain.linearRampToValueAtTime(0,end);src.onended=()=>{src.disconnect();g.disconnect()};src.start(t);
  PLAY={k,id,src,g,t,end,t0:MX.t0,on,p};if(on)vcHush(id,t,end);lit();
  WATCH=setInterval(()=>{const x=PLAY;if(!x||!x.src)return;if(MX.on!==x.on||MX.t0!==x.t0&&x.on||MX.slots[x.id]!==x.p||AC.currentTime>x.end){stop();return}if(!x.lit&&AC.currentTime>=x.t){x.lit=1;lit()}},50)}
 const mark=(b,k)=>{const on=!!PLAY&&PLAY.k===k,go=on&&PLAY.src&&AC.currentTime>=PLAY.t;b.classList.toggle('on',!!go);b.classList.toggle('wait',on&&!go);b.setAttribute('aria-pressed',on);b.firstElementChild.textContent=on?'■':'▶'};
 const lit=()=>document.querySelectorAll('[data-vvhear]').forEach(b=>mark(b,b.dataset.vvhear));

 // ---------- the list. O {id, j, q: what is looked for, err}
 let O=null;
 const mine=(id,q)=>{const out=[];MX.order.forEach(s=>{const v=MX.slots[s];if(role(s)==='vocals'&&v&&v.track!=null&&!v.bounce)out.push({track:v.track,bar0:v.bar0||0,n:TR.srcBars(v.n||1,v.k||1),artist:v.artist||'',title:v.title||'',why:'in this mix'})});
  (lyS().list||[]).filter(x=>x.part&&x.part.bounce&&x.role==='vocals').slice(0,q?200:4).forEach(x=>out.push({track:x.part.track??null,bar0:x.part.bar0||0,n:x.part.n||1,bounce:x.part.bounce,artist:x.part.artist||'',title:x.part.title||x.name||'',why:'bounced'}));return out};
 // any song or vocal loop by its name
 function found(id,q){const T=q.toLowerCase().split(/\s+/).filter(Boolean),ok=(a,b)=>{const s=`${a||''} ${b||''}`.toLowerCase();return T.every(t=>s.includes(t))},out=mine(id,q).filter(v=>ok(v.artist,v.title));
  (MX.songs||[]).filter(s=>(s.stems||[]).includes('vocals')&&ok(s.artist,s.title)).slice(0,12).forEach(s=>out.push({track:s.track,artist:s.artist||'',title:s.title||'',why:`${Math.round(s.bpm)} bpm${s.key?' · '+s.key:''}`}));
  for(const r of S){if(out.length>=24)break;const c=r[F_.cat];if((c==='Vocals'||c==='Vocal Atmospheres')&&r[F_.kind]==='loop'&&+r[F_.bars]>0&&!r[F_.parent]&&!TASTE.disliked.has(r[F_.path])&&ok(r[F_.artist],r[F_.title]))out.push({track:null,bar0:0,n:+r[F_.bars],bounce:r[F_.path],artist:r[F_.artist]||'',title:r[F_.title]||'',why:'a loop of your library'})}
  return out}
 const rows=()=>O.q.trim()?found(O.id,O.q.trim()):[...((LISTS.get(O.id)||{}).list||[]),...mine(O.id)];
 let SHOWN=[];
 const nameOf=v=>`${esc(v.artist||'')}${v.artist&&v.title?' — ':''}${esc(v.title||'')}`,isIn=(p,v)=>p.loops.findIndex(l=>(l.track??null)===(v.track??null)&&(l.bounce||null)===(v.bounce||null)&&v.bar0!=null&&(l.bar0||0)===v.bar0);
 const loves=v=>v.track!=null&&!v.bounce&&v.bar0!=null;
 function rowsHTML(){const {id,j}=O,p=MX.slots[id],l=LISTS.get(id)||{},q=O.q.trim();SHOWN=rows();
  const row=(v,i)=>{const now=isIn(p,v),k=`${id}:${j}:${i}`,fav=loves(v)&&lyMark.has(v);return `<div class="vcv-row${now>=0?' now':''}"><button type="button" class="vcv-hear" data-vvhear="${k}" data-xk="vv:h:${k}" aria-label="Hear this voice" title="hear it as it is sung, in the mix’s time and key"><i>▶</i></button>
   <button type="button" class="vcv-use" data-vvuse="${k}" data-xk="vv:u:${k}" title="put it in this voice’s place" ${now===j?'aria-current="true"':''}><b>${nameOf(v)}</b>${v.words?`<q>${esc(v.words)}</q>`:''}</button><span class="sub">${v.kept?'<em>kept</em> ':''}${esc(now===j?'this one':now>=0?'in this chopper':v.why||'')}</span>
   ${loves(v)?`<button type="button" class="vcv-love${fav?' on':''}" data-vvlove="${k}" data-xk="vv:l:${k}" aria-pressed="${fav}" aria-label="Keep this voice" title="${fav?'kept in Layers: click to take it out':'keep this voice for next time (in Layers)'}">${lySvg('heart')}</button>`:'<span></span>'}</div>`};
  const none=q?`Nothing of yours is called “${esc(q)}”.`:l.wait?'Looking for voices that suit this mix…':O.err?`The list could not be made: ${esc(O.err)}`:'No voice here suits this mix. Look for a song by its name.';
  return `${SHOWN.map(row).join('')||`<p class="sub">${none}</p>`}${!q&&l.wait&&SHOWN.length?'<p class="sub">Looking for more…</p>':''}`}
 function panel(id,p){if(!O||O.id!==id)return'';if(!p.loops[O.j]){O=null;return''}const {j}=O,l=p.loops[j],pick=MX.vcPick&&MX.vcPick.id===id&&MX.vcPick.j===j,more=(LISTS.get(id)||{}).more;
  return `<section class="vcv" data-xk="vv:panel" tabindex="-1" aria-label="Choose a voice">
   <div class="vcv-top"><b>In place of ${nameOf(l)||'this voice'}</b><input type="search" data-vvq data-xk="vv:q" placeholder="Any song or vocal…" aria-label="Look for a song or a vocal" value="${esc(O.q)}"><span class="mxx-sp"></span>${l.track!=null&&!l.bounce?`<button type="button" class="vcv-bars${pick?' on':''}" data-vcpick="${id}:${j}" data-xk="vv:bars" aria-expanded="${pick}" title="which bars of this song it takes">Its bars…</button>`:''}<button type="button" class="mxx-close" data-vvclose data-xk="vv:x" aria-label="Close" title="close (Escape)">×</button></div>
   ${vcPickHTML(id,p)}<div class="vcv-list" data-vvlist data-xk="vv:list" tabindex="-1">${rowsHTML()}</div>
   <div class="vcv-end"><button type="button" class="tbtn" data-vvmore data-xk="vv:more" ${more&&!O.q.trim()?'':'disabled'}>More voices</button></div></section>`}
 function paint(){const e=O&&document.querySelector('[data-vvlist]');if(!e)return;const f=document.activeElement,k=f&&e.contains(f)&&f.dataset.xk;e.innerHTML=rowsHTML();lit();const m=document.querySelector('[data-vvmore]'),l=LISTS.get(O.id);if(m)m.disabled=!(l&&l.more)||!!O.q.trim();if(k){const b=el(k);if(b)b.focus({preventScroll:true})}}
 function fill(more){const o=O;o.err='';const w=list(o.id,more);paint();w.then(()=>{},e=>{o.err=e.message}).then(()=>{if(O===o)paint()})}
 function open(id,j){stop();if(O&&O.id===id&&O.j===j){close();return}O={id,j,q:'',err:''};MX.vcPick=null;lyLoad();draw();fill();const e=el('vv:panel');if(e)e.focus({preventScroll:true})}
 function close(){const o=O;O=null;stop();if(o&&MX.vcPick&&MX.vcPick.id===o.id)MX.vcPick=null;draw();const b=o&&el(`vv:c:${o.id}:${o.j}`);if(b)b.focus({preventScroll:true})}
 // the row of chips
 function html(id,p){if(O&&O.id===id&&!MX.slots[id])O=null;
  const chip=(l,i)=>{const k=`${id}:${i}`,busy=BUSY===k;return `<span class="vcloop" style="--lc:${vcLoopCol(i)}"><button type="button" class="vcv-hear" data-vvhear="${k}" data-xk="vv:h:${k}" aria-label="Hear voice ${i+1} by itself" title="${esc(vcLoopName(l,p))}${l._err?' · failed: '+esc(l._err):''} · click: hear it as it is sung, in the mix’s time and key"><i>▶</i> <span>${esc(l.artist||'')}${l.artist&&l.title?' — ':''}${esc(l.title||'')}${l.words?` <q>${esc(l.words)}</q>`:''}</span></button>${skNum('vcsemi',k,'Song pitch',Array.from({length:25},(_,q)=>[q-12,`${q>=12?'+':'−'}${Math.abs(q-12)} st`]),Math.max(-12,Math.min(12,Math.round(+l.semis||0))),'this song\'s chops up or down (in the key while Tune is on)',0)}<button type="button" class="vcv-next" data-vvnext="${k}" data-xk="vv:n:${k}" title="the next voice that suits the mix, in this one’s place (the others, the pattern and the settings stay)" ${p.lock?'disabled':''}>${busy?'…':'Next'}</button><button type="button" class="vcv-next${O&&O.id===id&&O.j===i?' on':''}" data-vvopen="${k}" data-xk="vv:c:${k}" aria-expanded="${!!O&&O.id===id&&O.j===i}" title="choose the voice, or which bars of its song" ${p.lock?'disabled':''}>Choose…</button><button type="button" class="skx" data-skx="${k}" aria-label="Take this voice out" title="take this voice out" ${p.loops.length<2?'disabled':''}>×</button></span>`};
  return `<div class="vcloops" role="group" aria-label="Voices">${(p.loops||[]).map(chip).join('')}</div>${clean(id,p)}${panel(id,p)}`}
 const split=k=>{const [id,j,i]=k.split(':');return [id,+j,i==null?null:SHOWN[+i]]};
 L.addEventListener('click',e=>{if(st.tab!=='M'||!e.target.closest)return;const b=e.target.closest('[data-vvhear],[data-vvnext],[data-vvopen],[data-vvuse],[data-vvlove],[data-vvclose],[data-vvmore]');if(!b)return;const d=b.dataset;
  if(d.vvhear){const [id,j,v]=split(d.vvhear),p=MX.slots[id];if(v)hear(d.vvhear,id,j,v);else if(p&&p.loops[j]){const s=(((MX.info||{}).slots||{})[`${id}~${j}`]||{}).semis||0;hear(d.vvhear,id,j,{...p.loops[j],semis:s})}}
  else if(d.vvnext)next(...split(d.vvnext));else if(d.vvopen)open(...split(d.vvopen));
  else if(d.vvuse){const [id,j,v]=split(d.vvuse);if(v&&isIn(MX.slots[id],v)!==j)use(id,j,v)}
  else if(d.vvlove){const [id,,v]=split(d.vvlove);if(v){note(id,lyMark.has(v)?'unheart':'heart',v);lyMark(v).then(paint)}paint()}
  else if('vvclose' in d)close();else fill(true)});
 L.addEventListener('input',e=>{if(O&&e.target.matches&&e.target.matches('[data-vvq]')){O.q=e.target.value;stop();paint()}});
 L.addEventListener('keydown',e=>{if(!O||!e.target.closest||!e.target.closest('.vcv'))return;const box=e.target.matches('input'),B=[...document.querySelectorAll('.vcv-use')],i=B.indexOf(e.target);
  if(e.key==='Escape'){if(box&&O.q){O.q='';e.target.value='';paint()}else close()}
  else if((e.key==='ArrowDown'||e.key==='ArrowUp')&&B.length&&!e.target.closest('.vcpick')){const to=i<0?0:i+(e.key==='ArrowDown'?1:-1);if(to<0)(document.querySelector('[data-vvq]')||B[0]).focus();else(B[Math.min(B.length-1,to)]).focus()}
  else return;e.preventDefault();e.stopImmediatePropagation()},true);
 return {html,open,close,next,use,hear,stop,list,lit,get now(){return {O,PLAY,BUSY,LISTS}}};
};
