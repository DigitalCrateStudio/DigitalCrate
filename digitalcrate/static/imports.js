// What an import makes of a song: everything any tool needs, or samples only. One choice for every place an import starts from (the
// Import page's own songs, a link or a file or a folder, Scout), kept for the next time. Used by the library's page (studio.js loads it) and
// by activity.html. What each costs comes from the server (ready.py COST), by the song.
//
//   IMPORTS.what()            'all' or 'samples'
//   IMPORTS.choice()          the two, as HTML; IMPORTS.wire(el, then) makes those in el work
//   IMPORTS.menu()            the same as one menu, where there is little room
//   IMPORTS.know(own)         asks the server what a song costs (own: one of your music folder's: it is separated the quicker way)
//   IMPORTS.said(cost)        a cost in words: {secs, clean, gb}
// It also opens the panel that sets the beat of a song in which none was found (setbeat.js), for any button with data-setbeat="its track":
// it is on every page such a button can be on.
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-setbeat]');if(!b)return;e.preventDefault();
 const go=()=>window.SETBEAT.open(+b.dataset.setbeat,b);if(window.SETBEAT){go();return}const s=document.createElement('script');s.src='studio/setbeat.js';s.onload=go;document.head.append(s)});
window.IMPORTS=(()=>{
 const KEY='dcImport',COST={},made=[];
 const what=()=>{try{return localStorage.getItem(KEY)==='samples'?'samples':'all'}catch(e){return made.length?made[0]:'all'}};
 const time=s=>s<5400?`${Math.max(1,Math.round(s/60))} min`:s<172800?`${Math.round(s/3600)} hours`:`${Math.round(s/86400)} days`;
 const size=gb=>gb<1?`${Math.max(1,Math.round(gb*1000))} MB`:`${Math.round(gb).toLocaleString()} GB`;
 const said=c=>c.clean?`about ${time(c.secs)} until every tool can use ${c.songs===1?'it':'them'}, then ${time(c.clean)} to clean the vocals, and ${size(c.gb)}`:`about ${time(c.secs)} and ${size(c.gb)}`;
 const NAME={all:'Every tool',samples:'Samples only'};
 const MAKES={all:'Samples, drum hits and loops, the words of the vocals, and the stems. Studio, the samplers, the Vocal Chopper and the Mixtape can all use the song.',
  samples:'Vocals, pads, chords and textures, cut and tagged for the library. No drum hits, words or stems: for the other tools the song can be brought up to date later, under Library analysis.'};
 const each=k=>COST[k]?`A ${COST.minutes}-minute song: ${said(COST[k])}.`:'';
 const css=document.createElement('style');
 css.textContent=`.im{border:0;padding:0;margin:10px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px;max-width:760px}.im legend{padding:0;margin-bottom:5px;font-size:12px;color:var(--mute)}
.im label{display:flex;gap:9px;align-items:flex-start;border:1px solid var(--line);border-radius:8px;padding:10px 12px;cursor:pointer;color:var(--ink)}.im label:has(:checked){border-color:var(--acc)}.im label:has(:focus-visible){outline:1px solid var(--ink);outline-offset:2px}
.im input{margin:3px 0 0;accent-color:var(--acc);flex:none}.im b{font-weight:600}.im small{display:block;color:var(--mute);font-size:12px;line-height:1.4;margin-top:3px}.im small:empty{display:none}`;
 document.head.append(css);
 const choice=()=>`<fieldset class="im"><legend>What to make of each song</legend>${['all','samples'].map(k=>`<label><input type="radio" name="imwhat" value="${k}"${what()===k?' checked':''}><span><b>${NAME[k]}</b><small>${MAKES[k]}</small><small data-imcost="${k}">${each(k)}</small></span></label>`).join('')}</fieldset>`;
 const menu=()=>`<label class="sub" title="${MAKES.all} Samples only: ${MAKES.samples}">Each song you add gets <select data-immenu>${['all','samples'].map(k=>`<option value="${k}"${what()===k?' selected':''}>${opt(k)}</option>`).join('')}</select></label>`;
 const opt=k=>(k==='all'?'all that any tool needs':'samples only')+(COST[k]?` (${time(COST[k].secs+COST[k].clean)}, ${size(COST[k].gb)} a song)`:'');
 // every one on the page says the same
 const paint=()=>{document.querySelectorAll('[name=imwhat]').forEach(i=>i.checked=i.value===what());document.querySelectorAll('[data-imcost]').forEach(e=>e.textContent=each(e.dataset.imcost));
  document.querySelectorAll('[data-immenu]').forEach(m=>{[...m.options].forEach(o=>o.textContent=opt(o.value));m.value=what()})};
 const then=new Set();
 document.addEventListener('change',e=>{const t=e.target,v=t.name==='imwhat'?t.value:t.dataset&&t.dataset.immenu!=null?t.value:null;if(!v)return;made[0]=v;try{localStorage.setItem(KEY,v)}catch(x){}paint();then.forEach(f=>f(v))});
 window.addEventListener('storage',e=>{if(e.key===KEY){paint();then.forEach(f=>f(what()))}});       // (chosen in the frame, or in another window)
 const know=async own=>{if(COST.all)return;for(let k=0;k<4&&!COST.all;k++){if(k)await new Promise(r=>setTimeout(r,1500*k));try{const r=await fetch('api/import'+(own?'?own=1':''));if(r.ok){Object.assign(COST,await r.json());paint()}}catch(e){}}};
 return {what,choice,menu,said,time,size,know,on:f=>then.add(f),COST}})();

// ---------- the library page's dialog: a link, a file or a folder
if(document.getElementById('addsrc'))(()=>{
 let timer=null;
 const poll=async()=>{const el=$('jobs');if(!el||$('modal').hidden){clearInterval(timer);return}let js;try{js=await (await fetch('api/jobs?kind=ingest')).json()}catch(e){return}
  const none=js.some(j=>!j.running&&j.ok&&j.tracks)?await nobeat():[];
  el.innerHTML=js.slice(-3).reverse().map(j=>`<div class="prov"><b>${esc(j.target)}</b> — ${j.running?'running…':j.ok?'<span style="color:var(--acc)">done</span>':'stopped'}
  <div class="meta" style="white-space:pre-wrap">${j.tail.map(esc).join('\n')}</div>${!j.running&&j.ok&&j.tracks?`<button class="pill" onclick="location.hash='tracks=${j.tracks}';location.reload()">show the new samples →</button>${left(j,none)}`:''}</div>`).join('')};
 // the songs of this import that Studio had to leave out: asked again only when another import is done
 let had=null;const nobeat=async()=>{if(had&&performance.now()-had.at<15000)return had.l;let l=[];try{l=(await (await fetch('api/song/nobeat')).json()).songs||[]}catch(e){}had={l,at:performance.now()};return l};
 const left=(j,none)=>{const ids=new Set(String(j.tracks).split(',').map(Number)),l=none.filter(s=>ids.has(s.track));
  return l.length?`<div class="sub" style="margin-top:8px">${l.length===1?'No beat was found in this song, so Studio can’t use it yet':`No beat was found in ${l.length} songs, so Studio can’t use them yet`}:</div>${l.map(s=>`<div class="sub">${esc(s.title)} <button class="pill" data-setbeat="${s.track}">Set the beat…</button></div>`).join('')}`:''};
 $('addsrc').onclick=()=>{if(!SERVED){alert('needs the local server');return}
  modal(`<h2 style="margin:0">Add a source</h2><div class="sub">A YouTube (or other) URL, an audio file path, or a folder path. It is downloaded or read, then mined, and the library is rebuilt.</div>
 <input id="srcIn" placeholder="https://www.youtube.com/watch?v=…   or   /path/to/song.mp3   or   /path/to/folder" style="width:100%">${IMPORTS.choice()}
 <div class="edrow"><button id="srcGo" class="pill">start</button><button data-close>close</button></div><div id="srcMsg" class="sub"></div><div id="jobs"></div>`);
  IMPORTS.know();
  $('srcGo').onclick=async()=>{const t=$('srcIn').value.trim(),m=$('srcMsg');if(!t)return;let r;try{r=await (await fetch('api/ingest',{method:'POST',body:JSON.stringify({target:t,make:IMPORTS.what()})})).json()}catch(e){r={error:'the server is not reachable'}}
   if(m)m.textContent=r.error||'';if(!r.error)$('srcIn').value='';poll()};
  poll();clearInterval(timer);timer=setInterval(poll,2500)}})();
