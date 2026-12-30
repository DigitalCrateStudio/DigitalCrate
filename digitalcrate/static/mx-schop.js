// DigitalCrate — the Mashup's Sample Chops: sixteen bars of one song without its drums, cut into sixteen chops that the
// keys 1 2 3 4, Q W E R, A S D F, Z X C V play (in the song's order) and a two-bar lane records. A part of the Mashup
// in a file of its own: studio.js calls MASHUP.schop(hooks) after the chopper, before the saved mix is restored.
// The server's twins of scLines, scTimes, scLoopBuf and the voice in scHit are in mix/schop.py: keep them together
// (tests/test_sample_chops_page.py holds them to each other). Its pitch, and the pieces a moved chop plays, are in mx-choppitch.js.
(window.MASHUP=window.MASHUP||{}).schop=function({api,apply,barLenM,chain,decode,draw,hpush,cardPaint=()=>{},inSight=()=>true,L,laneSel=()=>new Set(),MX,PAT,pitch,play,role,save,state,stopSrc,
  sync,tkKept,TR,trHist,trSM,trVol,exploreHTML=()=>'',heard=(id,p)=>p,voices={feel:()=>({offset:0,gain:1}),grooveShift:()=>0}}){
 const SC_KEYS=['1','2','3','4','Q','W','E','R','A','S','D','F','Z','X','C','V'],
  SC_CODES=['Digit1','Digit2','Digit3','Digit4','KeyQ','KeyW','KeyE','KeyR','KeyA','KeyS','KeyD','KeyF','KeyZ','KeyX','KeyC','KeyV'],
  SC_STEMS=[['other','Instruments'],['bass','Bass'],['vocals','Vocals']],   // (a song's layers that can sound; its drums never do)
  SC_WAYS=[['hold','hold'],['shot','one shot'],['loop','loop'],['pong','back and forth']],
  SC_ENVS=[['a','Attack'],['d','Decay'],['s','Sustain'],['r','Release']],SC_ADSR={a:2,d:300,s:100,r:20},SC_XFADE=30,
  SC_MS=[0,1,2,3,4,5,6,8,10,12,15,20,25,30,40,50,60,80,100,120,150,200,250,300,400,500,600,800,1000,1500,2000],
  SC_BR={a:'Start',b:'End',ls:'Loop start',le:'Loop end'},SC_LENS=[1,2,4,8],SC_SLOW=40,SC_FAST=240,SC_EARLY=0.17,   // (Record: a hit up to two thirds of the way to the next line still goes to the line before it)
  cl=(lo,v,hi)=>Math.max(lo,Math.min(hi,v)),num=v=>typeof v==='number'&&isFinite(v)?v:null;
 // a Sample Chops part is told by its lines (the 8th-note line each chord-change chop begins on); its song is under
 // p.song, so nothing reads it as a stem part
 const isSc=p=>!!p&&Array.isArray(p.lines);
 const scWay=p=>SC_WAYS.some(w=>w[0]===p.way)?p.way:'hold',scLoops=p=>scWay(p)==='loop'||scWay(p)==='pong',
  scFade=p=>cl(0,num(p.xfade)??SC_XFADE,200),scBy=p=>p.cutby==='eighths'?'eighths':'chords',
  scEnv=p=>{const v=p.adsr&&typeof p.adsr==='object'?p.adsr:{},ms=k=>cl(0,num(v[k])??SC_ADSR[k],2000);return {a:ms('a'),d:ms('d'),s:cl(0,num(v.s)??SC_ADSR.s,100),r:ms('r')}},
  scTaps=p=>Array.isArray(p.taps)?p.taps:(p.taps=[]),
  // the lane's bars (2, unless it was set) and steps; the notes that play (those past its end wait), and one's strength, 0 to 1
  scBars=p=>PAT.laneBars(p),scSteps=p=>16*scBars(p),scPlayed=p=>PAT.tapsIn(p),scAmp=n=>n.v>0&&n.v<127?n.v/127:1,
  scHave=p=>p._sm?SC_STEMS.map(x=>x[0]).filter(s=>p._sm.bufs[s]):SC_STEMS.map(x=>x[0]),
  // the layers that sound: the ones the part names that the song has; all the song's when it names none (one always sounds)
  scLay=p=>{const have=scHave(p),on=have.filter(s=>Array.isArray(p.lay)&&p.lay.includes(s));return on.length?on:have};
 // the tempo its song is stretched to, all sixteen bars of it with their pitch kept: its own, or the mix's. The lane is
 // always in the mix's. scK: what the braces' ms count for at a tempo, having been set at another (a chop stays where it
 // is in the bars)
 const scBpm=p=>num(p.sbpm)?cl(SC_SLOW,p.sbpm,SC_FAST):MX.bpm,scK=(p,bpm)=>num(p.brbpm)>0?p.brbpm/bpm:1;
 // each key's 8th-note line and the 8ths to the next (mix/schop.py chop_lines)
 function scLines(p){
  if(scBy(p)==='eighths'){const w=cl(0,Math.trunc(num(p.bar8)||0),14);return Array.from({length:16},(_,i)=>({e:w*8+i,n:1}))}
  const v=p.lines,ok=Array.isArray(v)&&v.length===16&&v.every((x,i)=>Number.isInteger(x)&&x>=0&&x<128&&(!i||x>v[i-1])),S=ok?v:Array.from({length:16},(_,i)=>i*8);
  return S.map((x,i)=>({e:x,n:(i+1<16?S[i+1]:128)-x}))}
 // each key's braces in seconds from the top of the sixteen bars (mix/schop.py chop_times). Start: ms from the chop's
 // own line. End: ms from the next line, or none while it sits on the next chop's Start. The loop's two: ms from the
 // chop's line, or none while the loop ends on End and is 200 ms long
 function scTimes(p,bpm){const e8=240/bpm/8,r=scK(p,bpm),dur=128*e8,Ls=scLines(p),B=p.braces&&Array.isArray(p.braces[scBy(p)])?p.braces[scBy(p)]:[],
   o=Ls.map((_,j)=>B[j]&&typeof B[j]==='object'?B[j]:{}),A=Ls.map((c,j)=>Math.max(0,c.e*e8+(num(o[j].a)||0)/1000*r));
  return Ls.map((c,j)=>{const g=c.e*e8,gEnd=g+c.n*e8,a=A[j],nx=j+1<16?A[j+1]:gEnd,ob=num(o[j].b),ols=num(o[j].ls),ole=num(o[j].le),
    b=cl(a+0.03,ob==null?nx:gEnd+ob/1000*r,dur),le=ole==null?b:cl(a+0.02,g+ole/1000*r,b),ls=cl(a+0.005,ols==null?le-0.2*r:g+ols/1000*r,le-0.01);
   return {a,b,ls,le,g,gEnd,nx,e:c.e}})}
 const scChops=p=>scTimes(p,scBpm(p)),scE8=p=>30/scBpm(p),scDur=p=>128*scE8(p),scSL=()=>barLenM()/16;
 // the braces of the way the part is cut now, sixteen of them, there to be written to
 function scBraces(p){const k=scBy(p);if(!num(p.brbpm))p.brbpm=scBpm(p);if(!p.braces||typeof p.braces!=='object')p.braces={};if(!Array.isArray(p.braces[k]))p.braces[k]=[];const B=p.braces[k];
  for(let j=0;j<16;j++)if(!B[j]||typeof B[j]!=='object')B[j]={a:0,b:null,ls:null,le:null};return B}
 const scPlace=e=>`${Math.floor(e/8)+1}.${e%8+1}`,f1=n=>(Math.round(n*10)/10).toFixed(1);
 // ---------- its numbers that are the Mashup's own controls (mx-slider.js): the note's shape and the loop's Fade in the box, BPM in the header
 const NUM=TR.P||{};
 SC_ENVS.forEach(([k,l])=>{NUM['sc'+k]={min:0,max:k==='s'?100:2000,step:1,def:SC_ADSR[k],unit:k==='s'?'pct':'ms',after:'skip',...(k==='s'?{}:{marks:SC_MS}),done:id=>scChanged(id),
  tip:{a:'how long a note takes to come in',d:'how long it takes to fall to Sustain',s:'how loud a held note stays',r:'how long it takes to go once it is let go'}[k],get:p=>scEnv(p)[k],put:(p,id,v)=>{p.adsr={...scEnv(p),[k]:v}}}});
 NUM.scfade={min:0,max:200,step:5,fine:1,def:SC_XFADE,unit:'ms',after:'skip',done:id=>scChanged(id),tip:'the crossfade where the loop turns',get:p=>scFade(p),put:(p,id,v)=>{p.xfade=v}};
 // (the song follows while it is dragged: scTune. Reset: the mix's tempo again)
 const scTempo=(p,id,v)=>{p.sbpm=v;L.querySelector(`[data-scbpm="${CSS.escape(id)}"]`)?.classList.toggle('cur',!!num(v));scPaint(id,false);scTune(id)};
 NUM.scbpm={min:SC_SLOW,max:SC_FAST,step:1,fine:0.1,def:120,unit:'',after:'skip',done:id=>scChanged(id),tip:'the song\'s tempo here: all sixteen bars are stretched to it, their pitch kept, and every chop stays where it is in them. Reset: the mix\'s tempo',
  get:p=>+scBpm(p).toFixed(1),put:scTempo,reset:(p,id)=>{if(num(p.sbpm)){scTempo(p,id,null);scChanged(id)}}};
 // ---------- its pitch: static/mx-choppitch.js
 const PITCH=pitch({num,cl,by:scBy,keys:SC_KEYS,fade:scFade,env:scEnv,lay:p=>scLay(p),times:(p,bpm)=>scTimes(p,bpm),sel:(id,p)=>scView(id,p).sel,pick:(id,p,j)=>{scView(id,p).sel=j},chosen:()=>{const id=TR.selected;return id&&isSc(MX.slots[id])?id:null},notes:(id,p)=>!!scView(id,p).notes,setNotes:(id,p,on)=>{scView(id,p).notes=on},taps:p=>scTaps(p),changed:id=>scChanged(id),
  paint:id=>scPaint(id),bend:id=>scBend(id),tune:id=>scTune(id),carry:(id,p)=>scCarry(id,p),
  sound:(id,j,on)=>{const p=MX.slots[id],v=p&&p._sc;if(on&&v&&v.j===j&&AC.currentTime<v.end)return;if(AC.state!=='running')AC.resume();if(!p._c){chain(id);apply(id)}const vo=scHit(id,p,j,AC.currentTime);if(vo)held.set('pitch',{v:vo,t:vo.t,j,id,p})},
  quiet:()=>{const h=held.get('pitch');if(h)setTimeout(()=>{if(held.get('pitch')===h)scRelease('pitch')},Math.max(0,450-1000*(AC.currentTime-h.t)))}});   // (a chop pressed only for a moment is still heard)
 // the strength of the lane's notes, beside it: the picked ones', or every one's (as the Variations editor says "all" where nothing is picked)
 const scPicked=(id,p)=>{const S=laneSel(id),T=scPlayed(p);return S.size?PAT.of(p).hits.filter(h=>Array.from({length:h.len},(_,i)=>h.s+i).some(s=>S.has(s))).map(h=>T.find(n=>n.s===h.s)):T};
 const scPut=(n,pc)=>{if(pc>=100)delete n.v;else n.v=Math.max(1,Math.round(pc*1.27))},scPc=n=>Math.round(scAmp(n)*100);
 NUM.scvel={min:10,max:100,step:1,def:100,unit:'pct',after:'skip',done:id=>scChanged(id),tip:'how hard the picked notes play, or all of them when none is picked. Or scroll over a note',get:(p,id)=>{const N=scPicked(id,p);return N.length?Math.round(N.reduce((s,n)=>s+scPc(n),0)/N.length):100},
  mixed:(p,id)=>new Set(scPicked(id,p).map(scPc)).size>1,put:(p,id,v)=>{scPicked(id,p).forEach(n=>scPut(n,v));scPaint(id)}};
 // ---------- what a part keeps (save, the track's history, the dirty check): written out field by field
 const brOut=v=>{const B=(Array.isArray(v)?v:[]).slice(0,16).map(o=>o&&typeof o==='object'?{a:num(o.a)||0,b:num(o.b),ls:num(o.ls),le:num(o.le)}:{a:0,b:null,ls:null,le:null});
  while(B.length&&!B[B.length-1].a&&B[B.length-1].b==null&&B[B.length-1].ls==null&&B[B.length-1].le==null)B.pop();return B};
 const tapOut=n=>({s:n.s,j:n.j,len:n.len,...(PITCH.noteOf(n.d)?{d:PITCH.noteOf(n.d)}:{}),...(scAmp(n)<1?{v:Math.round(n.v)}:{}),...(scRule(n)?{c:scRule(n)}:{})});   // (d: its semitones from its chop, once it has any)
 // its feel, Movement and whether it follows the Master Groove, each only once it is set (the names every other kind has)
 const scVar=p=>{const T=window.SLICETUNE,t=T?T.trackOf(p):{},f=BLEND.shotFeel?BLEND.shotFeel(p):{};return {fill:t.fill||undefined,vary:t.vary||undefined,drift:t.drift||undefined,pseed:t.seed>1?t.seed:undefined,shotSwing:f.shotSwing,shotTime:f.shotTime,shotDynamics:f.shotDynamics,feelSeed:f.feelSeed,gh:p.gh?1:undefined}};
 // a note's rule, as the other kinds keep a hit's: {ab: its loops, w: its chance}, or null
 const scRule=n=>{const T=window.SLICETUNE,c=T&&n.c?T.cleanCond({ab:n.c.ab,w:n.c.w}):null;return c};
 // the notes that play on pass k of the lane, as that pass has them: [{t: the tap, j, d}] (mix/schop.py lane_pass)
 function scPassOf(p,k){const N=scPlayed(p),T=window.SLICETUNE,t=T&&T.trackOf(p);if(!t||!t.vary&&!t.drift&&!N.some(n=>n.c))return N.map(n=>({t:n,j:n.j,d:PITCH.noteOf(n.d)}));
  const L={notes:N.map(n=>({s:n.s,j:n.j,d:PITCH.noteOf(n.d),v:n.v,c:scRule(n)})),...t},key=JSON.stringify(L);if(!p._lp||p._lp.key!==key)p._lp={key,M:new Map()};const M=p._lp.M;
  if(!M.has(k)){M.set(k,T.lanePass(L,k));while(M.size>24)M.delete(M.keys().next().value)}return M.get(k).map(o=>({t:N[o.i],j:o.j,d:o.d}))}
 const scOut=p=>isSc(p)?{song:p.song?{track:p.song.track,bar0:p.song.bar0,k:p.song.k||1,semis:p.song.semis||0,artist:p.song.artist||'',title:p.song.title||''}:undefined,
   lines:p.lines.slice(),lay:Array.isArray(p.lay)?p.lay.slice():SC_STEMS.map(x=>x[0]),cutby:scBy(p),bar8:cl(0,Math.trunc(num(p.bar8)||0),14),
   braces:{chords:brOut(p.braces&&p.braces.chords),eighths:brOut(p.braces&&p.braces.eighths)},way:scWay(p),xfade:scFade(p),adsr:scEnv(p),sbpm:num(p.sbpm)?scBpm(p):null,brbpm:num(p.brbpm),
   taps:scTaps(p).map(tapOut),...PITCH.out(p),...scVar(p)}:{};
 const scSongKey=p=>p&&p.song?JSON.stringify([p.song.track,p.song.bar0,p.song.k||1]):'';
 const scPlays=p=>isSc(p)&&!!p.song&&scPlayed(p).length>0;
 // a change kept: the track's history holds the part as it is now (↶ ↷ bring it back as you left it), then save
 function scNote(id,p){const e=MX.hist[id]&&MX.hist[id][MX.hpos[id]];if(isSc(e)&&scSongKey(e)===scSongKey(p))Object.assign(e,scOut(p),{ct:p.ct||0,n:p.n})}
 function scChanged(id){const p=MX.slots[id];if(!isSc(p))return;scNote(id,p);save();PITCH.ask(id)}

 // ---------- the view: the one waveform is looked at closer or wider in place, and moved along by dragging it sideways
 const VIEWS=new Map();
 const scAll=p=>scBy(p)==='eighths'?{t0:cl(0,Math.trunc(num(p.bar8)||0),14)*8*scE8(p),span:16*scE8(p)}:{t0:0,span:scDur(p)};   // (the sixteen chops, filling the view)
 function scView(id,p){const of=[scSongKey(p),scBy(p),p.bar8||0].join('|'),bpm=scBpm(p);let v=VIEWS.get(id);if(v&&v.bpm!==bpm){v.t0*=v.bpm/bpm;v.span*=v.bpm/bpm;v.bpm=bpm}   // (another tempo: the same bars in view)
 
  if(!v||v.of!==of){v={...scAll(p),of,bpm,sel:v?v.sel:0,brace:v?v.brace:'a',notes:!!(v&&v.notes)};VIEWS.set(id,v)}return v}
 const scFit=(p,v)=>{v.span=cl(0.02,v.span,scDur(p));v.t0=cl(0,v.t0,scDur(p)-v.span)};
 const scZoomed=(p,v)=>v.span<scAll(p).span*0.98;
 // closer than all sixteen: a chop chosen out of sight is brought into view, at the same closeness
 function scSee(p,v){const c=scChops(p)[v.sel];if(scZoomed(p,v)&&(c.a<v.t0+0.02*v.span||c.a>v.t0+0.85*v.span)){v.t0=c.a-0.15*v.span;scFit(p,v)}}
 const scBrace=(p,v)=>!scLoops(p)&&(v.brace==='ls'||v.brace==='le')?'a':v.brace;

 // ---------- the sixteen bars: a file a layer from the server; the layers that are on, summed, are what the keys play
 // and what the waveform shows
 // (at another tempo than it is asked for, the song still plays: at the tempo it has, until the new one is there)
 const scMatSong=p=>p.song?[p.song.track,p.song.bar0,p.song.k||1,p.song.semis||0].join('|'):'',scMatKey=p=>p.song?[scMatSong(p),PITCH.songAt(p),scBpm(p)].join('|'):'';
 const scReady=p=>!!(p&&p._sm&&p._sm.buf&&p._sm.song===scMatSong(p));
 function scRemix(p){const m=p._sm;if(!m)return;const on=scLay(p),bufs=on.map(s=>m.bufs[s]).filter(Boolean);if(!bufs.length){m.buf=null;return}
  const n=Math.min(...bufs.map(b=>b.length)),sr=bufs[0].sampleRate,A=new Float32Array(n),B=new Float32Array(n);
  for(const b of bufs){const l=b.getChannelData(0),r=b.numberOfChannels>1?b.getChannelData(1):l;for(let i=0;i<n;i++){A[i]+=l[i];B[i]+=r[i]}}
  const buf=AC.createBuffer(2,n,sr);buf.copyToChannel(A,0);buf.copyToChannel(B,1);let pk=0.05;const mono=new Float32Array(n);
  for(let i=0;i<n;i++){const v=(A[i]+B[i])/2;mono[i]=v;const a=v<0?-v:v;if(a>pk)pk=a}
  Object.assign(m,{buf,ch:[A,B],mono,pk,on:on.join(),loops:new Map(),wv:null})}
 // the last six files, decoded (a song's three layers at two tempos): dragging the tempo makes three for each it passes, 30 to 40 MB together
 const FILES=new Map();
 function fileOf(u){let b=FILES.get(u);if(b)FILES.delete(u);else{b=decode(u);b.catch(()=>{if(FILES.get(u)===b)FILES.delete(u)})}FILES.set(u,b);while(FILES.size>6)FILES.delete(FILES.keys().next().value);return b}
 // the song of a part that isn't in the mixer yet (a snapshot being made ready), asked for and read, so that it is here at once then. ask(what, with what) -> the answer
 async function scAhead(p,info,id,ask){if(!p.song)return;const q={...p,song:{...p.song}},s=info&&info.slots&&info.slots[id+'~0'];if(s&&Number.isFinite(+s.semis))q.song.semis=+s.semis-(+s.off||0);if(!num(q.brbpm))q.brbpm=scBpm(q);
  const r=await ask('api/stems/schop',{song:{track:q.song.track,bar0:q.song.bar0,k:q.song.k||1,semis:PITCH.songAt(q)},bpm:scBpm(q)});await Promise.all(Object.values(r&&r.urls||{}).map(u=>fileOf(url(u))))}
 async function scSync(id,p,current,info){
  if(!p.song)return;
  {const s=info&&info.slots&&info.slots[id+'~0'];if(s&&Number.isFinite(+s.semis))p.song.semis=+s.semis-(+s.off||0)}   // (the song's shift to the mix's key, as the server has it for a stem: it follows a change of key; off: the semitones of its own the page sent, counted in there)
  if(!num(p.brbpm)){p.brbpm=scBpm(p);const e=MX.hist[id]&&MX.hist[id][MX.hpos[id]];if(isSc(e)&&scSongKey(e)===scSongKey(p))e.brbpm=p.brbpm}
  const key=scMatKey(p),song=scMatSong(p),bpm=scBpm(p),semis=PITCH.songAt(p),had=scReady(p),nth=p._asked=(p._asked||0)+1;
  if(p._sm&&p._sm.key===key){if(p._sm.on!==scLay(p).join())scRemix(p);if(!p._c){chain(id);apply(id)}PITCH.ask(id);return}
  if(!had){scStop(p);p._loading=true}p.err=null;
  try{const r=await api('api/stems/schop',{song:{track:p.song.track,bar0:p.song.bar0,k:p.song.k||1,semis},bpm});
   if(!r||r.error)throw new Error(r&&r.error||'no audio');
   const bufs={};await Promise.all(Object.entries(r.urls||{}).map(async([s,u])=>{bufs[s]=await fileOf(url(u))}));
   if(!current()||MX.slots[id]!==p||scMatSong(p)!==song||nth<(p._got||0))return;p._got=nth;
   if(p.lines.length!==16&&Array.isArray(r.lines))p.lines=r.lines.slice();   // (a new song: its chord changes, found once; a tempo change keeps them)
   p._sm={key,song,bpm,semis,bufs,dur:r.dur};scRemix(p);PITCH.ask(id,drag?300:70);p._loading=false;chain(id);apply(id);if(had){scCarry(id,p);if(drag){scPaint(id,false);return}}
   const e=MX.hist[id]&&MX.hist[id][MX.hpos[id]];if(isSc(e)&&scSongKey(e)===scSongKey(p))e.lines=p.lines.slice();
   draw()}   // (shown now: the mix's sync draws only once every other track is there too)
  catch(e){if(MX.slots[id]===p&&nth>=(p._got||0)){p._loading=false;p.err=e.message||String(e);draw()}}}
 // its tempo is being dragged: the newest is asked for as soon as the one before it has come
 const TUNES=new Map();
 async function scTune(id){if(TUNES.has(id)){TUNES.set(id,true);return}const p=MX.slots[id];if(!isSc(p)||!p.song)return;TUNES.set(id,false);
  await scSync(id,p,()=>true);const again=TUNES.get(id);TUNES.delete(id);if(again)scTune(id)}

 // ---------- sound: one voice. hold: from Start for as long as the key or the note, and no further than End; one
 // shot: Start to End; loop and back and forth: Start to the loop's end once, then round between the loop's two braces
 // for as long as the key is down (loop jumps back to its start, back and forth runs backward to it and forward again).
 // Where it turns or jumps, what was playing carries on for the Fade and goes down while what comes next comes up
 function scLoopBuf(p,c,way,m=p._sm){const o=m.off||0,key=[way,c.a,c.ls,c.le,scFade(p)].join('|');if(m.loops.has(key))return m.loops.get(key);
  const sr=m.buf.sampleRate,N=o+m.buf.length,A=Math.round(c.a*sr),LS=Math.max(A,Math.round(c.ls*sr)),LE=Math.max(LS+64,Math.round(c.le*sr)),Ln=LE-LS,lead=LE-A,
   X=Math.max(0,Math.min(Math.round(scFade(p)/1000*sr),Math.floor(Ln/2))),buf=AC.createBuffer(2,lead+(way==='pong'?2*Ln:Ln),sr);
  for(let ch=0;ch<2;ch++){const M=m.ch[ch],at=i=>i>=o&&i<N?M[i-o]:0,out=buf.getChannelData(ch);
   for(let i=0;i<lead;i++)out[i]=at(A+i);
   if(way==='pong'){for(let i=0;i<Ln;i++){out[lead+i]=at(LE-1-i);out[lead+Ln+i]=at(LS+i)}
    for(let i=0;i<X;i++){const f=i/X,up=Math.sin(f*Math.PI/2),dn=Math.cos(f*Math.PI/2);out[lead+i]=out[lead+i]*up+at(LE+i)*dn;out[lead+Ln+i]=out[lead+Ln+i]*up+at(LS-1-i)*dn}}
   else{for(let i=0;i<Ln;i++)out[lead+i]=at(LS+i);for(let i=0;i<X;i++){const f=i/X,up=Math.sin(f*Math.PI/2),dn=Math.cos(f*Math.PI/2);out[lead+i]=out[lead+i]*up+at(LE+i)*dn}}}
  const r={buf,lead:lead/sr,L:Ln/sr,ls:LS/sr,le:LE/sr};m.loops.set(key,r);while(m.loops.size>20)m.loops.delete(m.loops.keys().next().value);return r}
 // the envelope: up to full over Attack, down to Sustain over Decay, and from wherever it is to nothing over Release
 // once the key is up
 const scEnvAt=(v,t)=>{const d=t-v.et,{a,dc,s}=v.env;return v.amp*(d<=0?0:d<a?d/a:d<a+dc?1-(1-s)*(d-a)/dc:s)};
 function scOff(v,when){const now=AC.currentTime,g=v.g.gain;
  if(when<=v.t){try{g.cancelScheduledValues(0);g.setValueAtTime(0,now);v.src.stop(Math.max(now,v.t)+0.01)}catch(x){}v.off=v.end=v.t;return}   // (cut before it began: it never sounds)
  const e=Math.max(when,now);if(v.off!=null&&v.off<=e)return;v.off=e;
  try{g.cancelScheduledValues(e);g.linearRampToValueAtTime(scEnvAt(v,e),e);g.linearRampToValueAtTime(0,e+v.env.r);v.src.stop(e+v.env.r+0.02)}catch(x){}v.end=e+v.env.r}
 // on: a voice that goes on with one that sounded at another tempo ({d: s into it, et: when that one began})
 function scHit(id,p,j,when,len,on,d=0,amp=1){const m=p._sm;if(!scReady(p)||MX.slots[id]!==p)return null;const c=scTimes(p,m.bpm)[j];if(!c)return null;
  const t=Math.max(when,AC.currentTime),way=scWay(p),lp=way==='loop'||way==='pong',E=scEnv(p),d0=on?on.d:0,{m:from,have,rate}=PITCH.voice(p,j,d),o=from.off?from.off/from.buf.sampleRate:0;if(p._sc)scOff(p._sc,t);
  const src=AC.createBufferSource(),g=AC.createGain(),lb=lp?scLoopBuf(p,c,way,from):null;if(rate!==1)src.playbackRate.value=rate;src.connect(g);g.connect(chain(id).in);src.onended=()=>{src.disconnect();g.disconnect()};scLight();
  if(lp){src.buffer=lb.buf;src.loop=true;src.loopStart=lb.lead;src.loopEnd=lb.buf.duration;src.start(t,d0<lb.lead?d0:lb.lead+(d0-lb.lead)%(lb.buf.duration-lb.lead))}else{src.buffer=from.buf;src.start(t,Math.min(c.a+d0-o,from.buf.duration-0.01))}
  const v={src,g,j,d,amp,t,et:on?on.et:t,d0,pt:t,pd:d0,have,rate,len:c.b-c.a,bpm:m.bpm,a:c.a,own:scLast(p,j,c.b-c.a-d0,rate,d),way,lb,off:null,end:Infinity,env:{a:Math.max(0.001,E.a/1000),dc:Math.max(0.001,E.d/1000),s:E.s/100,r:Math.max(0.004,E.r/1000)}};
  g.gain.setValueAtTime(0,t);if(on)g.gain.linearRampToValueAtTime(scEnvAt(v,t+0.01),t+0.01);
  for(const[x,y]of[[amp,v.et+v.env.a],[amp*v.env.s,v.et+v.env.a+v.env.dc]])if(!on||y>t+0.01)g.gain.linearRampToValueAtTime(x,y);
  if(!lp)scOff(v,t+v.own);if(len&&way!=='shot')scOff(v,t+len);p._sc=v;return v}
 // how long s seconds of a chop last at a speed: tape's, as long as that takes; a stand-in for a piece ends no later than the piece will
 const scLast=(p,j,s,rate,d)=>Math.max(0,rate===1?s:PITCH.tapes(p,j,d)||rate>1?s/rate:s);
 // how far into its chop a voice is (its speed may have changed since it began)
 const scInto=(v,now)=>v.pd+(now-v.pt)*v.rate;
 // the pitch is moved: what sounds bends with it at once
 function scBend(id){const p=MX.slots[id],v=p&&p._sc,now=AC.currentTime;if(!v||now>=v.end)return;const rate=PITCH.rateTo(p,v.j,v.have,v.d);if(rate===v.rate)return;const t=Math.max(now,v.t);v.pd=scInto(v,t);v.pt=t;v.rate=rate;v.src.playbackRate.setTargetAtTime(rate,t,0.006);
  if(!v.lb)scOff(v,t+scLast(p,v.j,v.len-v.pd,rate,v.d))}
 // the key is still down as the song comes at another tempo or pitch, or its chop's piece comes: the chop goes on from the same place in the bars
 function scCarry(id,p){const o=p._sc,now=AC.currentTime,h=o&&[...held.values()].find(h=>h.v===o);if(!h||o.bpm===p._sm.bpm&&(o.rate===1||PITCH.voice(p,o.j,o.d).rate===o.rate)||o.off!=null&&o.off<=now)return;
  o.env.r=0.01;h.v=scHit(id,p,o.j,now,null,{d:scInto(o,now)*o.bpm/p._sm.bpm,et:o.et},o.d,o.amp)||o;h.v.k=o.k}
 const scPos=(v,now)=>{const d=scInto(v,now),b=v.lb;if(!b||d<b.lead)return v.a+d;const k=(d-b.lead)%(v.way==='pong'?2*b.L:b.L);return v.way==='loop'?b.ls+k:k<b.L?b.le-k:b.ls+(k-b.L)};
 // the track stops (the transport, the die, the track taken out): its voice goes quiet at once
 function scStop(p,when){const v=p&&p._sc;if(!v)return;const t=Math.max(when||0,AC.currentTime);try{v.g.gain.cancelScheduledValues(t);v.g.gain.setTargetAtTime(0,t,0.006);v.src.stop(t+0.05)}catch(x){}v.off=v.off==null?t:Math.min(v.off,t);v.end=Math.min(v.end,t+0.03);p._sc=null;if(p._st)p._st=null}
 // how early or late, and how loud, a note on a line plays (mx-voice.js feel: as a one-shot's)
 const scFelt=(p,s,sl,k)=>voices.feel(p,s,sl,p.gh?voices.grooveShift(MX,k,sl):0);
 // a note as it is heard at step k of the mix: how long after its line it begins, how long it lasts, how loud (mix/schop.py lane_hits)
 const scHeard=(p,n,k,sl)=>{const steps=scSteps(p),len=Math.max(1,Math.min(n.len,steps-n.s)),a=scFelt(p,n.s,sl,k),b=scFelt(p,(n.s+len)%steps,sl,k+len);return {after:a.offset,len:len*sl+b.offset-a.offset,amp:scAmp(n)*a.gain}};
 // what Explore's ideas need to know of the chops (mx-ideas.js SCHOP): how long each lasts and how far on the next begins, in steps, where the one runs right into the other and
 // the song is at the mix's tempo; where each is and stays in the key, in semitones from the record
 function scKnown(p){const C=scChops(p),sl=scSL(),J=C.map((_,j)=>j);return {lens:C.map(c=>(c.b-c.a)/sl),gap:num(p.sbpm)&&Math.abs(scBpm(p)-MX.bpm)>0.01?null:C.map((c,j)=>{const n=j<15?(C[j+1].a-c.a)/sl:0;return n>0&&Math.abs(c.b-C[j+1].a)<0.005&&Math.abs(n-Math.round(n))<0.06?Math.round(n):null}),
  coff:J.map(j=>PITCH.coff(p,j)),base:J.map(j=>PITCH.songAt(p)+PITCH.coff(p,j)),stays:J.map(j=>PITCH.keepsAt(p,j)),key:PITCH.keyName()}}
 // the lane, while the mix plays: each note a voice on its step, a little ahead of the clock
 // (it runs while such a track is in the mix and the mix plays: scRun, asked by the mixer's own clock)
 let clock=0;
 function scRun(){if(!clock&&MX.order.some(id=>isSc(MX.slots[id]))){clock=setInterval(scTick,25);scTick()}}
 function scTick(){if(!MX.on||!MX.order.some(id=>isSc(MX.slots[id]))){clearInterval(clock);clock=0;return}const now=AC.currentTime,sl=scSL(),lead=now+0.12;
  MX.order.forEach(id=>{const p=MX.slots[id];if(!isSc(p)||!scReady(p))return;
   if(!p._st||p._st.t0!==MX.t0||p._st.sl!==sl)p._st={t0:MX.t0,sl,k:Math.max(0,Math.ceil((now-MX.t0)/sl-1e-6))};
   const S=p._st,now_=heard(id,p,S.k),loose=now_.shotSwing||now_.shotTime||p.gh,ahead=lead+(loose?0.45*sl:0);   // (a hit can come up to 0.45 of a step before its line)
   while(MX.t0+S.k*sl<ahead){const when=MX.t0+S.k*sl,q=heard(id,p,S.k),steps=scSteps(q),s=S.k%steps;   // (q: the track, or an idea for it being heard)
    for(const {t:n,j,d} of scPassOf(q,Math.floor(S.k/steps)))if(n.s===s&&n._k!==S.k){try{const x=scHeard(q,n,S.k,sl);scHit(id,p,j,when+x.after,x.len,null,d,x.amp)}catch(e){console.error('sample chops',id,e)}}S.k++}})}

 // ---------- playing a chop: the keys and the pads. A tap plays the chop; a new chop cuts the one before it
 const held=new Map(),isDown=new Set();
 function scWrite(p,s,j,len,d){p.taps=scTaps(p).filter(n=>n.s!==s);for(const n of p.taps)if(n.s<s&&n.s+n.len>s)n.len=s-n.s;const n={s,j,len,...(d?{d}:{})};p.taps.push(n);return n}
 // k: the pad or key of the sixteen, where they play the chosen chop's notes
 function scPress(id,j,key,k){if(isDown.has(key))return;const p=MX.slots[id];if(!isSc(p))return;isDown.add(key);const v=scView(id,p),d=k!=null?PITCH.keysFor(p,j)[k]:0,rec=MX.on&&MX.scRec===id;
  if(v.sel!==j){v.sel=j;if(!rec)scSee(p,v);scPaint(id)}
  if(AC.state!=='running')AC.resume();if(!p._c){chain(id);apply(id)}
  const vo=scHit(id,p,j,AC.currentTime,null,null,d);if(!vo){isDown.delete(key);return}vo.k=k;const h={v:vo,t:vo.t,j,id,p};held.set(key,h);
  if(rec){const sl=scSL(),late=(AC.outputLatency||0)+(AC.baseLatency||0),k=Math.max(0,Math.floor((vo.t-late-MX.t0)/sl+0.5-SC_EARLY)),s=k%scSteps(p);h.note=scWrite(p,s,j,1,d);h.note._k=k;scPaint(id)}}
 function scRelease(key){isDown.delete(key);const h=held.get(key);if(!h)return;held.delete(key);const now=AC.currentTime,v=h.v,p=h.p,sl=scSL(),
   e=v.way==='shot'?Math.max(now,v.t+v.own):v.lb?now:Math.min(now,v.t+v.own);   // (one shot: Start to End; hold: to the key coming up or End; the loops: to the key coming up)
  if(v.way!=='shot')scOff(v,now);
  if(h.note&&scTaps(p).includes(h.note)){const nx=scPlayed(p).filter(n=>n!==h.note&&n.s>h.note.s).map(n=>n.s).sort((a,b)=>a-b)[0];
   h.note.len=Math.max(1,Math.min(Math.round((e-h.t)/sl),(nx??scSteps(p))-h.note.s));if(MX.slots[h.id]===p){scChanged(h.id);scPaint(h.id)}}}
 window.addEventListener('keydown',e=>{if(st.tab!=='M'||e.metaKey||e.ctrlKey||e.altKey||e.repeat)return;const t=e.target;if(t&&(['INPUT','SELECT','TEXTAREA'].includes(t.tagName)||t.isContentEditable))return;
  const id=TR.selected,p=id&&MX.slots[id];if(!id||role(id)!=='schop'||!isSc(p))return;const j=SC_CODES.indexOf(e.code);if(j<0)return;e.preventDefault();e.stopImmediatePropagation();const v=scView(id,p);v.notes?scPress(id,v.sel,e.code,j):scPress(id,j,e.code)},true);
 window.addEventListener('keyup',e=>{if(SC_CODES.includes(e.code)&&(isDown.has(e.code)||held.has(e.code)))scRelease(e.code)},true);
 window.addEventListener('blur',()=>{for(const k of [...isDown])scRelease(k)});

 // ---------- the row
 function scWaveSvg(p,t0,span,W,H){const m=p._sm,f=m?scBpm(p)/m.bpm:1;t0=+(t0*f).toFixed(5);span=+(span*f).toFixed(5);const key=[t0,span,W,H,m&&m.on].join('|');if(m&&m.wv&&m.wv.key===key)return m.wv.svg;
  const mid=(H-12)/2,amp=mid-5;let d='';
  if(m&&m.mono){const M=m.mono,sr=m.buf.sampleRate;
   for(let x=0;x<W;x++){let a=0,b=0;const i0=Math.max(0,Math.floor((t0+span*x/W)*sr)),i1=Math.min(M.length,Math.max(i0+1,Math.floor((t0+span*(x+1)/W)*sr))),stp=Math.max(1,Math.floor((i1-i0)/48));
    for(let i=i0;i<i1;i+=stp){const v=M[i];if(v<a)a=v;if(v>b)b=v}a/=m.pk;b/=m.pk;const y0=mid-b*amp,y1=mid-a*amp;d+=`M${x} ${y0.toFixed(1)}v${Math.max(0.8,y1-y0).toFixed(1)}`}}
  const svg=`<svg class="scwv" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><path d="${d}"/></svg>`;if(m)m.wv={key,svg};return svg}
 function scWaveHTML(id,p){const v=scView(id,p),C=scChops(p),c=C[v.sel],lp=scLoops(p),k0=scBrace(p,v),E8=scE8(p),t1=v.t0+v.span,x=t=>(100*(t-v.t0)/v.span).toFixed(3)+'%',w=d=>(100*d/v.span).toFixed(3)+'%';
  let grid='';for(let b=Math.max(0,Math.ceil(v.t0/(8*E8)-1e-6));b<16&&b*8*E8<t1;b++)grid+=`<i class="scbn" style="left:${x(b*8*E8)}">${b+1}</i>`;
  if(v.span<=32.01*E8)for(let e=Math.max(0,Math.ceil(v.t0/E8-1e-6));e<128&&e*E8<t1;e++)grid+=`<i class="scg8${e%8?'':' bar'}" style="left:${x(e*E8)}">${e%8&&v.span<=8.01*E8?`<u>${scPlace(e)}</u>`:''}</i>`;
  const regs=C.map((q,j)=>q.b<=v.t0||q.a>=t1?'':`<div class="sccp${j%2?' odd':''}${j===v.sel?' sel'+(k0==='a'?' cur':''):''}" data-sccp="${j}"${j===v.sel?' title="the chosen chop: drag it to move it whole, its loop with it. Hold Shift for a tenth of the movement"':''} style="left:${x(q.a)};width:${w(q.b-q.a)}"><i class="scst" data-scst="${j}"></i><b data-scst="${j}" title="${SC_KEYS[j]}: drag to move where this chop starts. Hold Shift for a tenth of the movement">${SC_KEYS[j]}${PITCH.tag(p,j)}</b>${PITCH.lineHTML(p,j,j===v.sel)}</div>`).join('');
  const br=k=>`<i class="scbr ${k}${k===k0?' cur':''}" data-scbr="${k}" style="left:${x(c[k])}" title="${SC_BR[k]}: drag. Hold Shift for a tenth of the movement"></i>`;
  const loop=lp?`<i class="sclp" data-sclp style="left:${x(c.ls)};width:${w(c.le-c.ls)}" title="the loop: drag to move it">${(c.le-c.ls)/v.span*950>64?`<u>${f1((c.le-c.ls)*1000)} ms</u>`:''}</i>${br('ls')}${br('le')}`:'';
  return `<div class="scwave" data-scwave title="click a chop to choose it. Drag anywhere but on the chosen one to move along the song. Hold ⌘ and scroll, or pinch, to look closer or wider">${scReady(p)?scWaveSvg(p,v.t0,v.span,960,112):`<span class="sub scwait">${p.err?'couldn’t load its song: '+esc(p.err):'loading its song…'}</span>`}<div class="scgrid">${grid}</div><div class="sccps">${regs}</div>${br('b')}${loop}<i class="scrh" data-scrh></i></div>`}
 function scNumsHTML(id,p){const v=scView(id,p),c=scChops(p)[v.sel],lp=scLoops(p),k0=scBrace(p,v);
  const pill=k=>`<span class="scnum${k===k0?' cur':''}" data-scnum="${k}" title="${SC_BR[k]}, in seconds from the top of the sixteen bars: drag sideways, a millisecond a pixel (hold ⇧ for a tenth of that) · click to type a value · ↑ ↓ step · double-click puts it back" tabindex="0" role="spinbutton" aria-label="${SC_BR[k]}" aria-valuenow="${c[k].toFixed(4)}" aria-valuetext="${c[k].toFixed(4)} s">${SC_BR[k]} <output>${c[k].toFixed(4)} s</output></span>`;
  return `<span class="scfk"><kbd>${SC_KEYS[v.sel]}</kbd>line ${scPlace(c.e)}</span>${pill('a')}${pill('b')}${lp?pill('ls')+pill('le')+TR.num(id,'scfade','Fade'):''}<span class="scsp"></span><button type="button" class="scvb" data-sczchop title="fill the view with this chop">Zoom to chop</button><button type="button" class="scvb" data-sczall title="all sixteen chops">Show all</button>`}
 // the lane is one of the pattern grids (mx-grid.js, its option schop): a click writes a note and plays it, or takes one out; picking, dragging, stretching and copying are the grid's
 const scNoteAt=(p,s)=>scPlayed(p).filter(n=>n.s<=s).pop();
 // an edit of the lane kept and shown: the lane, and the open Variations card
 const scEdited=id=>{scChanged(id);scPaint(id);cardPaint(id)};
 function scLaneClick(id,j,s,on){const p=MX.slots[id];if(!isSc(p))return;if(on){const n=scNoteAt(p,s);p.taps=scTaps(p).filter(x=>x!==n)}else scWrite(p,s,j,2);scEdited(id);if(!on&&!MX.on){if(AC.state!=='running')AC.resume();scHit(id,p,j,AC.currentTime,2*scSL())}}
 // another length: longer, what plays is said over (or what was past the end is there again); shorter, what is past the end waits
 function scSetBars(id,n){const p=MX.slots[id];if(!isSc(p)||scBars(p)===n)return;const was=scSteps(p),now=16*n;
  for(let k=was;k<now;k+=was)if(!scTaps(p).some(x=>x.s>=k&&x.s<k+was))p.taps.push(...PAT.tapsIn(p,was).map(x=>({...tapOut(x),s:x.s+k,len:Math.min(x.len,was-x.s)})));
  p.n=n;scChanged(id);draw()}
 // scrolled over a note: its strength (the picked notes', over one of them), a tenth a notch, as on the drum rack
 let turned=0;
 L.addEventListener('wheel',e=>{const c=e.target.closest('[data-sccell]');if(!c||e.ctrlKey||e.metaKey||!e.deltaY||Math.abs(e.deltaX)>Math.abs(e.deltaY))return;const [id,j,s]=c.dataset.sccell.split(':'),p=MX.slots[id];if(!isSc(p)||PAT.lanes(PAT.of(p))[+s]!==+j)return;
  e.preventDefault();turned+=e.deltaY;if(Math.abs(turned)<20)return;const by=turned<0?10:-10;turned=0;const one=scNoteAt(p,+s),N=laneSel(id).has(+s)?scPicked(id,p):[one],was=JSON.stringify(N);
  if(e.altKey)N.forEach(n=>{const c=scRule(n)||{},w=cl(0,Math.round((c.w??1)*10+by/10),10)/10;n.c={...c,w};if(!scRule(n))delete n.c});   // (with Alt: its chance, as on the drum rack)
  else N.forEach(n=>scPut(n,cl(10,Math.round((scPc(n)+by)/10)*10,100)));if(JSON.stringify(N)===was)return;scEdited(id)},{passive:false});
 // what a note's cells say
 const scTip=n=>{const d=PITCH.noteOf(n.d);return `${d?`${d>0?'+':'−'}${Math.abs(d)} semitones · `:''}${n.vel?`strength ${Math.round(n.vel/1.27)}% · `:''}${n.cond?`plays ${n.cond.ab==='fill'?'only in fills':n.cond.ab==='nofill'?'outside fills':n.cond.ab?`on loop ${n.cond.ab[0]} of ${n.cond.ab[1]}`:'on every loop'}${n.cond.w!=null?`, ${Math.round(n.cond.w*100)}% of the time`:''} · `:''}click: take this note out · drag it, or its right edge · scroll: its strength, with ⌥ its chance`};
 // its rule's mark, as in the other grids: the loops it plays on (a/b), F the fill, ¬F not the fill; its chance dims it
 const scSays=c=>c.ab==='fill'?'F':c.ab==='nofill'?'¬F':c.ab?c.ab.join('/'):'';
 function scLaneHTML(id,p){const C=scChops(p),T=PAT.of(p).hits,STEPS=scSteps(p),sel=laneSel(id),own=[];T.forEach(h=>{for(let i=0;i<h.len;i++)own[h.s+i]=h});
  return C.map((c,j)=>`<div class="sclr${Math.floor(j/4)%2?' alt':''}"><span class="scll" data-scpad="${j}" title="${SC_KEYS[j]}: play this chop"><kbd>${SC_KEYS[j]}</kbd>${scPlace(c.e)}${PITCH.tag(p,j)}</span><div class="sclc" style="--n:${STEPS}">${Array.from({length:STEPS},(_,s)=>`<i class="scc${s%16===0?' bar':s%4===0?' beat':''}${own[s]&&own[s].lane===j?` on${sel.has(s)?' sel':''}" title="${scTip(own[s])}`:''}" data-sccell="${esc(id)}:${j}:${s}"></i>`).join('')}${T.filter(n=>n.lane===j).map(n=>`<u class="scnt" style="${n.vel?`--v:${(n.vel/127).toFixed(2)};`:''}${n.cond&&n.cond.w!=null?`opacity:${(.35+.65*n.cond.w).toFixed(2)};`:''}left:${(100*n.s/STEPS).toFixed(3)}%;width:${(100*n.len/STEPS).toFixed(3)}%">${PITCH.noteTag(n.d)}${n.cond&&n.cond.ab?`<s>${scSays(n.cond)}</s>`:''}</u>`).join('')}</div></div>`).join('')+`<i class="scph" data-scph></i>`}
 const scSub=(id,p)=>scDealing(id)?'finding a song…':p._loading&&!scReady(p)?'loading its song…':p.err?'couldn’t load its song':p.song?`bars ${Math.round(p.song.bar0)+1}–${Math.round(p.song.bar0)+Math.max(1,Math.round(16*(p.song.k||1)))} · 16 chops · ${scPlayed(p).length} note${scPlayed(p).length===1?'':'s'}`:'no song: the die deals one';
 function scRow(id,p,{open,name,die,more,shut}){scLight();const v=scView(id,p),have=scHave(p),on=scLay(p),rec=MX.scRec===id,sg=p.song||{};
  const src=`<div class="trsrc" title="${esc((sg.artist||'')+' — '+(sg.title||''))}">${sg.title?esc(sg.artist||'')+' — '+esc(sg.title):'Sample Chops'}<span class="sub" data-scsub>${esc(scSub(id,p))}</span></div>`;
  const settings=`<label class="scsel">Chop <select data-sccut="${id}" aria-label="Where the chops are cut" title="where the sixteen chops are cut: at the song's chord changes, or sixteen 8th notes in a row">${[['chords','chord changes'],['eighths','8th notes']].map(([k,l])=>`<option value="${k}"${scBy(p)===k?' selected':''}>${l}</option>`).join('')}</select></label>${scBy(p)==='eighths'?`<span class="scnum" data-scbar8="${id}" title="the two bars the keys play, an 8th note a key: drag sideways">From bar <b>${cl(0,Math.trunc(num(p.bar8)||0),14)+1}</b></span>`:''}<label class="scsel">Play <select data-scway="${id}" aria-label="How a chop plays" title="hold: while the key is down, no further than End · one shot: Start to End · loop: round between the loop's braces · back and forth: backward to the loop's start and forward again">${SC_WAYS.map(([k,l])=>`<option value="${k}"${scWay(p)===k?' selected':''}>${l}</option>`).join('')}</select></label><span class="scbpm${num(p.sbpm)?' cur':''}" data-scbpm="${id}">${TR.num(id,'scbpm','BPM')}</span>`;
  const recb=`<button type="button" class="tbtn screc${rec?' on':''}" data-screc="${id}" aria-pressed="${rec}" title="Record: what you play on the keys is written into the lane, on the nearest 16th (a late hit goes to the line before it)">Record</button>`;
  const par=`<div class="scpar">${SC_ENVS.map(([k,l])=>TR.num(id,'sc'+k,l)).join('')}<span class="scsp"></span><span class="sclays" role="group" aria-label="Layers">${SC_STEMS.map(([k,l])=>have.includes(k)?`<button type="button" class="sclay" data-sclay="${k}" aria-pressed="${on.includes(k)}" title="${l}: on or off">${l}</button>`:`<span class="sclay off" title="this song has no ${l.toLowerCase()}">${l}</span>`).join('')}<span class="sclay off" title="the drums are always out">Drums</span></span><label class="scsel scnote">Lane <select data-sclen="${id}" aria-label="How long the lane is" title="how long the lane is: a longer one says its notes over, a shorter one keeps what is past its end for later. Record snaps to 16ths">${SC_LENS.map(b=>`<option value="${b}"${scBars(p)===b?' selected':''}>${b} bar${b===1?'':'s'}</option>`).join('')}</select></label>${TR.num(id,'scvel','Strength')}</div>`;
  const pads=`<div class="scpads">${PITCH.padsHTML(id,p)}</div>`;
  return `${open}<div class="trh">${name}${trSM(id,p)}<span class="trgroup trpick">${die}${trHist(id,'song','')}</span>${src}<div class="trbars">${settings}</div><span class="trgroup">${recb}</span><span class="trgroup">${trVol(id,p)}</span>${more}${shut}</div>
   <div class="scbox" data-scbox="${id}">${par}<div class="scwrow">${pads}<div class="scwbox" data-scwbox>${scWaveHTML(id,p)}</div></div><div class="scnums" data-scnums>${scNumsHTML(id,p)}</div><div class="sclane" data-sclane data-pgrid="${id}" tabindex="0" role="group" aria-label="The lane's notes">${scLaneHTML(id,p)}</div></div>${exploreHTML(id)}${TR.actions(id)}${TR.dock(id)}</div>${BLEND.cpHTML(id)}`}
 // the box's own parts drawn again in place (a drag redraws these, not the whole list)
 const scBox=id=>L.querySelector(`[data-scbox="${CSS.escape(id)}"]`);
 function scPaint(id,lane){const p=MX.slots[id],box=scBox(id);if(!isSc(p)||!box)return;const v=scView(id,p);
  box.querySelector('[data-scwbox]').innerHTML=scWaveHTML(id,p);const nums=box.querySelector('[data-scnums]'),on=document.activeElement;
  if(!nums.querySelector('input')){const at=nums.contains(on)&&(on.dataset.scnum?`[data-scnum="${on.dataset.scnum}"]`:on.dataset.v&&'[data-v]');nums.innerHTML=scNumsHTML(id,p);if(at)nums.querySelector(at)?.focus({preventScroll:true})}   // (not under a value being typed; what had the focus keeps it)
  {const el=box.querySelector('.scpads'),h=PITCH.padsHTML(id,p);if(el._h!==h){el.innerHTML=h;el._h=h}}   // (only when they changed: a pad stays under the pointer that holds it)
  if(v.notes&&v._asked!==v.sel){v._asked=v.sel;PITCH.ask(id)}PITCH.paint(id);if(lane!==false)scNumPaint(id);
  if(lane!==false)box.querySelector('[data-sclane]').innerHTML=scLaneHTML(id,p);
  const sub=box.parentElement.querySelector('[data-scsub]');if(sub)sub.textContent=scSub(id,p)}
 // the number beside the lane, for what is picked now
 const scNumPaint=id=>{const el=scBox(id)?.querySelector('.scpar');if(el)TR.refresh(el)};
 // a brace put at a time, kept to a tenth of a millisecond. Start goes anywhere between the chop before and this
 // chop's End (and stays before the chop after, so the keys keep the song's order); End anywhere after Start; the
 // loop's two stay inside them. "loop" moves both of the loop's by its end
 function scSet(id,p,k,t){const v=scView(id,p),C=scChops(p),j=v.sel,c=C[j],o=scBraces(p)[j],r=scK(p,scBpm(p)),ms=s=>Math.round(s/r*10000)/10||0,was=JSON.stringify(o),D=scDur(p);
  if(k==='a')o.a=ms(cl(j?C[j-1].a+0.03:0,t,Math.min(c.b,c.nx)-0.03)-c.g);
  else if(k==='b')o.b=ms(cl(c.a+0.03,t,D)-c.gEnd);
  else if(k==='ls')o.ls=ms(cl(c.a+0.005,t,c.le-0.01)-c.g);
  else if(k==='le'){if(o.ls==null)o.ls=ms(c.ls-c.g);o.le=ms(cl(c.ls+0.01,t,c.b)-c.g)}
  else{const Ln=c.le-c.ls,le=cl(c.a+0.005+Ln,t,c.b);o.le=ms(le-c.g);o.ls=ms(le-Ln-c.g)}
  if(JSON.stringify(o)!==was){if(drag)drag.dirty=true;scPaint(id,false)}}

 // the chosen chop moved whole by s seconds from where the drag took it (d: {c: its braces then, o: as they were kept}): its End and its loop go with it. Its Start stays between its
 // neighbors', as when it is dragged alone. Back where it was, nothing is set that wasn't
 function scMove(id,p,d,s){const v=scView(id,p),C=scChops(p),j=v.sel,B=scBraces(p),r=scK(p,scBpm(p)),ms=t=>Math.round(t/r*10000)/10||0,x=cl((j?C[j-1].a+0.03:0)-d.c.a,s,Math.min(j<15?C[j+1].a-0.03-d.c.a:Infinity,scDur(p)-d.c.b)),was=JSON.stringify(B[j]);
  B[j]=Math.abs(x)<5e-5?{...d.o}:{a:ms(d.c.a+x-d.c.g),b:ms(d.c.b+x-d.c.gEnd),ls:d.o.ls==null?null:ms(d.c.ls+x-d.c.g),le:d.o.le==null?null:ms(d.c.le+x-d.c.g)};
  if(JSON.stringify(B[j])===was)return;drag.dirty=true;scPaint(id,false);
  const now=performance.now();if(!MX.on&&now-(drag.au||0)>220){drag.au=now;scHit(id,p,j,AC.currentTime,0.8)}}   // (stopped: heard from where it is now)

 // ---------- the pointer. On the waveform: a key's tab or its line drags that chop's Start; the chosen chop's End and
 // loop braces drag, and the chosen chop itself, whole; anywhere else a sideways drag moves along the song, and a click chooses the chop under it (the chops lie edge to
 // edge: if any of them could be dragged, there would be nowhere left to move along). Shift
 // makes a drag ten times finer. The pads play
 let drag=null,last={k:'',t:0},typeT=0;
 const hold=p=>{drag.was=JSON.stringify({braces:p.braces,bar8:p.bar8||0})};   // (what a drag may change, as it was)
 const waveW=id=>{const b=scBox(id),w=b&&b.querySelector('[data-scwave]');return w?w.getBoundingClientRect().width:950};
 L.addEventListener('pointerdown',e=>{const t=e.target;if(e.button||t.closest('.trtype'))return;clearTimeout(typeT);L.querySelector('.scnum .trtype')?.blur();   // (a value being typed is kept first)
  const b8=t.closest('[data-scbar8]');if(b8){const id=b8.dataset.scbar8,p=MX.slots[id];if(isSc(p)){drag={id,bar8:cl(0,Math.trunc(num(p.bar8)||0),14),x:e.clientX};hold(p);e.preventDefault()}return}
  const box=t.closest('[data-scbox]');if(!box)return;const id=box.dataset.scbox,p=MX.slots[id];if(!isSc(p))return;const v=scView(id,p);
  const lay=t.closest('[data-sclay]');if(lay){const k=lay.dataset.sclay,on=scLay(p);if(on.includes(k)&&on.length<2)return;p.lay=on.includes(k)?on.filter(x=>x!==k):scHave(p).filter(x=>x===k||on.includes(x));scRemix(p);scChanged(id);draw();return}
  const nm=t.closest('[data-scnum]');if(nm){const k=nm.dataset.scnum,o=scBraces(p)[v.sel],twice=last.k===id+k&&performance.now()-last.t<400;last={k:'',t:0};v.brace=k;
   if(twice){if(k==='a')o.a=0;else if(k==='b')o.b=null;else o.ls=o.le=null;scChanged(id);scPaint(id)}   // (twice: Start back on its line, End on the next chop's Start, the loop the last 200 ms)
   else{drag={id,num:k,t:scChops(p)[v.sel][k],x:e.clientX,still:true};hold(p);scPaint(id,false)}scNumEl(id,k)?.focus({preventScroll:true});e.preventDefault();return}
  if(t.closest('[data-sczchop]')){const c=scChops(p)[v.sel];v.span=(c.b-c.a)/0.8;v.t0=c.a-0.1*v.span;scFit(p,v);scPaint(id,false);return}
  if(t.closest('[data-sczall]')){Object.assign(v,scAll(p));scPaint(id,false);return}
  if(t.closest('[data-scwave]')&&!t.closest('[data-scpl]')){const s=t.closest('[data-scst]'),br=t.closest('[data-scbr]'),cp=t.closest('[data-sccp]');
   if(s){v.sel=+s.dataset.scst;v.brace='a';drag={id,br:'a',t:scChops(p)[v.sel].a,x:e.clientX}}
   else if(br){v.brace=br.dataset.scbr;drag={id,br:v.brace,t:scChops(p)[v.sel][v.brace],x:e.clientX}}
   else if(t.closest('[data-sclp]'))drag={id,br:'loop',t:scChops(p)[v.sel].le,x:e.clientX};
   else if(cp&&+cp.dataset.sccp===v.sel&&scReady(p)){if(AC.state!=='running')AC.resume();if(!p._c){chain(id);apply(id)}const o=scBraces(p)[v.sel];drag={id,whole:0,moved:0,c:scChops(p)[v.sel],o:{...o},x:e.clientX}}
   else drag={id,pan:e.clientX,moved:0,cp:cp?+cp.dataset.sccp:-1};
   hold(p);   scPaint(id,false);e.preventDefault();return}
  const nk=t.closest('[data-scnkey]');if(nk){scPress(id,v.sel,'ptr',+nk.dataset.scnkey);e.preventDefault();return}
  const pad=t.closest('[data-scpad]');if(pad){scPress(id,+pad.dataset.scpad,'ptr');e.preventDefault();return}});
 // closer or wider about the pointer: the command key and scroll, or a pinch (which arrives as the control key and
 // scroll). A sideways scroll moves along the song. A plain scroll is left to the page
 L.addEventListener('wheel',e=>{const wv=e.target.closest('[data-scwave]');if(!wv)return;const id=wv.closest('[data-scbox]').dataset.scbox,p=MX.slots[id];if(!isSc(p))return;const v=scView(id,p),r=wv.getBoundingClientRect(),f=(e.clientX-r.left)/r.width;
  if(e.ctrlKey||e.metaKey){e.preventDefault();const at=v.t0+f*v.span;v.span=cl(0.02,v.span*Math.exp(e.deltaY*(e.metaKey?0.004:0.012)),scDur(p));v.t0=at-f*v.span;scFit(p,v);scPaint(id,false)}
  else if(Math.abs(e.deltaX)>Math.abs(e.deltaY)){e.preventDefault();v.t0+=e.deltaX/r.width*v.span;scFit(p,v);scPaint(id,false)}},{passive:false});
 window.addEventListener('pointermove',e=>{if(!drag)return;const id=drag.id,p=MX.slots[id];if(!isSc(p)){drag=null;return}const v=scView(id,p);
  if(drag.num){if(drag.still&&Math.abs(e.clientX-drag.x)<3)return;drag.still=false;drag.t+=(e.clientX-drag.x)*(e.shiftKey?0.0001:0.001);drag.x=e.clientX;scSet(id,p,drag.num,drag.t);const now=scChops(p)[v.sel][drag.num];if(Math.abs(now-drag.t)>0.00015)drag.t=now;   // (a millisecond a pixel; a tenth with Shift)
   if(now<v.t0||now>v.t0+v.span){v.t0=now-v.span/2;scFit(p,v);scPaint(id,false)}return}
  if(drag.br){drag.t+=(e.clientX-drag.x)/waveW(id)*v.span*(e.shiftKey?0.1:1);drag.x=e.clientX;scSet(id,p,drag.br,cl(v.t0+0.004*v.span,drag.t,v.t0+0.996*v.span));return}
  if(drag.whole!=null){const dx=e.clientX-drag.x;drag.x=e.clientX;drag.moved+=Math.abs(dx);drag.whole+=dx/waveW(id)*v.span*(e.shiftKey?0.1:1);if(drag.moved<3)return;scMove(id,p,drag,drag.whole);return}
  if(drag.pan!=null){const dx=e.clientX-drag.pan;drag.moved+=Math.abs(dx);drag.pan=e.clientX;if(drag.moved>3){v.t0-=dx/waveW(id)*v.span;scFit(p,v);scPaint(id,false)}return}
  if(drag.bar8!=null){const w=cl(0,drag.bar8+Math.round((e.clientX-drag.x)/8),14);if(w!==cl(0,Math.trunc(num(p.bar8)||0),14)){p.bar8=w;drag.dirty=true;draw()}}});
 window.addEventListener('pointerup',()=>{const d=drag;drag=null;
  if(d){const p=MX.slots[d.id];if(isSc(p)){const v=scView(d.id,p);if(d.num&&d.still){last={k:d.id+d.num,t:performance.now()};typeT=setTimeout(()=>scType(d.id,d.num),280)}   // (a moment later, so a double-click still puts it back)
   
   if(d.pan!=null&&d.moved<=3&&d.cp>=0&&d.cp!==v.sel){v.sel=d.cp;scPaint(d.id,false)}if(d.dirty)scChanged(d.id)}}
  if(isDown.has('ptr')||held.has('ptr'))scRelease('ptr')});
 // a drag the system took away, or Esc: what was there is there again, and a key held with the pointer is let go
 function giveUp(){const d=drag,p=d&&MX.slots[d.id];drag=null;if(isDown.has('ptr')||held.has('ptr'))scRelease('ptr');if(!isSc(p)||!d.dirty)return;Object.assign(p,JSON.parse(d.was));if(d.bar8!=null)draw();else scPaint(d.id,false)}
 window.addEventListener('pointercancel',giveUp);
 window.addEventListener('keydown',e=>{if(e.key==='Escape'&&drag){giveUp();e.preventDefault();e.stopImmediatePropagation()}},true);
 // Start, End and the loop's two, typed in seconds or stepped with the arrow keys: a millisecond, with Shift a tenth
 const scNumEl=(id,k)=>scBox(id)?.querySelector(`[data-scnum="${k}"]`);
 function scType(id,k){const p=MX.slots[id],el=scNumEl(id,k);if(!isSc(p)||!el||el.querySelector('input'))return;last={k:'',t:0};const v=scView(id,p),j=v.sel;
  TR.typeBox(el,scChops(p)[j][k].toFixed(4),'decimal',(text,ok)=>{const t=parseFloat(text.replace(',','.'));if(ok&&Number.isFinite(t)&&MX.slots[id]===p&&v.sel===j){scSet(id,p,k,t);scChanged(id)}})}
 L.addEventListener('keydown',e=>{const el=e.target.closest('[data-scnum]'),by={ArrowUp:1,ArrowRight:1,ArrowDown:-1,ArrowLeft:-1}[e.key];if(!el||!by||e.metaKey||e.ctrlKey||e.altKey)return;e.preventDefault();e.stopPropagation();
  const id=el.closest('[data-scbox]').dataset.scbox,p=MX.slots[id],k=el.dataset.scnum;if(!isSc(p))return;scSet(id,p,k,scChops(p)[scView(id,p).sel][k]+by*(e.shiftKey?0.0001:0.001));scChanged(id)});
 L.addEventListener('change',e=>{const t=e.target,a=t.closest&&t.closest('[data-sccut]'),b=t.closest&&t.closest('[data-scway]'),n=t.closest&&t.closest('[data-sclen]');if(n){t.blur();scSetBars(n.dataset.sclen,+t.value);return}if(!a&&!b)return;const id=(a||b).dataset[a?'sccut':'scway'],p=MX.slots[id];if(!isSc(p))return;
  if(a)p.cutby=t.value==='eighths'?'eighths':'chords';else{p.way=t.value;if(p._sc)scOff(p._sc,AC.currentTime)}t.blur();scChanged(id);draw()});
 L.addEventListener('click',e=>{const b=e.target.closest('[data-screc]');if(!b)return;const id=b.dataset.screc;if(!isSc(MX.slots[id]))return;MX.scRec=MX.scRec===id?null:id;if(MX.scRec){TR.select(id);if(!MX.on)play(true)}draw()});

 // ---------- what is sounding: the read line on the waveform, its chop, its key; the lane's play line
 // (a frame at a time while the mix plays or a chop sounds, and once more after; a box folded away is not touched)
 let lightT=0;
 const scLight=()=>{if(!lightT)lightT=requestAnimationFrame(scFrame)},scLit=()=>MX.on||MX.order.some(id=>{const v=isSc(MX.slots[id])&&MX.slots[id]._sc;return v&&AC.currentTime<v.end});
 function scFrame(){lightT=0;if(st.tab!=='M')return;if(MX.scRec&&!MX.on){MX.scRec=null;draw();return}
  const boxes=L.querySelectorAll('[data-scbox]');if(!boxes.length)return;if(scLit())scLight();const now=AC.currentTime,sl=scSL();
  boxes.forEach(box=>{if(!inSight(box))return;const id=box.dataset.scbox,p=MX.slots[id];if(!isSc(p))return;const view=scView(id,p),v=p._sc&&now>=p._sc.t&&now<p._sc.end?p._sc:null,rh=box.querySelector('[data-scrh]'),ph=box.querySelector('[data-scph]');
   const pos=v?scPos(v,now)*v.bpm/scBpm(p):-1,C=v?scChops(p):null,under=v?C.findIndex(c=>pos>=c.a&&pos<c.b):-1;
   if(rh){const inView=v&&pos>=view.t0&&pos<view.t0+view.span;rh.style.display=inView?'block':'none';if(inView)rh.style.left=(100*(pos-view.t0)/view.span).toFixed(3)+'%'}
   box.querySelectorAll('.sccp.on').forEach(el=>{if(+el.dataset.sccp!==under)el.classList.remove('on')});if(under>=0){const el=box.querySelector(`[data-sccp="${under}"]`);if(el)el.classList.add('on')}
   const lit=v&&(v.off==null||now<v.off)?v.j:-1;box.querySelectorAll('[data-scpad].on').forEach(el=>{if(+el.dataset.scpad!==lit)el.classList.remove('on')});if(lit>=0)box.querySelectorAll(`[data-scpad="${lit}"]`).forEach(el=>el.classList.add('on'));
   if(view.notes){const q=lit===view.sel?PITCH.keysFor(p,lit).indexOf(v.d):-1;box.querySelectorAll('[data-scnkey]').forEach(el=>el.classList.toggle('on',+el.dataset.scnkey===q))}
   if(ph){ph.style.display=MX.on?'block':'none';if(MX.on)ph.style.setProperty('--x',String((((now-MX.t0)/sl)%scSteps(p)+scSteps(p))%scSteps(p)/scSteps(p)))}})}

 // ---------- the die: another song, cut the same way; what you played stays (its braces begin again: they were that
 // song's)
 // One deal at a time a track: the row says it is looking until the song is picked, and the die pressed meanwhile waits
 // for that song (a second deal's was thrown away, as the first had already filled the track)
 const DEALS=new Map(),scDealing=id=>DEALS.has(id)&&DEALS.get(id).old===MX.slots[id];
 function scRoll(id,quiet,via){if(scDealing(id))return DEALS.get(id).job;const d={old:MX.slots[id]};DEALS.set(id,d);
  const done=()=>{if(DEALS.get(id)===d)DEALS.delete(id)};d.job=scDeal(id,quiet,via,done).finally(()=>{done();draw()});draw();return d.job}
 async function scDeal(id,quiet,via,done){const old=MX.slots[id],put=MX._put;if(old&&old.lock&&via!=='role')return;const rec=MX.recent[id]||(MX.recent[id]=[]);
  if(isSc(old)&&old.song&&!(MX.hist[id]||[]).length)hpush(id);
  const s=state();delete s.slots[id+'~0'];   // (its own song is not something the new one must fit)
  let r;try{r=await api('api/stems/pick',{stem:'other',slot:id,state:s,avoid:rec.filter(Number.isInteger).slice(-60),n:16,deal:via||'dice',fav:!!MX.favOnly})}catch(e){toast('Studio: '+e.message);return}
  if(put!==MX._put||MX.slots[id]!==old||role(id)!=='schop'||!MX.order.includes(id))return;   // (changed, made another kind or taken out meanwhile)
  if(!r||!r.part){if(!quiet)toast(r&&r.favs!=null?'none of your favorites has sixteen bars that fit this tempo':'no song has sixteen bars that fit this tempo: try another tempo, or prepare more songs');return r&&r.favs!=null?'fav':undefined}
  const q=r.part;rec.push(q.track);if(rec.length>80)rec.splice(0,rec.length-80);try{localStorage.setItem('dcStemsRecent',JSON.stringify(MX.recent))}catch(e){}
  if(isSc(old))scNote(id,old);   // (as you left it: an undo since its last change too)
  stopSrc(id);
  const keep=isSc(old)?{...tkKept(old),lay:old.lay,cutby:scBy(old),bar8:old.bar8||0,way:scWay(old),xfade:scFade(old),adsr:scEnv(old),sbpm:num(old.sbpm)?scBpm(old):null,...(old.pm==='tape'?{pm:'tape'}:{}),...scVar(old),taps:scTaps(old).map(tapOut)}
   :{...(old?tkKept(old):{db:-2}),lay:SC_STEMS.map(x=>x[0]),cutby:'chords',bar8:0,way:'hold',xfade:SC_XFADE,adsr:{...SC_ADSR},gh:1,taps:[]};   // (gh: a new one follows the Master Groove as the other instruments do, where the mix has hits follow it)
  MX.slots[id]=Object.assign(keep,{stem:'schop',song:{track:q.track,bar0:q.bar0,k:q.k||1,semis:q.semis||0,artist:q.artist||'',title:q.title||''},lines:[],braces:{chords:[],eighths:[]},brbpm:isSc(old)?scBpm(old):MX.bpm,n:isSc(old)?scBars(old):2,since:performance.now(),_next:null,_loading:true});if(MX._added===id){MX._added=null;TR.select(id)}   // (one just added is the chosen track)
  done();hpush(id);draw();await sync()}   // (its name at once; its audio as it comes)
 return {lane:{click:scLaneClick,picked:scNumPaint,done:scEdited,keep:scChanged,pass:scPassOf,heard:scHeard,rule:scRule,known:scKnown},PITCH,isSc,scAhead,scBpm,scChanged,scChops,scDealing,scLines,scLoopBuf,scOut,scPlays,scReady,scRoll,scRow,scRun,scSongKey,scStop,scSync,scTimes,scView};
};
