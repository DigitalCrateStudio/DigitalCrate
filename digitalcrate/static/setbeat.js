// Set the beat of a song in which none was found: tap along or type its tempo, hear clicks at its start, middle and end, and keep it.
// Opened by any button with data-setbeat (imports.js). The song's own sound comes in four stretches from the server
// (digitalcrate/songbeat.py); the clicks are made here, so they move while they sound.
//
// S, the song that is open: {id, a: about(), bpm, first: the second a one falls on, by: 'typed', 'took' (what the song seems to run at), 'song',
// 'taps' or 'you' (kept before, or moved by ear), taps, at: the stretch, bufs, voice, key, heard: the stretches listened to}. P, what sounds: {src, t0, from, secs, next}
window.SETBEAT=window.SETBEAT||(()=>{
const api=async(what,body)=>{const r=await fetch('api/song/'+what,body?{method:'POST',body:JSON.stringify(body)}:undefined).catch(()=>null);if(!r)throw new Error('The server is not reachable.');const j=await r.json();if(!r.ok||j.error)throw new Error(j.error||'That did not work.');return j};
const e_=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),up=t=>t.charAt(0).toUpperCase()+t.slice(1),say=t=>window.toast?toast(t):0;
const css=document.createElement('style');css.textContent=`dialog.sb.sb.sb{position:fixed;z-index:60;inset:0;margin:auto;width:480px;max-width:calc(100vw - 20px);height:fit-content;max-height:calc(100vh - 20px);overflow:auto;padding:16px 20px 18px;border:0;border-radius:14px;background:var(--pop,var(--panel));color:var(--ink2,var(--ink));font-size:13px;line-height:1.45;box-shadow:var(--hl,0 0 0 1px var(--line)),0 14px 40px rgba(10,13,19,.6);outline:0}
dialog.sb.sb.sb::backdrop{background:rgba(10,13,19,.45)}dialog.sb.sb.sb h3{margin:0;color:var(--ink);font-size:14px;font-weight:600;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}dialog.sb.sb.sb p{margin:0}dialog.sb.sb.sb .r{display:flex;align-items:center;gap:10px;margin-top:12px}dialog.sb.sb.sb [hidden]{display:none!important}
dialog.sb.sb.sb button{border:0;border-radius:999px;padding:7px 14px;font:inherit;font-weight:600;color:var(--ink);background:var(--raise,var(--line));box-shadow:var(--hl,none),var(--dr,none);cursor:pointer;white-space:nowrap}dialog.sb.sb.sb button:hover{color:#fff}dialog.sb.sb.sb button:disabled{opacity:.45;cursor:default}dialog.sb.sb.sb :focus-visible{outline:2px solid var(--lit,var(--acc));outline-offset:2px}
dialog.sb.sb.sb .q{background:none;box-shadow:none;padding:4px 2px;font-weight:500;color:inherit}dialog.sb.sb.sb .pri{background:linear-gradient(var(--fill,var(--acc)),var(--fill2,var(--acc)));color:#fff;margin-left:auto}
dialog.sb.sb.sb .tap{flex:1;text-align:center;background:var(--win,var(--bg));box-shadow:var(--sink,inset 0 0 0 1px var(--line));height:64px;border-radius:12px;font-size:16px;touch-action:manipulation;user-select:none;-webkit-user-select:none}dialog.sb.sb.sb .tap.hit{background:var(--fill,var(--acc));color:#fff}dialog.sb.sb.sb .play{width:44px;height:44px;min-width:44px;border-radius:50%;padding:0;flex:none;display:grid;place-items:center}
dialog.sb.sb.sb .bpm{width:78px;padding:7px 10px;border:0;border-radius:8px;background:var(--win,var(--bg));box-shadow:var(--sink,inset 0 0 0 1px var(--line));color:var(--ink);font:600 15px/1.2 inherit;font-variant-numeric:tabular-nums}
dialog.sb.sb.sb .seg{display:flex;gap:2px;padding:3px;border-radius:999px;background:var(--win,var(--bg));box-shadow:var(--sink,none)}dialog.sb.sb.sb .seg button{background:none;box-shadow:none;padding:5px 13px}dialog.sb.sb.sb .seg .on{background:var(--raise,var(--line));color:var(--ink)}dialog.sb.sb.sb .seg .ok:after{content:" ✓"}
dialog.sb.sb.sb .l{flex:1;display:flex;gap:4px}dialog.sb.sb.sb .l i{flex:1;height:12px;border-radius:4px;background:var(--bars,var(--mute));opacity:.45}dialog.sb.sb.sb .l i.hit{opacity:1;background:var(--amb,var(--acc))}dialog.sb.sb.sb .l i:first-child{height:22px;align-self:center}dialog.sb.sb.sb .l{align-items:center}
dialog.sb.sb.sb .wave{display:block;width:100%;height:84px;margin-top:12px;border-radius:8px;background:var(--win,var(--bg));box-shadow:var(--sink,inset 0 0 0 1px var(--line));cursor:crosshair;touch-action:none}dialog.sb.sb.sb .seg button.sh-on{background:var(--raise,var(--line))}
dialog.sb.sb.sb hr{border:0;border-top:1px solid var(--line);margin:16px 0 4px}dialog.sb.sb.sb .bad{color:var(--amb,var(--acc))}dialog.sb.sb.sb label{display:flex;align-items:center;gap:8px;cursor:pointer}dialog.sb.sb.sb select{padding:5px 8px;border:0;border-radius:8px;background:var(--win,var(--bg));color:var(--ink);font:inherit;box-shadow:var(--sink,inset 0 0 0 1px var(--line))}dialog.sb.sb.sb .g{margin-left:auto}`;
document.head.append(css);
const PLAY='<svg viewBox="0 0 14 14" width="16" height="16" aria-hidden="true"><path d="M4.2 2.6v8.8L11.4 7z" fill="currentColor"/></svg>',STOP='<svg viewBox="0 0 14 14" width="16" height="16" aria-hidden="true"><rect x="3.4" y="3.4" width="7.2" height="7.2" rx=".6" fill="currentColor"/></svg>';
const KEYS=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'].flatMap(n=>[n,n+'m']);
const d=document.createElement('dialog');d.className='sb';d.setAttribute('aria-labelledby','sbh');
d.innerHTML=`<div class="r" style="margin:0"><h3 id="sbh"></h3><button class="q" data-sb="close" aria-label="Close, and change nothing" title="Close, and change nothing (Escape)">✕</button></div>
<div class="r kind" hidden><div class="seg" role="group" aria-label="Has it a beat?"><button data-kind="beat">It has a beat</button><button data-kind="none">It has none</button></div></div>
<div class="has"><div class="r"><button class="play" data-sb="hear" aria-label="Play or stop the song" title="Play or stop (Space)"></button><button class="tap" data-sb="tap" title="Tap on every beat (T)">Tap <span style="font-weight:400;opacity:.7">or press T</span></button></div>
<div class="r"><label>Tempo <input class="bpm" inputmode="decimal" autocomplete="off" aria-describedby="sbs"> bpm</label><p id="sbs" role="status" style="flex:1"></p></div><div class="r took" hidden></div>
<div class="check"><hr><div class="r"><button class="play" data-sb="click" aria-label="Play or stop with clicks" title="Play or stop, with a click on every beat"></button><div class="seg" role="group" aria-label="Where to listen">${['start','middle','end'].map(k=>`<button data-at="${k}">${up(k)}</button>`).join('')}</div><div class="l" aria-hidden="true"><i></i><i></i><i></i><i></i></div></div>
<p class="how" style="margin-top:10px"></p>
<div class="r"><span>Beat 1</span><button data-sb="one-" title="The high click a beat earlier (Left)">Earlier</button><button data-sb="one+" title="The high click a beat later (Right)">Later</button><span class="g"></span><span class="nl">Clicks</span><button data-sb="nud-" title="10 ms earlier (Down)" aria-label="Clicks 10 ms earlier">−</button><button data-sb="nud+" title="10 ms later (Up)" aria-label="Clicks 10 ms later">+</button></div>
<div class="sbkey"><hr><div class="r"><label><input type="checkbox" class="voice"> This is a voice alone</label><label class="g">Key <select class="key"></select></label></div></div></div>
<p class="used" style="margin-top:12px" hidden></p><div class="r" style="margin-top:16px"><button class="q" data-sb="back">Back to what was found</button><button class="pri" data-sb="keep">That’s right</button></div></div>
<div class="free" hidden><p style="margin-top:12px">Drag over a stretch and say how many bars it is. It is fitted to your mix as a whole, and stays free inside.</p>
<canvas class="wave" aria-hidden="true"></canvas>
<div class="r"><label>From <input class="bpm fa" inputmode="decimal" autocomplete="off" aria-label="From, in minutes and seconds"></label><label>Length <input class="bpm fl" inputmode="decimal" autocomplete="off" aria-label="Length in seconds"> s</label><label class="g">is <select class="fn" aria-label="How many bars">${[1,2,3,4,6,8,12,16].map(n=>`<option value="${n}">${n} bar${n===1?'':'s'}</option>`).join('')}</select></label></div>
<p class="how fs" role="status" style="margin-top:10px"></p>
<div class="r"><button class="play" data-sb="fhear" aria-label="Play or stop it as it will be in the mix" title="Play or stop (Space)"></button><span class="fk"></span><label class="g">Its key <select class="key fkey"></select></label></div>
<div class="r" style="margin-top:16px"><button class="pri" data-sb="fadd">Add it to the mix</button></div></div>`;
document.body.append(d);
const q=s=>d.querySelector(s),set=(e,t)=>{if(e.textContent!==t)e.textContent=t};
let S=null,P=null,AC=null,from=null,asking=0,wait=0;
const r2=x=>+x.toFixed(2),bar=()=>240/S.bpm;

// ---------- sound: a stretch of the song goes round; with clicks, they are set a tenth of a second ahead, from the tempo as it is then
async function buf(at){return S.bufs[at]||(S.bufs[at]=(async()=>{const r=await api('stretch',{id:S.id,at}),b=await (await fetch(r.url)).arrayBuffer();return {b:await AC.decodeAudioData(b),from:r.from}})().catch(e=>{S&&delete S.bufs[at];throw e}))}
function stop(){if(P){clearInterval(P.tick);cancelAnimationFrame(P.raf);P.src.stop();P=null}d.querySelectorAll('.l i').forEach(i=>i.classList.remove('hit'));marks()}
async function start(at,clicks){stop();const me=S;AC=AC||new AudioContext();AC.resume();me.at=at;me.wait=clicks?'click':'hear';marks();
 let x;try{x=await buf(at)}catch(e){if(S===me){me.wait='';bad(e.message);marks()}return}if(S!==me||me.at!==at||!me.wait)return;me.wait='';
 const src=AC.createBufferSource(),g=AC.createGain();g.gain.value=.8;src.buffer=x.b;src.loop=true;src.connect(g).connect(AC.destination);const t0=AC.currentTime+.06;src.start(t0);
 P={src,t0,from:x.from,secs:x.b.duration,clicks,at,seen:[]};if(clicks){P.till=t0;P.tick=setInterval(ahead,25);ahead();P.raf=requestAnimationFrame(light)}marks()}
const now=()=>{const t=AC.currentTime-(AC.outputLatency||AC.baseLatency||0)-P.t0;return P.from+(t<0?0:t%P.secs)};      // the second of the song that is heard
function ahead(){if(!P||!P.clicks)return;const to=AC.currentTime+.1,b=60/S.bpm;
 while(P.till<to){const round=Math.floor((P.till-P.t0)/P.secs+1e-9),a=P.t0+round*P.secs,end=Math.min(to,a+P.secs),s0=P.from+P.till-a,s1=P.from+end-a;
  for(let k=Math.ceil((s0-S.first)/b-1e-6),s;(s=S.first+k*b)<s1;k++)click(a+s-P.from,((k%4)+4)%4);P.till=end}}
function click(t,k){const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=k?1500:2600;g.gain.setValueAtTime(k?.16:.42,t);g.gain.exponentialRampToValueAtTime(.001,t+.035);o.connect(g).connect(AC.destination);o.start(t);o.stop(t+.04);P.seen.push([t+(AC.outputLatency||0),k]);
 if(P.clicks&&!S.heard.has(P.at)&&t-P.t0>4){S.heard.add(P.at);marks()}}
function light(){if(!P||!P.clicks)return;const t=AC.currentTime;let k=null;while(P.seen.length&&P.seen[0][0]<=t)k=P.seen.shift()[1];if(k!=null)d.querySelectorAll('.l i').forEach((i,n)=>i.classList.toggle('hit',n===k));P.raf=requestAnimationFrame(light)}

// ---------- the tempo
function tap(){if(!S)return;const b=q('.tap');b.classList.add('hit');setTimeout(()=>b.classList.remove('hit'),90);if(!P||P.clicks){start('tap',false);S.taps=[];note('Now tap on every beat, starting on one.');return}
 const t=now(),l=S.taps;if(l.length&&(t<l.at(-1)||t-l.at(-1)>3))l.length=0;l.push(+t.toFixed(4));
 if(S.by==='typed'||S.by==='took'){if(l.length>3){clearTimeout(wait);wait=setTimeout(ask,350)}return}
 if(l.length<4)q('.took').hidden=true,note(`${l.length}…`);else{if(l.length<8){const x=l.slice(1).map((v,i)=>v-l[i]).sort((a,b)=>a-b)[(l.length-1)>>1];note(`About ${Math.round(60/x)} bpm. Go on, the longer the better.`)}else{clearTimeout(wait);wait=setTimeout(ask,l.length%4?450:60)}}}
async function ask(){const me=S,n=++asking,typed=S.by==='typed'||S.by==='took';try{const r=await api('tapped',{id:S.id,taps:S.taps,...(typed?{bpm:S.bpm}:{})});if(S!==me||n!==asking)return;if(r.by==='more'){note('Not sure yet: go on tapping.');return}S.bpm=r.bpm;S.first=r.first;if(!typed)S.by=r.by;S.n=r.taps;S.heard.clear();draw()}catch(e){if(S===me&&n===asking)bad(e.message)}}
const SAID={took:()=>'As the song seems to run. Tap along to say where one falls, or set it below.',typed:()=>'As you typed it. Tap along to say where one falls, or set it below.',song:()=>`From ${S.n} taps, and the song agrees.`,taps:()=>`From ${S.n} taps. The song gives no clear answer, so listen to the end${S.n<24?', or tap on for longer':''}.`,you:()=>'As you set it.'};
const note=t=>{const e=q('#sbs');e.classList.remove('bad');set(e,t)},bad=t=>{const e=q('#sbs');e.classList.add('bad');set(e,t)};
function typed(){const v=parseFloat(q('.bpm').value.replace(',','.'));if(!(v>=40&&v<=250)){bad('A tempo is a number from 40 to 250.');return}if(S.bpm&&Math.abs(v-S.bpm)<.0005)return;
 asking++;if(S.first==null)S.first=S.a.at.start[0]<1?0:S.a.at.start[0];S.bpm=v;S.by='typed';S.heard.clear();draw()}
// one: a beat on or back. The clicks: at the end of the song only its tempo is what is off, so the start stays where it is
const mine=()=>{asking++;clearTimeout(wait)};      // (what is moved by hand stays: an answer about the taps that is still on its way comes too late)
function one(n){mine();S.first+=n*60/S.bpm;draw()}
function nudge(n){mine();const x=n*.01;if(S.at==='end'){const a=(S.a.at.start[0]+S.a.at.start[1])/2,z=(S.a.at.end[0]+S.a.at.end[1])/2,b=60/S.bpm,k=Math.round((a-S.first)/b),f=S.first+k*b,m=Math.max(1,Math.round((z-f)/b));S.first=f;S.bpm=60/(b+x/m);if(k%4)S.first-=((k%4)+4)%4*(60/S.bpm)}else S.first+=x;S.by='you';draw()}

// ---------- none: a stretch of the song as so many bars of the mix (digitalcrate/asbars.py). F: {from, len, n, own: n was chosen by hand, its: its key
// as you say it is, or null}. Only from Studio, where there is a mix to fit it to
const mixNow=()=>window.CRATE&&CRATE.asBars&&CRATE.asBars.mix(),NS=[1,2,3,4,6,8,12,16],clock=t=>{t=Math.round(t*10)/10;return `${Math.floor(t/60)}:${(t%60).toFixed(1).padStart(4,'0')}`};
const secsOf=v=>{const m=/^\s*(?:(\d+):)?(\d+(?:[.,]\d+)?)\s*$/.exec(v);return m?+(m[1]||0)*60+parseFloat(m[2].replace(',','.')):NaN};
let late=0;
function kind(k){if(!S)return;stop();S.wait='';S.kind=k;q('.has').hidden=k!=='beat';q('.free').hidden=k!=='none';d.querySelectorAll('[data-kind]').forEach(b=>{b.classList.toggle('sh-on',b.dataset.kind===k);b.setAttribute('aria-pressed',b.dataset.kind===k)});
 if(k==='none'){const m=mixNow();if(!S.F){const len=Math.min(60,S.a.secs-S.a.at.tap[0],960/m.bpm);S.F={from:S.a.at.tap[0],len,n:4,own:false,its:null};fit()}q('.fkey').innerHTML='<option value="as">as heard</option><option value="">it has none</option>'+KEYS.map(x=>`<option>${x}</option>`).join('');fdraw()}else draw()}
const times=()=>S.F.n*240/mixNow().bpm/S.F.len;
function fit(){const F=S.F,b=mixNow().bpm;if(!F.own)F.n=NS.reduce((a,n)=>Math.abs(Math.log(n*240/b/F.len))<Math.abs(Math.log(a*240/b/F.len))?n:a)}
function set2(from,len){const F=S.F,D=S.a.secs;F.len=Math.max(1,Math.min(60,D,len));F.from=Math.max(0,Math.min(D-F.len,from));fit();changed()}
function changed(){S.F.r=null;fdraw();if(P&&P.at==='free'||S.wait==='free'){clearTimeout(late);late=setTimeout(()=>S&&S.kind==='none'&&fhear(),300)}}
function fdraw(){const F=S.F;if(!F)return;const c=q('.wave'),w=c.clientWidth,h=c.clientHeight,k=devicePixelRatio||1,g=c.getContext('2d'),y=S.a.wave||[],D=S.a.secs,css=getComputedStyle(d),v=(n,o)=>css.getPropertyValue(n).trim()||css.getPropertyValue(o).trim();
 if(c.width!==Math.round(w*k)){c.width=Math.round(w*k);c.height=Math.round(h*k)}g.setTransform(k,0,0,k,0,0);g.clearRect(0,0,w,h);const a=F.from/D*w,z=Math.max(a+2,(F.from+F.len)/D*w);
 g.fillStyle=v('--fill','--acc');g.globalAlpha=.28;g.fillRect(a,0,z-a,h);g.globalAlpha=1;for(let x=0;x<w;x+=2){const p=(y[Math.floor(x/w*y.length)]||0)/100*(h-14);g.fillStyle=x>=a-1&&x<z?v('--lit','--acc'):v('--bars','--mute');g.fillRect(x,(h-p)/2,1.4,Math.max(1,p))}
 for(const [e,t] of [[q('.fa'),clock(F.from)],[q('.fl'),(Math.round(F.len*10)/10).toFixed(1)]])if(document.activeElement!==e)e.value=t;q('.fn').value=F.n;
 const t=times(),p=Math.round(Math.abs(t-1)*100),far=t<.7-1e-6||t>1.4+1e-6,e=q('.fs'),b=r2(mixNow().bpm);e.classList.toggle('bad',far);
 set(e,far?`As ${F.n} bar${F.n===1?'':'s'} it would get ${p}% ${t>1?'longer':'shorter'}. That is too far: choose another number of bars, or another length.`:p?`At ${b} bpm it gets ${p}% ${t>1?'longer':'shorter'}.${p>15?' You may hear that.':''}`:`At ${b} bpm it keeps its length.`);
 const R=F.r,m=mixNow().key;set(q('.fk'),!R?'':!R.key?'No clear key, so it stays at its pitch.':!m||!R.semis?`${R.key}, at its own pitch`:`${R.key}, moved ${R.semis>0?'+':'−'}${Math.abs(R.semis)} to fit ${m}`);
 q('[data-sb=fadd]').disabled=far||S.busy;q('[data-sb=fhear]').disabled=far;const on=P&&P.at==='free'||S.wait==='free',f=q('[data-sb=fhear]'),i=on?STOP:PLAY;if(f.was!==i){f.was=i;f.innerHTML=i}}
const asked=()=>{const F=S.F,m=mixNow();return {id:S.id,from:+F.from.toFixed(3),to:+(F.from+F.len).toFixed(3),bars:F.n,bpm:m.bpm,key:m.key||null,...(F.its!=null?{its:F.its}:{})}};
async function fhear(){const me=S,n=++asking;AC=AC||new AudioContext();AC.resume();S.wait='free';fdraw();try{const x=await api('asbars',{...asked(),hear:true}),b=await AC.decodeAudioData(await (await fetch(x.url)).arrayBuffer());if(S!==me||n!==asking||S.wait!=='free')return;stop();S.wait='';S.F.r=x;
  const src=AC.createBufferSource(),t0=AC.currentTime+.05;src.buffer=b;src.loop=true;src.connect(AC.destination);src.start(t0);P={src,t0,from:0,secs:b.duration,clicks:false,at:'free',seen:[]};fdraw()}catch(e){if(S===me&&n===asking){S.wait='';fdraw();q('.fs').classList.add('bad');set(q('.fs'),e.message)}}}
async function fadd(){const me=S;S.busy=true;fdraw();const of=mixNow()?.of;try{const x=await api('asbars',asked());if(S===me)close();await CRATE.asBars.add(x,of)}catch(e){if(S===me){S.busy=false;fdraw();q('.fs').classList.add('bad');set(q('.fs'),e.message)}else say(e.message)}}
{const c=q('.wave');let p0=null;const at=e=>{const b=c.getBoundingClientRect();return Math.max(0,Math.min(1,(e.clientX-b.left)/b.width))*S.a.secs};
 c.addEventListener('pointerdown',e=>{if(!S||!S.F)return;e.preventDefault();c.setPointerCapture(e.pointerId);const t=at(e),F=S.F,px=S.a.secs/c.clientWidth*7;p0=Math.abs(t-F.from)<px?F.from+F.len:Math.abs(t-F.from-F.len)<px?F.from:t>F.from&&t<F.from+F.len?{move:t-F.from}:t});     // (an end of it, all of it, or a new one)
 c.addEventListener('pointermove',e=>{if(p0==null||!S)return;const t=at(e);if(p0.move!=null)set2(t-p0.move,S.F.len);else if(Math.abs(t-p0)>=1)set2(t<p0?Math.max(t,p0-60):p0,Math.abs(t-p0))});
 c.addEventListener('pointerup',e=>{if(p0!=null&&p0.move==null&&S&&Math.abs(at(e)-p0)<1)set2(p0,S.F.len);p0=null});
 const typed2=()=>{const a=secsOf(q('.fa').value),l=secsOf(q('.fl').value);if(!S||!S.F)return;document.activeElement.blur&&(a>=0&&l>0?set2(a,l):fdraw())};['.fa','.fl'].forEach(x=>{q(x).addEventListener('change',typed2);q(x).addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Enter')typed2()})});
 q('.fn').addEventListener('change',e=>{S.F.n=+e.target.value;S.F.own=true;changed()});q('.fkey').addEventListener('change',e=>{S.F.its=e.target.value==='as'?null:e.target.value;changed()})}

// ---------- the panel
function marks(){if(!S)return;const on=P?P.clicks?'click':'hear':S.wait||'';['hear','click'].forEach(k=>{const b=q(`[data-sb=${k}]`),h=on===k?STOP:PLAY;if(b.was!==h){b.was=h;b.innerHTML=h}});
 d.querySelectorAll('[data-at]').forEach(b=>{b.classList.toggle('on',(S.at==='tap'?'start':S.at)===b.dataset.at);b.classList.toggle('ok',S.heard.has(b.dataset.at));b.setAttribute('aria-pressed',(S.at==='tap'?'start':S.at)===b.dataset.at)});
 const end=S.at==='end';set(q('.nl'),end?'Tempo by ear':'Clicks');set(q('.how'),end?'Do the clicks still fall on the beat? If they come early or late here, move them: the tempo follows, and the start stays.':'Do the clicks fall on the beat, the high one on one? Then listen to the end, where a wrong tempo shows.')}
function draw(){if(!S)return;const has=S.bpm!=null&&S.first!=null;q('.check').hidden=!has;q('[data-sb=keep]').disabled=!has||S.busy||S.lock;q('[data-sb=back]').disabled=!!S.lock;['.tap','[data-sb=hear]','.bpm','[data-sb="one-"]','[data-sb="one+"]','[data-sb="nud-"]','[data-sb="nud+"]','.voice','.key'].forEach(x=>{if(S.lock)q(x).disabled=true});q('[data-sb=back]').hidden=!S.a.yours;q('.took').hidden=!(S.a.seems||[]).length||has||S.taps.length>3||S.lock;if(document.activeElement!==q('.bpm')||has)q('.bpm').value=has?r2(S.bpm):'';if(has&&!S.busy)note(SAID[S.by]());marks()}
async function open(id,by){close();from=by||document.activeElement;S={id,a:{at:{start:[0,1]}},bpm:null,first:null,by:'',taps:[],at:'tap',bufs:{},heard:new Set(),n:0};if(window.stopAll)try{stopAll()}catch(e){}const pb=window.BLEND&&BLEND.pb;if(pb&&pb.playing)pb.play(false);
 set(q('h3'),'Set the beat');q('.took').hidden=true;q('.used').hidden=true;q('.kind').hidden=q('.free').hidden=true;q('.has').hidden=false;draw();note('Reading the song…');d.querySelectorAll('[data-sb=hear],.tap,.bpm').forEach(b=>b.disabled=true);d.showModal();const me=S;
 try{const a=await api('beat?id='+id);if(S!==me)return;S.a=a;q('.kind').hidden=!(a.where==='all'&&!a.yours&&mixNow());kind('beat');['[data-sb="one-"]','[data-sb="one+"]','[data-sb="nud-"]','[data-sb="nud+"]','.voice','.key'].forEach(x=>q(x).disabled=false);set(q('h3'),`Set the beat of “${a.title}”`);if(a.yours){S.bpm=a.yours.bpm;S.first=a.yours.first;S.by='you'}q('.voice').checked=!!(a.yours&&a.yours.voice);
  q('.key').innerHTML=`<option value="">${a.found?e_(a.found)+', as found':'as found'}</option>`+KEYS.map(k=>`<option${k===a.key?' selected':''}>${k}</option>`).join('');
  q('.sbkey').hidden=a.where==='mixtape';if(a.where==='mixtape'){q('.used').hidden=false;set(q('.used'),'This is for the Mixtape. Studio has a beat of its own for this song and keeps it.')}
  const M=window.CRATE&&CRATE.MX,inOpen=M&&JSON.stringify([M.slots,M.snaps,M.loose],(k,v)=>k==='buf'||k==='wbuf'||v instanceof AudioBuffer||k[0]==='_'?undefined:v).includes(`"track":${id},`),names=[...(a.used||[]).map(n=>`“${n}”`),...(a.where==='all'&&inOpen?['the mix that is open']:[]),...(a.tapes||[]).map(n=>`the Mixtape “${n}”`)],few=names.length>3?`${names.slice(0,2).join(', ')} and ${names.length-2} more`:names.join(names.length===2?' and ':', ');
  if(a.yours&&names.length){S.lock=true;q('.used').hidden=false;set(q('.used'),`You use this song in ${few}, where another beat would change what you hear. So its beat stays as it is.`)}
  else if((a.tapes||[]).length){q('.used').hidden=false;set(q('.used'),`This song is in ${few}. With a beat, its transitions there are worked out again.`)}
  d.querySelectorAll('[data-sb=hear],.tap,.bpm').forEach(b=>b.disabled=!!S.lock);const w=a.seems||[];q('.took').innerHTML=w.map((x,i)=>`<button data-sb="take" data-i="${i}">Take ${r2(x.bpm)} bpm</button>`).join('');note(w.length?`It seems to run at ${w.map(x=>r2(x.bpm)).join(' or ')} bpm. Or press play and tap on every beat.`:'Press play, then tap on every beat, starting on one. Or type the tempo.');if(a.yours)draw();else q('.took').hidden=!w.length;q(S.lock?'[data-sb=click]':'[data-sb=hear]').focus()}catch(e){if(S===me)bad(e.message)}}
function close(){if(!S)return;stop();clearTimeout(wait);asking++;S=null;if(d.open)d.close();if(from&&from.isConnected)from.focus();from=null}
async function keep(back){const me=S,name=S.a.title,id=S.id;S.busy=true;draw();note('Keeping it…');
 try{const r=await api('beat',back?{id,bpm:null}:{id,bpm:+S.bpm.toFixed(3),first:+S.first.toFixed(3),voice:q('.voice').checked,key:q('.key').value||null});if(S===me)close();
  window.dispatchEvent(new CustomEvent('songbeat',{detail:{track:id,yours:r.yours}}));
  if(back)say(`“${name}”: as it was found, without a beat`);else{say(r.job?`“${name}” is being prepared for Studio. You can go on meanwhile.`:`The beat of “${name}” is set.`);if(r.job)watch(id,name)}}
 catch(e){if(S===me){S.busy=false;draw();bad(e.message)}}}
// until Studio has it
function watch(id,name,n=0){setTimeout(async()=>{let on=false;try{on=((await (await fetch('api/stems/library',{method:'POST',body:'{}'})).json()).songs||[]).some(s=>s.track===id)}catch(e){}
 if(on){say(`“${name}” is ready in Studio`);window.dispatchEvent(new CustomEvent('songbeat',{detail:{track:id,ready:true}}))}else if(n<120)watch(id,name,n+1)},8000)}
d.addEventListener('pointerdown',e=>{if(e.target.closest('.tap')&&!q('.tap').disabled){e.preventDefault();q('.tap').focus();tap()}});      // (at the press, not at the release)
d.addEventListener('click',e=>{if(!S)return;const kd=e.target.closest('[data-kind]');if(kd){kind(kd.dataset.kind);q(S.kind==='none'?'[data-sb=fhear]':'[data-sb=hear]').focus();return}     // (so that Space plays)
 const at=e.target.closest('[data-at]');if(at){start(at.dataset.at,true);return}const b=e.target.closest('[data-sb]');if(!b||b.disabled)return;const k=b.dataset.sb;
 if(k==='close')close();else if(k==='fhear'){if(P||S.wait){S.wait='';stop();fdraw()}else fhear()}else if(k==='fadd')fadd();else if(k==='hear'){if(P&&!P.clicks||S.wait==='hear'){S.wait='';stop()}else{S.taps=[];start('tap',false)}}else if(k==='click'){if(P&&P.clicks||S.wait==='click'){S.wait='';stop()}else start(S.at==='tap'?'start':S.at,true)}
 else if(k==='tap'){if(!e.detail)tap()}else if(k==='take'){asking++;const w=S.a.seems[+b.dataset.i];S.bpm=w.bpm;S.first=w.first;S.by='took';S.heard.clear();draw();start('start',true);q('[data-sb=click]').focus()}else if(k==='keep')keep(false);else if(k==='back')keep(true);else if(k.startsWith('one'))one(k.endsWith('+')?1:-1);else if(k.startsWith('nud'))nudge(k.endsWith('+')?1:-1)});
q('.bpm').addEventListener('change',typed);q('.bpm').addEventListener('keydown',e=>{e.stopPropagation();if(e.key==='Enter'){e.preventDefault();typed()}});
d.addEventListener('cancel',e=>{e.preventDefault();close()});
// (studio.js asks here before any key of its own is looked at; the page of imports has only this one)
function key(e){if(!S||!d.open)return;if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();close();return}     // (only the panel, not what is open behind it)
 const t=e.target,k=e.key.toLowerCase();if(t.tagName==='INPUT'&&t.type!=='checkbox'||e.metaKey||e.ctrlKey||e.altKey)return;const has=S.bpm!=null;
 const none=S.kind==='none',has2=has&&!S.lock&&!none,go=none?k===' '&&!(t.tagName==='BUTTON'&&t.matches(':focus-visible')&&!t.matches('.play'))&&t.tagName!=='SELECT'?()=>{if(!e.repeat)q('[data-sb=fhear]').click()}:null:k==='t'?()=>{if(!e.repeat&&!q('.tap').disabled)tap()}:k===' '&&!(t.tagName==='BUTTON'&&t.matches(':focus-visible')&&!t.matches('.play,.tap'))&&t.type!=='checkbox'&&t.tagName!=='SELECT'?()=>{if(!e.repeat)q(has&&!(P&&!P.clicks)?'[data-sb=click]':'[data-sb=hear]').click()}:t.tagName==='SELECT'?null:has2&&k==='arrowleft'?()=>one(-1):has2&&k==='arrowright'?()=>one(1):has2&&k==='arrowup'?()=>nudge(1):has2&&k==='arrowdown'?()=>nudge(-1):null;
 if(go){e.preventDefault();e.stopImmediatePropagation();go()}else if(k!=='tab'&&k!=='escape'&&k!=='enter')e.stopImmediatePropagation()}
function up_(e){if(S&&e.key===' '&&e.target.tagName!=='INPUT'&&e.target.type!=='checkbox'){e.preventDefault();e.stopImmediatePropagation()}}
window.addEventListener('keydown',key,true);window.addEventListener('keyup',up_,true);
return {open,close,key,up:up_,get now(){return S},get playing(){return P}}})();
