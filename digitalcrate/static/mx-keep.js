// DigitalCrate: Keep the last bars. While the Mashup or its play strip plays, the last minute and a bit of what is heard is held in
// memory; the button in the top bar (static/shell-playing.js) offers its last 2, 4, 8 or 16 bars, cut on the mix's bar lines, to hear and
// to keep as a sample. A part of the Mashup in a file of its own: studio.js calls MASHUP.keep(hooks) with what it needs by name.
//
// The sound is taken at the very end of the mixer (MX.outlet: after Glue and Master, so what is kept is what was heard) by an audio
// worklet, which only hands on blocks of 0.2 s; the ring they go into is the page's. Nothing is copied in the audio thread but the block
// itself, and its buffers come back to be used again.
(window.MASHUP=window.MASHUP||{}).keep=function({MX,AC,BL,barLenM,apply,api,esc,toast,parentOf,addRow,put,go,back,here}){
 const SECS=80,BLOCK=8192,LENS=[2,4,8,16],EDGE=.002;   // (sixteen bars down to 48 bpm)
 const TAP=`registerProcessor('dc-tap',class extends AudioWorkletProcessor{
  constructor(){super();this.on=false;this.b=null;this.n=0;this.free=[];this.port.onmessage=e=>{const d=e.data;if(d.on!=null){this.on=d.on;this.b=null}else if(this.free.length<6)this.free.push(d.b)}}
  process(ins){if(!this.on)return true;if(!this.b){this.b=this.free.pop()||new Float32Array(${2*BLOCK});this.at=currentFrame;this.n=0}
   const b=this.b,n=this.n,x=ins[0],L=x[0];if(L){b.set(L,n);b.set(x[1]||L,${BLOCK}+n)}else{b.fill(0,n,n+128);b.fill(0,${BLOCK}+n,${BLOCK}+n+128)}
   if((this.n+=128)===${BLOCK}){this.port.postMessage({at:this.at,b},[b.buffer]);this.b=null}return true}})`;
 // the ring. wrote: samples written so far. run: blocks that followed each other without a gap {at: the first's frame in the context's
 // time, w: where it went}. head: the frame after the last block
 const R={node:null,len:0,ch:null,wrote:0,run:null,head:0,off:0};
 // stretches: bars on one grid without a break {run, t0, bar, from, to (null: it goes on), key, bpm, name}; cur sounds now, past the last few
 let cur=null,past=[],quiet=false,making=null;
 const sr=()=>AC.sampleRate,clock=()=>{const pb=BL.pb;return quiet?null:MX.on?{t0:MX.t0,bar:barLenM()}:pb&&pb.playing?{t0:pb.t0,bar:barLenM()}:null};
 // what the compressors look ahead (the drums' Glue, or the delay that keeps the rest beside it; Master's two): a sound comes out that much after its beat
 const lag=()=>{const c=Math.floor(.006*sr())/sr(),m=MX.mast;return c+(m&&m.on&&m.chain&&m.routed===m.chain.in?2*c:0)};
 // the whole bars of a stretch that can be had: {a, e: from line a to line e, n}, sixteen at most
 function bars(s){if(!s||s.run.at==null)return {n:0};const r=s.run,oldest=Math.max(r.at,r.at+R.wrote-R.len-r.w)/sr()-s.lag,newest=(r===R.run?R.head:r.end)/sr()-s.lag;
  const e=Math.floor((Math.min(s.to??AC.currentTime-(AC.outputLatency||0),newest)-s.t0)/s.bar+1e-6),a=Math.max(e-16,Math.ceil((Math.max(s.from,oldest)-s.t0)/s.bar-1e-6));return {a,e,n:Math.max(0,e-a)}}
 const best=()=>[cur,...past].find(s=>bars(s).n>=2)||null;
 const close=t=>{if(!cur)return;cur.to=t;past=[cur,...past].slice(0,4);cur=null};
 // told of each start, stop and change of the mix, and asked with each block (a change nobody told of ends the stretch there)
 function mark(){const c=clock();
  if(cur){const off=c?((c.t0-cur.t0)/cur.bar%1+1)%1*cur.bar:0;if(!c||Math.abs(c.bar-cur.bar)>1e-6||Math.min(off,cur.bar-off)>.002||cur.lag!==lag())close(AC.currentTime)}
  if(c){begin();if(!cur&&R.run)cur={run:R.run,t0:c.t0,bar:c.bar,from:Math.max(c.t0,AC.currentTime),to:null,lag:lag()};
   if(cur){cur.key=MX.key||(MX.info&&MX.info.key)||'';cur.bpm=MX.bpm;cur.name=(MX.name||'').trim()}}
  else if(R.run&&!R.off)R.off=setTimeout(()=>{R.off=0;if(clock())return;R.node.port.postMessage({on:false});R.run.end=R.head;R.run=null},400)}   // (the last blocks come in first)
 async function make(){const u=URL.createObjectURL(new Blob([TAP],{type:'text/javascript'}));try{await AC.audioWorklet.addModule(u)}finally{URL.revokeObjectURL(u)}
  BL.out(MX,AC);R.len=Math.round(SECS*sr());R.ch=[new Float32Array(R.len),new Float32Array(R.len)];
  R.node=new AudioWorkletNode(AC,'dc-tap',{outputChannelCount:[1],channelCount:2,channelCountMode:'explicit'});MX.outlet.connect(R.node).connect(AC.destination);   // (its own output is silence: connected so that it runs)
  R.node.port.onmessage=e=>take(e.data)}
 function begin(){clearTimeout(R.off);R.off=0;if(R.run||making||R.none)return;
  if(R.node){R.run={at:null};R.node.port.postMessage({on:true});return}
  making=make().catch(e=>{R.none=true;console.warn('Keep the last bars: '+e.message)}).then(()=>{making=null;if(!R.none)mark()})}
 function take({at,b}){const n=BLOCK;let r=R.run;
  if(r){if(r.at!=null&&at!==R.head){r.end=R.head;close(R.head/sr());r=R.run={at:null}}   // (a gap: what comes now is a stretch of its own)
   if(r.at==null){r.at=at;r.w=R.wrote}
   const p=R.wrote%R.len,k=Math.min(n,R.len-p);R.ch.forEach((x,c)=>{x.set(b.subarray(c*n,c*n+k),p);if(k<n)x.set(b.subarray(c*n+k,c*n+n),0)});R.wrote+=n;R.head=at+n}
  R.node.port.postMessage({b},[b.buffer]);if(r)mark()}
 // the last bars as they are now, a copy: the mix goes on and writes over them. null: fewer than two
 function hold(){const s=best(),b=bars(s);if(b.n<2)return null;
  const len=Math.round(b.n*s.bar*sr()),f=Math.round((s.t0+b.a*s.bar+s.lag)*sr())-s.run.at+s.run.w,p=(f%R.len+R.len)%R.len,k=Math.min(len,R.len-p);
  return {ch:R.ch.map(x=>{const y=new Float32Array(len);y.set(x.subarray(p,p+k));if(k<len)y.set(x.subarray(0,len-k),k);return y}),n:b.n,bar:s.bar,key:s.key,bpm:s.bpm,name:s.name}}
 // its last n bars, to the sample, the two ends eased over 2 ms
 function cut(h,n){const len=Math.round(n*h.bar*sr()),o=AC.createBuffer(2,len,sr()),k=Math.round(EDGE*sr());
  h.ch.forEach((x,c)=>{const y=o.getChannelData(c);y.set(x.subarray(x.length-len));for(let i=0;i<k;i++){y[i]*=i/k;y[len-1-i]*=i/k}});return o}

 // ---- hearing one: round and round, the mix silent meanwhile (it goes on underneath; what isn't heard isn't held)
 let P=null;
 function hush(on){quiet=on;const g=MX.hush.gain,t=AC.currentTime;g.cancelScheduledValues(t);g.setTargetAtTime(on?0:1,t,.008);mark()}
 function hear(h,n){stop(true);AC.resume();hush(true);const src=AC.createBufferSource(),g=AC.createGain(),at=AC.currentTime+.04;src.buffer=cut(h,n);src.loop=true;src.connect(g).connect(AC.destination);src.start(at);P={src,g,at,n}}
 function stop(again){if(!P)return;const p=P,t=AC.currentTime;P=null;p.g.gain.setTargetAtTime(0,t,.008);p.src.stop(t+.06);if(!again)hush(false)}
 // ---- keeping one: a sample in the library, by the way a sketch's bounce goes (api/bounce). later: at once, without loading the sound model
 // beside a mix that plays, which it could make crackle; what that has to say of it follows in a silence (digitalcrate/later.py)
 async function save(h,n,name){const from=parentOf();if(!from)throw Error('none of the mix’s songs has a sample in your library');
  const r=await api('api/bounce',{later:true,parent:from.path,wav:await window.CRATE.wavB64(cut(h,n)),kind:'loop',bpm:h.bpm,bars:n,key:from.keyed&&h.key||null,prefix:'Mix',name,tag:'from a mix',category:from.category,ops:{mix:h.name,songs:from.songs}});
  return {i:addRow(from.i,r.row),row:r.row,track:from.track,n,name,peak:h.ch.reduce((m,x)=>{for(let i=x.length-Math.round(n*h.bar*sr());i<x.length;i++)m=Math.max(m,Math.abs(x[i]));return m},0)}}
 // back into the mix: a track of its own, as loud as it was heard (a bounce is brought up to the library's level) and soloed, as its parts still
 // play. A solo is no part of an undo step, so what was soloed before is remembered here: with the track gone (undone), it is again
 const ALONE=[];   // {id: the track, was: the soloed ones before it, there: is it in the mix now, mix: which mix that is}
 const solo=ids=>MX.order.forEach(id=>{if(MX.slots[id])MX.slots[id].solo=ids.includes(id)});
 const toMix=async k=>{const was=MX.order.filter(id=>MX.slots[id]?.solo),had=new Set(MX.order);solo([]);
  const done=put({role:'other',name:k.name,part:{stem:'other',track:k.track,bar0:0,n:k.n,k:1,bounce:k.row.path,artist:'From a mix',title:k.name,solo:true,db:Math.round(Math.max(-24,Math.min(6,20*Math.log10(Math.max(k.peak,1e-3)/.891/.9)))*10)/10}},true);
  const id=MX.order.find(x=>!had.has(x));if(id)ALONE.push({id,was,there:true,mix:MX._mix});else solo(was);   // (none: the mixer is full)
  await done;if(id)toast('Added on a new track, soloed so you hear it alone. Press its S to hear the other tracks again, or undo to take it out')};
 function undone(){for(const a of ALONE){if(a.mix!==MX._mix)continue;const there=MX.order.includes(a.id)&&!!MX.slots[a.id];if(there===a.there)continue;a.there=there;solo(there?[a.id]:a.was);MX.order.forEach(id=>apply(id))}}

 // ---- the panel under the button
 let el=null,H=null,N=4,K=null,raf=0;const $=s=>el.querySelector(s);
 const called=()=>`${H.name||'Untitled mix'}, ${N} bars`;
 function shut(){if(!el)return;stop();cancelAnimationFrame(raf);el.remove();el=H=K=null;btn&&(btn.setAttribute('aria-expanded','false'),btn.focus())}
 let btn=null;
 function panel(b){if(el){shut();return}btn=b;H=hold();if(!H)return;const L=LENS.filter(n=>n<=H.n);N=L.includes(N)?N:L[L.length-1];K=null;
  el=document.createElement('div');el.className='sh-keep';el.setAttribute('role','dialog');el.setAttribute('aria-label','Keep the last bars');
  el.innerHTML=`<canvas aria-hidden="true"></canvas><div class="kpl"><button type="button" class="kph" data-kp="hear"></button><div class="sh-well" role="group" aria-label="How many bars">${LENS.map(n=>`<button type="button" data-kpn="${n}" ${n<=H.n?'':'disabled title="not that much has played yet"'}>${n}</button>`).join('')}</div><span class="sh-m">bars · ${Math.round(H.bpm*10)/10} bpm${H.key?` · ${esc(H.key)}`:''}</span></div>
   <div class="kpl"><input type="text" maxlength="80" aria-label="Name of the sample" spellcheck="false" autocomplete="off"><button type="button" class="pill" data-kp="keep">Keep</button></div><p class="kps" role="status"></p>`;
  document.body.append(el);const r=b.getBoundingClientRect();el.style.top=r.bottom+8+'px';el.style.right=Math.max(8,innerWidth-r.right)+'px';b.setAttribute('aria-expanded','true');
  $('input').value=called();paint();$('[data-kp=hear]').focus()}
 function paint(){if(!el)return;const h=$('[data-kp=hear]');h.textContent=P?'Stop':'Hear it';h.classList.toggle('on',!!P);el.querySelectorAll('[data-kpn]').forEach(x=>{const on=+x.dataset.kpn===N;x.classList.toggle('sh-on',on);x.setAttribute('aria-pressed',on)});draw()}
 function draw(){const c=$('canvas'),w=c.clientWidth,hh=c.clientHeight,d=devicePixelRatio||1,g=c.getContext('2d'),css=getComputedStyle(el);if(c.width!==Math.round(w*d)){c.width=Math.round(w*d);c.height=Math.round(hh*d)}
  g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,hh);if(!H.pk||H.pk.length!==w){const len=H.ch[0].length;H.pk=Float32Array.from({length:w},(_,x)=>{let m=0;for(let i=Math.floor(x*len/w),e=Math.floor((x+1)*len/w);i<e;i+=8)m=Math.max(m,Math.abs(H.ch[0][i]),Math.abs(H.ch[1][i]));return m})}
  const top=Math.max(.05,...H.pk),x0=w*(1-N/H.n);g.fillStyle=css.getPropertyValue('--kp-on');g.globalAlpha=.14;g.fillRect(x0,0,w-x0,hh);g.globalAlpha=1;
  for(let x=0;x<w;x++){const y=Math.max(1,H.pk[x]/top*(hh-10));g.fillStyle=css.getPropertyValue(x>=x0?'--kp-on':'--kp-off');g.fillRect(x,(hh-y)/2,1,y)}
  g.fillStyle=css.getPropertyValue('--kp-line');for(let k=1;k<H.n;k++)g.fillRect(Math.round(w*k/H.n),0,1,hh);
  if(P){const u=Math.max(0,AC.currentTime-(AC.outputLatency||0)-P.at)%P.src.buffer.duration/P.src.buffer.duration;g.fillStyle=css.getPropertyValue('--kp-now');g.fillRect(Math.round(x0+u*(w-x0)),0,2,hh);cancelAnimationFrame(raf);raf=requestAnimationFrame(()=>el&&draw())}}
 const act={hear:()=>{if(P)stop();else hear(H,N);paint()},
  keep:async()=>{const b=$('[data-kp=keep]'),s=$('.kps'),name=$('input').value.trim()||called();b.disabled=true;s.textContent='Keeping it…';const me=el;
   try{K=await save(H,N,name);if(el!==me)return;s.innerHTML=`<span>“${esc(K.name)}” is in your library.</span><span class="kpb"><button type="button" data-kp="open">Show it in the Library</button><button type="button" data-kp="mix">Add it to the mix</button></span><span>Your mix hasn’t changed. If you add it, you get a new track, soloed; undo takes it out again.</span>`}
   catch(e){if(el===me){s.textContent='Not kept: '+e.message}else toast('Not kept: '+e.message)}finally{b.disabled=false}},
  mix:()=>{const k=K;shut();toMix(k)},open:()=>{const k=K;shut();go(k.i);way(k)}};
 // in the Library, a line with the way back, for as long as you are there
 function way(k){document.getElementById('shkway')?.remove();const w=document.createElement('div');w.id='shkway';w.className='sh-keep sh-kway';w.setAttribute('role','status');w.innerHTML=`<span>Here is “${esc(k.name)}”. What was playing goes on.</span><button type="button">Back to the mix</button>`;
  document.body.append(w);const gone=setInterval(()=>{if(here()!=='S'){clearInterval(gone);w.remove()}},300);w.querySelector('button').onclick=()=>{clearInterval(gone);w.remove();back()}}
 document.addEventListener('click',e=>{if(!el||!e.target.closest)return;if(!el.contains(e.target)){if(!e.target.closest('#shkeep'))shut();return}
  const n=e.target.closest('[data-kpn]'),a=e.target.closest('[data-kp]');if(a)act[a.dataset.kp]();
  else if(n){const was=$('input').value===called();N=+n.dataset.kpn;if(was)$('input').value=called();$('.kps').textContent='';if(P)hear(H,N);paint()}});
 document.addEventListener('keydown',e=>{if(!el)return;if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();shut()}else if(e.key==='Enter'&&e.target===$('input')){e.preventDefault();act.keep()}},true);
 BL.mark=mark;
 return {undone,panel,shut,hold,cut,hear,stop,save,toMix,ready:()=>best()?bars(best()).n:0,live:()=>!!clock(),bars:()=>[cur,...past].filter(Boolean).map(bars),R};
};
