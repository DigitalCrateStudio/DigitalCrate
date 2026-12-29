// DigitalCrate — the pitch of the Mashup's Sample Chops: the song moved by semitones and cents, each chop by semitones, and the Pitch editor.
// A part of the Mashup in a file of its own: studio.js calls MASHUP.chopPitch(hooks) and hands what it gives to
// mx-schop.js, which says how its chops are read (S) and plays them through voice().
//
// What a part keeps, each only once it is set: trans (the song, semitones), ct (the song, cents), coff ({chords: [16], eighths: [16]}: a chop's own
// semitones, a set for each way of cutting), a note's d (its semitones from its chop), pm ('tape': a moved chop's speed goes with its pitch; none: its length is kept). A chop sounds at
// song.semis (the shift to the mix's key) + trans + ct/100 + coff + d, counted from the record.
//
// The song's own shift is in the sixteen bars the server makes (as its tempo is). A chop moved with its length kept is a piece of them made
// again at its pitch: the half bars around it (halfBars; mix/schop.py has the same). Until what is asked for is there, a chop plays what there
// is at another speed, so the hand is heard at once; that is also all that "tape" is.
(window.MASHUP=window.MASHUP||{}).chopPitch=function({MX,api,decode,TR,L}){return S=>{
 const CHOP=7,SONG=12,SPREAD=5,NOTE=14,FAR=48;   // (semitones: a chop's most, the song's, a spread's, and a note's from its chop: sixteen of the scale)
 const {num,cl,by}=S,KEYS=S.keys,r2=x=>Math.round(x*100)/100,whole=(v,n)=>cl(-n,Math.round(num(v)||0),n);
 const trans=p=>whole(p.trans,SONG),cents=p=>whole(p.ct,100);
 const songAt=p=>{const own=trans(p)+cents(p)/100,fit=p.song&&p.song.semis||0;return own?r2(fit+own):fit};   // (nothing of its own: the number as it was)
 const coff=(p,j)=>{const v=p.coff&&p.coff[by(p)];return Array.isArray(v)?whole(v[j],CHOP):0};
 // where note d of chop j sounds, in semitones from the record (at most FAR either way, as the server's pieces: mix/schop.py SC_MOST)
 const total=(p,j,d)=>cl(-FAR,r2(songAt(p)+own(p,j,d)),FAR);
 // whether moved chop j changes speed with its pitch: the one place that says so (the server's: schop.as_tape). Its length is kept unless Tape
 // is chosen: which sounds better goes by the song, not by how far or which way (heard blind, three songs both ways)
 const own=(p,j,d=0)=>coff(p,j)+d,tapes=(p,j,d)=>p.pm==='tape'&&!!own(p,j,d);
 const setOut=v=>{const o={};for(const k of ['chords','eighths'])if(v&&Array.isArray(v[k])&&v[k].some(x=>whole(x,CHOP)))o[k]=Array.from({length:16},(_,j)=>whole(v[k][j],CHOP));return Object.keys(o).length?o:undefined};
 const out=p=>({trans:trans(p)||undefined,coff:setOut(p.coff),pm:p.pm==='tape'?'tape':undefined});   // (ct is written with every part's)
 function put(p,j,v){const k=by(p),o=p.coff&&typeof p.coff==='object'?{...p.coff}:{};o[k]=Array.from({length:16},(_,i)=>i===j?whole(v,CHOP):coff(p,i));p.coff=setOut(o);if(!p.coff)delete p.coff}

 // ---------- the pieces: a moved chop at its own length
 // the half bars (of 32) a chop's piece holds: Start to End with its fade and release, and one more each side (mix/schop.py chop_piece)
 function halfBars(p,c,bpm){const hb=120/bpm,h0=cl(0,Math.floor(c.a/hb+1e-6)-1,31),end=c.b+S.fade(p)/1000+Math.max(0.004,S.env(p).r/1000);return [h0,cl(h0+1,Math.ceil(end/hb-1e-6)+1,32)]}
 const PIECES=new Map(),MOST=240;   // (s of audio kept: about 80 MB)
 let none=false,due=new Map();      // none: this server makes no pieces: a moved chop keeps playing at another speed
 const pieceKey=(p,h,bpm)=>[p.song.track,p.song.bar0,p.song.k||1,bpm,S.lay(p).join(),h.join('-')].join('|');
 function pieceOf(p,j,d=0,bpm=p._sm&&p._sm.bpm){if(!p.song||!bpm||!own(p,j,d)||tapes(p,j,d))return null;const h=[...halfBars(p,S.times(p,bpm)[j],bpm),total(p,j,d)];return {h,key:pieceKey(p,h,bpm),bpm}}
 function trim(){let s=0;for(const x of PIECES.values())s+=x.buf?x.buf.duration:0;for(const [k,x] of PIECES){if(s<=MOST)break;if(x.buf){s-=x.buf.duration;PIECES.delete(k)}}}
 // the pieces its moved chops and notes need, the chosen chop's first; a moment later, so that a drag asks only for where it rests
 function ask(id,wait=70,also=[]){clearTimeout(due.get(id));const p=MX.slots[id];if(none||!p||!p.song||!p._sm||!p.coff&&!S.notes(id,p)&&![...S.taps(p),...also].some(n=>n.d))return;due.set(id,setTimeout(()=>fetch_(id,p,also),wait))}   // (also: notes that are only being heard, an idea's)
 async function fetch_(id,p,also=[]){if(MX.slots[id]!==p||!p._sm)return;const sel=S.sel(id,p),bpm=p._sm.bpm,js=[...Array.from({length:16},(_,j)=>[j,0]),...[...also,...S.taps(p)].map(n=>[n.j,noteOf(n.d)]),...(S.notes(id,p)?keysFor(p,sel).map(d=>[sel,d]):[])].sort((a,b)=>(b[0]===sel)-(a[0]===sel)),want=js.map(([j,d])=>pieceOf(p,j,d)).filter((x,i,a)=>x&&!PIECES.has(x.key)&&a.findIndex(y=>y&&y.key===x.key)===i).slice(0,64);if(!want.length)return;
  want.forEach(x=>PIECES.set(x.key,{}));
  try{const s=p.song,r=await api('api/stems/schop',{song:{track:s.track,bar0:s.bar0,k:s.k||1,semis:songAt(p)},bpm,lay:S.lay(p),pieces:want.map(x=>x.h)});
   if(r&&!r.error&&!Array.isArray(r.pieces)){none=true;want.forEach(x=>PIECES.delete(x.key));return}
   if(!r||r.error)throw new Error(r&&r.error||'no audio');
   await Promise.all(want.map(async(x,i)=>{const q=r.pieces[i],buf=await decode(url(q.url)),h0=q.h0??x.h[0];
    PIECES.set(x.key,{buf,ch:[buf.getChannelData(0),buf.getChannelData(buf.numberOfChannels>1?1:0)],off:Math.round(h0*120/bpm*buf.sampleRate),semis:x.h[2],loops:new Map()})}));trim();
   if(MX.slots[id]===p)S.carry(id,p)}   // (a key still held goes on in it)
  catch(e){want.forEach(x=>PIECES.delete(x.key));console.warn('sample chops: a moved chop',e)}}
 // what chop j plays from now, and at what speed: its piece when that is there, else the sixteen bars
 function voice(p,j,d){const x=pieceOf(p,j,d),q=x&&PIECES.get(x.key),m=q&&q.buf?q:p._sm;if(x&&q&&q.buf){PIECES.delete(x.key);PIECES.set(x.key,q)}
  const have=m===p._sm?p._sm.semis??songAt(p):m.semis;return {m,have,rate:rateTo(p,j,have,d)}}
 const rateTo=(p,j,have,d)=>{const x=r2(total(p,j,d)-have);return x?Math.pow(2,x/12):1},noteOf=d=>whole(d,NOTE);

 // ---------- which shifts keep a chop in the key: from the chord that sounds in it, with the layers that are on. Nothing is said of one with
 // no clear chord (noise, a run of notes, one note alone, hardly any sound)
 const SR=11025,N=4096,CLEAR=0.78,STRONG=0.5;let COS=null,SIN=null,WIN=null;
 function spectrum(x){if(!COS){COS=new Float64Array(N/2);SIN=new Float64Array(N/2);for(let i=0;i<N/2;i++){COS[i]=Math.cos(2*Math.PI*i/N);SIN[i]=-Math.sin(2*Math.PI*i/N)}}
  const re=x,im=new Float64Array(N);for(let i=1,j=0;i<N;i++){let b=N>>1;for(;j&b;b>>=1)j^=b;j^=b;if(i<j){const t=re[i];re[i]=re[j];re[j]=t}}
  for(let n=2;n<=N;n<<=1){const h=n>>1,st=N/n;for(let i=0;i<N;i+=n)for(let k=0;k<h;k++){const c=COS[k*st],s=SIN[k*st],a=i+k,b=a+h,u=re[b]*c-im[b]*s,v=re[b]*s+im[b]*c;re[b]=re[a]-u;im[b]=im[a]-v;re[a]+=u;im[a]+=v}}
  const o=new Float64Array(N/2);for(let i=0;i<N/2;i++)o[i]=Math.hypot(re[i],im[i]);return o}
 // the notes (0 to 11, C first) that sound in a stretch of audio, as they are heard there, or null when that is unsure. semis: the shift it was made at (its cents are
 // taken out first, a song's own tuning found)
 function notesIn(mono,sr,a,b,semis=0){
  const step=sr/SR,n=Math.floor((Math.min(b,a+4,mono.length/sr)-a)*SR),off=Math.round(a*sr);if(n<SR*0.08)return null;
  const y=new Float64Array(n),w=Math.max(1,Math.round(step));let e=0;for(let i=0;i<n;i++){const q=off+Math.round(i*step);let s=0;for(let k=0;k<w;k++)s+=mono[q+k]||0;y[i]=s/w;e+=y[i]*y[i]}
  if(Math.sqrt(e/n)<0.003)return null;
  const len=Math.min(N,n),hop=Math.max(1,len>>1),P=[];WIN=Float64Array.from({length:len},(_,i)=>0.5-0.5*Math.cos(2*Math.PI*(i+0.5)/len));
  for(let at=0;at+len<=n;at+=hop){const x=new Float64Array(N);for(let i=0;i<len;i++)x[i]=y[at+i]*WIN[i];const m=spectrum(x),top=Math.max(...m.subarray(18,900));if(!(top>1e-6))continue;const pk=[];
   for(let i=18;i<900;i++)if(m[i]>top*0.03&&m[i]>=m[i-1]&&m[i]>m[i+1]){const l=Math.log(m[i-1]+1e-12),c=Math.log(m[i]),r=Math.log(m[i+1]+1e-12),d=(l-r)/(2*(l-2*c+r)||1);pk.push({f:(i+cl(-0.5,d,0.5))*SR/N,m:m[i]/top})}   // (50 Hz to 2.4 kHz)
   // (own: what a lower note's overtones, its fifth, third and seventh, don't explain)
   pk.forEach((q,i)=>{let own=q.m;for(let k=0;k<i;k++){const g=pk[k],h=Math.round(q.f/g.f);if([3,5,6,7,9,10].includes(h)&&Math.abs(12*Math.log2(q.f/(g.f*h)))<0.4)own-=g.m*1.1/h}P.push({x:12*Math.log2(q.f/440)+69-(semis-Math.round(semis)),own:Math.sqrt(Math.max(0,own)),all:Math.sqrt(q.m)})})}
  if(!P.length)return null;let cx=0,sx=0;P.forEach(q=>{cx+=q.own*Math.cos(2*Math.PI*q.x);sx+=q.own*Math.sin(2*Math.PI*q.x)});const tune=Math.atan2(sx,cx)/(2*Math.PI),W=new Array(12).fill(0),R=W.slice();
  P.forEach(q=>{const v=q.x-tune,k=Math.round(v),near=Math.max(0,1-1.6*Math.abs(v-k)),i=(k%12+12)%12;W[i]+=q.own*near;R[i]+=q.all*near});
  const sum=a=>a.reduce((s,v)=>s+v,1e-9),sw=sum(W),sr_=sum(R),mix=W.map((v,i)=>v/sw+R[i]/sr_),norm=Math.hypot(...mix),C=mix.map(v=>v/norm);
  // the major or minor chord that explains the most of it. CLEAR and STRONG were set on 30 songs against the chords on file and tried on 30 others: it spoke for
  // 42 in 100 bars, and 6 in 100 of the shifts it named took that chord out of the key
  let best=0,T=null,root=0;for(let t=0;t<12;t++)for(const h of [[0,3,7],[0,4,7]]){const c=h.map(x=>(t+x)%12),v=c.reduce((s,x)=>s+C[x],0)/Math.sqrt(3);if(v>best){best=v;T=c;root=t}}
  if(best<CLEAR)return null;
  const top=Math.max(...C);const o=C.map((v,i)=>v>=top*STRONG||T.includes(i)?i:-1).filter(i=>i>=0);o.root=root;return o}
 const scaleOf=key=>{const K=window.SLICETUNE?SLICETUNE.keyOf(key):null;return K?new Set(SLICETUNE.SCALE[K.minor?'minor':'major'].map(x=>(x+K.root)%12)):null};
 const keyNow=()=>MX.key||MX.info&&MX.info.key||'';
 // the shifts of chop j (its own semitones, -7 to 7) that leave all its notes in the key, or null when that is unsure
 function inKey(p,j){const T=heard(p,j),sc=scaleOf(keyNow());if(!T||!sc)return null;const o=[];for(let s=-CHOP;s<=CHOP;s++)if(stays(T,sc,s))o.push(s);return o.length?o:null}
 const stays=(T,sc,s)=>T.every(t=>sc.has(((t+s)%12+12)%12));
 // the notes of chop j as the song is set now (root: its chord's), or null
 function heard(p,j){const m=p._sm;if(!m||!m.mono)return null;const c=S.times(p,m.bpm)[j],K=m.notes||(m.notes=new Map()),k=[m.on,c.a.toFixed(3),c.b.toFixed(3)].join('|');
  if(!K.has(k)){K.set(k,notesIn(m.mono,m.buf.sampleRate,c.a,c.b,m.semis||0));while(K.size>64)K.delete(K.keys().next().value)}
  const T=K.get(k);if(!T)return null;const by_=Math.round(songAt(p))-Math.round(m.semis||0),up=t=>((t+by_)%12+12)%12,o=T.map(up);o.root=up(T.root);return o}
 // one chop on all sixteen keys: its semitones a key, low to high, itself on the eighth. They are the scale's notes counted from its chord's root (from the key's own
 // where the chord is unsure; every semitone where the mix has no key)
 function keysFor(p,j){const sc=scaleOf(keyNow()),T=heard(p,j),K=sc&&SLICETUNE.keyOf(keyNow()),root=T?((T.root+coff(p,j))%12+12)%12:K?K.root:0,all=[];for(let d=-NOTE;d<=NOTE;d++)if(!d||!sc||sc.has(((root+d)%12+12)%12))all.push(d);
  const i=cl(0,all.indexOf(0)-7,all.length-16);return all.slice(i,i+16)}
 // the semitones from the record at which all the notes of chop j are in the key (-28 to 28), or null when that is unsure
 const keepsAt=(p,j)=>{const T=heard(p,j),sc=scaleOf(keyNow());if(!T||!sc)return null;const now=Math.round(songAt(p)),o=[];for(let x=-28;x<=28;x++)if(stays(T,sc,x))o.push(now+x);return o};
 const keyName=()=>keyNow()?said(keyNow()):null;
 // whether that note leaves all of the chop's notes in the key: true, false, or null when it is unsure
 const keyStays=(p,j,d)=>{const T=heard(p,j),sc=scaleOf(keyNow());return T&&sc?stays(T,sc,own(p,j,d)):null};
 // all sixteen, each on a shift that keeps it in the key, no two neighbors alike where there is a choice; one that is unsure stays as recorded
 function spread(p){let was=null;const used={};return Array.from({length:16},(_,j)=>{const l=(inKey(p,j)||[0]).filter(s=>Math.abs(s)<=SPREAD);if(!l.includes(0)&&!l.length)l.push(0);
  const cost=s=>(s===was?10:0)+2*(used[s]||0)+Math.abs(s)*0.2+Math.abs(songAt(p)+s)*0.1,s=l.slice().sort((a,b)=>cost(a)-cost(b)||a-b)[0];was=s;used[s]=(used[s]||0)+1;return s})}

 // ---------- the song's two sliders: heard as they move (the voice that sounds bends at once; the sixteen bars follow)
 const NUM=TR.P||{},moved=(p,id)=>{S.bend(id);S.tune(id)};
 NUM.sctrans={min:-SONG,max:SONG,step:1,def:0,unit:'st',after:'skip',done:id=>S.changed(id),tip:'the whole song higher or lower, its tempo kept',get:trans,put:(p,id,v)=>{if(v)p.trans=v;else delete p.trans;moved(p,id)}};
 NUM.scct={min:-100,max:100,step:1,def:0,unit:'ct',after:'skip',done:id=>S.changed(id),tip:'fine: hundredths of a semitone',get:cents,put:(p,id,v)=>{p.ct=v;moved(p,id)}};

 // ---------- the Pitch editor
 const sg=v=>(v>0?'+':v<0?'−':'')+Math.abs(v),st=v=>`${sg(v)} semitone${Math.abs(v)===1?'':'s'}`;
 const tag=(p,j)=>{const v=coff(p,j);return v?`<em>${sg(v)}</em>`:''},noteTag=d=>noteOf(d)?`<em>${sg(noteOf(d))}</em>`:'';
 // a chop's own pitch on the waveform, as the Vocal Chopper has it: a line across the chop, there while it is moved, chosen or under the pointer
 const lineHTML=(p,j,on)=>{const v=coff(p,j);return `<i class="scpl${v||on?' on':''}" data-scpl="${j}" style="--o:${v}" title="this chop's own pitch: drag the line up or down (−${CHOP} to +${CHOP} semitones) · double-click: 0 · ⌥↑ ⌥↓ step the chosen chop's"><b>${v?sg(v):'0'}</b></i>`};
 // the sixteen pads: a chop each, or the chosen chop's sixteen notes
 function padsHTML(id,p){const sel=S.sel(id,p);if(!S.notes(id,p))return KEYS.map((k,j)=>`<button type="button" class="scpad${j===sel?' sel':''}" data-scpad="${j}" aria-label="Chop ${j+1}, key ${k}">${k}${tag(p,j)}</button>`).join('');
  return keysFor(p,sel).map((d,i)=>{const ok=keyStays(p,sel,d);return `<button type="button" class="scpad scnk${d?'':' sel'}${ok===false?' dim':''}" data-scnkey="${i}" aria-label="Chop ${KEYS[sel]}, ${d?st(d):'as it is'}, key ${KEYS[i]}" title="${d?st(d):'as it is'}${ok===null?'':ok?', in the key':', leaves the key'}">${KEYS[i]}<em>${sg(d)}</em></button>`}).join('')}
 function chopHTML(id,p){const j=S.sel(id,p),v=coff(p,j),ok=inKey(p,j),steps=Array.from({length:2*CHOP+1},(_,i)=>i-CHOP);
  return `<b>Chop <kbd>${KEYS[j]}</kbd></b><div class="scpst" data-scpst="${id}" role="slider" tabindex="0" aria-label="Chop ${KEYS[j]}, semitones" aria-valuemin="-${CHOP}" aria-valuemax="${CHOP}" aria-valuenow="${v}" aria-valuetext="${v?st(v):'as recorded'}${ok&&ok.includes(v)?', in the key':''}" title="press or drag to move this chop, and hear it · ← → a semitone · double-click puts it back">${steps.map(s=>`<i class="${s===v?'on':''}${ok&&ok.includes(s)?' in':''}">${sg(s)}</i>`).join('')}</div>
   <span class="scpsay">${ok?`<u></u>Ringed: it stays in ${esc(said(keyNow()))}.`:''}</span>`}
 const said=k=>{const m=/^([A-G][#b♯♭]?)(m?)/.exec(k);return m?`${m[1].replace('#','♯').replace('b','♭')} ${m[2]?'minor':'major'}`:k};
 function songSay(p){const f=p.song&&p.song.semis||0;return f?`The mix’s key already moves it ${st(f)}.`:''}
 const seg=(id,p)=>[['','Length kept','a moved chop keeps its length, so it stays on the beat'],['tape','Tape','a moved chop is faster when it is higher, slower when it is lower, as a tape or a record is']].map(([k,l,t])=>`<button type="button" class="tbtn${(p.pm==='tape'?'tape':'')===k?' on':''}" data-scpm="${id}:${k}" aria-pressed="${(p.pm==='tape'?'tape':'')===k}" title="${t}">${l}</button>`).join('');
 const allHTML=(id,p)=>`<b>All sixteen</b><div class="scprow">${seg(id,p)}</div><div class="scprow"><button type="button" class="tbtn" data-scpspread="${id}" ${Array.from({length:16},(_,j)=>inKey(p,j)).some(Boolean)?'title="each chop on a pitch that stays in the key, neighbors on different ones"':'disabled title="which notes the chops play isn’t clear enough here"'}>Spread over the key</button>${p.coff&&p.coff[by(p)]?`<button type="button" class="tbtn" data-scpback="${id}" title="every chop as recorded again">Put all back</button>`:''}</div>`;
 const keysHTML=(id,p)=>{const on=S.notes(id,p),j=S.sel(id,p);return `<b>The keys play</b><div class="scprow"><button type="button" class="tbtn${on?'':' on'}" data-scpkeys="${id}:" aria-pressed="${!on}">Sixteen chops</button><button type="button" class="tbtn${on?' on':''}" data-scpkeys="${id}:notes" aria-pressed="${on}" title="the keys and pads play the chosen chop on sixteen notes, low to high; Record writes them">Chop ${KEYS[j]} on sixteen notes</button></div><span class="scpsay">${on?`Low to high; click another chop on the waveform to play that one.${keyStays(p,j,0)===null?'':' Dim: it leaves the key.'}`:''}</span>`};
 const html=(id,p)=>`<div class="scpi" data-scpi="${id}"><div class="trdev"><b>The song</b>${TR.num(id,'sctrans','Semitones')}${TR.num(id,'scct','Cents')}<span class="scpsay" data-scpsong>${songSay(p)}</span></div>
  <div class="trdev" data-scpchop>${chopHTML(id,p)}</div><div class="trdev" data-scpall>${allHTML(id,p)}</div><div class="trdev" data-scpkey>${keysHTML(id,p)}</div></div>`;
 // the open editor again, in place: the chosen chop, what stays in the key (what has the focus keeps it)
 function paint(id){const box=L.querySelector(`[data-scpi="${CSS.escape(id)}"]`),p=MX.slots[id];if(!box||!p||!p._sm)return;
  for(const [k,h] of [['scpchop',chopHTML(id,p)],['scpall',allHTML(id,p)],['scpkey',keysHTML(id,p)]]){const el=box.querySelector(`[data-${k}]`);if(el._h===h)continue;const on=el.contains(document.activeElement)&&document.activeElement,at=on&&(on.dataset.scpst!=null?'[data-scpst]':on.dataset.scpm!=null?`[data-scpm="${CSS.escape(on.dataset.scpm)}"]`:on.dataset.scpspread!=null?'[data-scpspread]':on.dataset.scpkeys!=null?`[data-scpkeys="${CSS.escape(on.dataset.scpkeys)}"]`:'');el.innerHTML=h;el._h=h;if(at)el.querySelector(at)?.focus({preventScroll:true})}
  const s=box.querySelector('[data-scpsong]'),t=songSay(p);if(s.textContent!==t)s.textContent=t}

 // the chop's steps under the hand: pressed, the chop sounds at that pitch; dragged, it moves with the hand; let go, it is kept
 let drag=null,last={t:0,id:''};
 const at=(el,x)=>{const r=el.getBoundingClientRect();return cl(-CHOP,Math.floor((x-r.left)/r.width*(2*CHOP+1))-CHOP,CHOP)};
 function move(id,p,j,v){if(coff(p,j)===v)return false;put(p,j,v);S.bend(id);S.paint(id);ask(id,90);return true}
 L.addEventListener('pointerdown',e=>{const el=e.target.closest('[data-scpst]');if(!el||e.button)return;const id=el.dataset.scpst,p=MX.slots[id];if(!p)return;e.preventDefault();const j=S.sel(id,p),was=coff(p,j),twice=last.id===id+j&&performance.now()-last.t<400&&Math.abs(e.clientX-last.x)<6;last={id:id+j,t:twice?0:performance.now(),x:e.clientX};
  drag={id,p,j,was,ptr:e.pointerId,el:()=>L.querySelector(`[data-scpst="${CSS.escape(id)}"]`)};move(id,p,j,twice?0:at(el,e.clientX));drag.el()?.focus({preventScroll:true});if(twice)drag.back=true;S.sound(id,j)});
 // the line on the waveform: the same, up and down, a semitone every 6 px
 L.addEventListener('pointerdown',e=>{const el=e.target.closest('[data-scpl]');if(!el||e.button)return;const id=el.closest('[data-scbox]').dataset.scbox,p=MX.slots[id],j=+el.dataset.scpl;if(!p)return;e.preventDefault();const twice=last.id===id+j&&performance.now()-last.t<400;last={id:id+j,t:twice?0:performance.now(),x:e.clientX};
  S.pick(id,p,j);drag={id,p,j,was:coff(p,j),ptr:e.pointerId,y:e.clientY,el:()=>null};if(twice){drag.back=true;move(id,p,j,0)}S.paint(id);S.sound(id,j)});
 window.addEventListener('keydown',e=>{if(!e.altKey||e.metaKey||e.ctrlKey||e.key!=='ArrowUp'&&e.key!=='ArrowDown'||/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName||''))return;const id=S.chosen(),p=id&&MX.slots[id];if(!p)return;e.preventDefault();e.stopImmediatePropagation();const j=S.sel(id,p);if(move(id,p,j,cl(-CHOP,coff(p,j)+(e.key==='ArrowUp'?1:-1),CHOP))){S.sound(id,j);S.quiet();S.changed(id)}},true);
 window.addEventListener('pointermove',e=>{const d=drag;if(!d||e.pointerId!==d.ptr||d.back)return;if(d.y!=null){if(MX.slots[d.id]===d.p&&move(d.id,d.p,d.j,cl(-CHOP,d.was+Math.round((d.y-e.clientY)/6),CHOP)))S.sound(d.id,d.j,true);return}const el=d.el();if(!el||MX.slots[d.id]!==d.p){drag=null;S.quiet();return}if(move(d.id,d.p,d.j,at(el,e.clientX)))S.sound(d.id,d.j,true)});
 const end=(kept,e)=>{const d=drag;if(!d||e&&e.pointerId!==d.ptr)return;drag=null;S.quiet();if(MX.slots[d.id]!==d.p)return;if(!kept)move(d.id,d.p,d.j,d.was);else if(coff(d.p,d.j)!==d.was)S.changed(d.id)};
 window.addEventListener('pointerup',e=>end(true,e));window.addEventListener('pointercancel',e=>end(false,e));
 window.addEventListener('keydown',e=>{if(e.key==='Escape'&&drag){end(false);e.preventDefault();e.stopImmediatePropagation()}},true);
 L.addEventListener('keydown',e=>{const el=e.target.closest('[data-scpst]'),d={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(!el||!d||e.metaKey||e.ctrlKey||e.altKey)return;e.preventDefault();e.stopPropagation();
  const id=el.dataset.scpst,p=MX.slots[id],j=S.sel(id,p);if(move(id,p,j,cl(-CHOP,coff(p,j)+d,CHOP))){S.sound(id,j);S.quiet();S.changed(id)}});
 L.addEventListener('click',e=>{const q=e.target.closest('[data-scpkeys]');if(q){const [id,k]=q.dataset.scpkeys.split(':'),p=MX.slots[id];if(p){S.setNotes(id,p,k==='notes');S.paint(id);ask(id)}return}
  const m=e.target.closest('[data-scpm]'),s=e.target.closest('[data-scpspread]'),b=e.target.closest('[data-scpback]');if(!m&&!s&&!b)return;const id=m?m.dataset.scpm.split(':')[0]:(s||b).dataset[s?'scpspread':'scpback'],p=MX.slots[id];if(!p)return;
  if(m){if(m.dataset.scpm.endsWith(':tape'))p.pm='tape';else delete p.pm}
  else{const o={...p.coff};if(s)o[by(p)]=spread(p);else delete o[by(p)];p.coff=setOut(o);if(!p.coff)delete p.coff}
  S.bend(id);S.changed(id);S.paint(id)});
 return {ask,coff,halfBars,html,inKey,lineHTML,keepsAt,keyName,keysFor,keyStays,noteOf,notesIn,noteTag,padsHTML,out,paint,PIECES,rateTo,songAt,spread,tag,tapes,voice,get none(){return none}};
}};
