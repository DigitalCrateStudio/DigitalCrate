// A transition mixed on the page while its controls are moved, so that each move is heard at once, in place of the file that plays. The file goes
// on beside it without a sound: it is the clock, and everything that asks where the music is asks it. Both songs come from the server a second and
// a half at a time, some way ahead; the browser's own filters and gains do to them what the server does (desk.py: _by_hand, law, _on, _chain, mix;
// preview.py: _echo), so what is heard is what the file will be: tests/test_mixtape_live.py holds the two against each other.
//
//   mixDesk(ctx, r)       r: /live's answer {how, names, gain} with its curves. The mixer of one transition on an audio context
//     run(at, t, to)      plays from second t of it at the context's second `at`; to: up to which second of it all is set at once (else as it plays: more())
//     sound(i, data)      a stretch of the sound: LEN samples a channel from i*LEN on, 16 bits, a channel after the other
//     deck(d), hold(c, v) what is moved, as it is saved; one that is in the hand (v null: let go)
//     own(c, u), where(c) where a control goes by itself, at a share of the transition; where it stands now, whoever moves it (null: this one has no such control)
//   mixLive(call)         call(path, body): the server
//     open(sig, body)     has a transition ready to be moved; sig: what it is made of, but for what was moved
//     start(audio, deck)  sounds in its place from here on; quiet(): no more
//     on (whose place it has taken: that audio), sig, how
(function(){
const SH=window.SHELL||(window.SHELL={});
const LEN=65536,STEP=256,AHEAD=6,FAR=1.2,NEAR=.12;   // LEN: samples of a stretch; STEP: of a value; AHEAD: seconds of sound here before they are due; FAR, NEAR: seconds the values are set ahead, NEAR while one is in the hand
const PARTS=['voice','music','bass','drums'],QDB=-3.0103,TOP=.89;
const in01=x=>x<0?0:x>1?1:x,fader=c=>c==='x'||PARTS.includes(c)||c==='echo',ofOld=c=>c[0]==='a';
const law=x=>{const a=Math.min(1,2*(1-x)),b=Math.min(1,2*x),e=Math.max(1,Math.hypot(a,b));return [a/e,b/e]},stands=(o,n)=>in01(.5+(n-o)/2);
function byHand(v,m,u,n,c,D){if(m==null)return v;const ease=Math.min(D.ease/n,.125),last=Math.min(D.last/n,.0625);let w=1;
 if(typeof m.at==='number'){if(fader(c)||ofOld(c))w=Math.min(w,in01(u/ease));if(c!=='echo'&&!ofOld(c))w=Math.min(w,in01((1-u)/ease));return in01(v*(1-w)+m.at*w)}
 const N=m.length;w=u<m[0][0]?0:in01(1-(u-m[N-1][0])/ease);if(c!=='echo'&&!ofOld(c))w=Math.min(w,in01((1-u)/last));return in01(v*(1-w)+along(m,u)*w)}
// the value at u of points [[u, value], ...]
function along(m,u){let a=0,b=m.length-1;if(u<=m[0][0])return m[0][1];if(u>=m[b][0])return m[b][1];while(b-a>1){const k=a+b>>1;if(m[k][0]<=u)a=k;else b=k}const p=m[a],q=m[b];return q[0]>p[0]?p[1]+(q[1]-p[1])*(u-p[0])/(q[0]-p[0]):q[1]}

SH.mixDesk=function(ctx,{how,names,curves,gain}){
 const h=how,D=h.desk,sr=h.sr,rows=curves.length/names.length,C=Object.fromEntries(names.map((x,i)=>[x,curves.subarray(i*rows,(i+1)*rows)])),[s,e]=h.span,secs=h.n/sr;
 let deck={},held={},G=null,at0=0,t0=0;
 const val=(c,t)=>{const x=Math.max(0,Math.min(rows-1,t*sr/h.step)),i=Math.floor(x),y=C[c];return i>=rows-1?y[rows-1]:y[i]+(y[i+1]-y[i])*(x-i)};
 const stand=(c,v,t)=>byHand(v,held[c]!=null?[[0,held[c]],[1,held[c]]]:deck[c],in01((t-s)/Math.max(e-s,1e-3)),h.bars,c,D);
 const pair=(o,n,c,t)=>{if(held[c]==null&&deck[c]==null)return [o,n];const w=stands(o,n),x=stand(c,w,t),r=Math.max(0,1-4*Math.abs(x-w)),a=law(x),b=law(w);return [in01(a[0]+(o-b[0])*r),in01(a[1]+(n-b[1])*r)]};
 const own=(c,rest,t)=>!h.echo&&(ofOld(c)?t<s:t>=e)?rest:stand(c,val(c,t),t);
 // where it goes by itself at u, a share of the transition
 const alone=(c,u)=>{const t=s+u*(e-s);return h.taken?stands(val(c+'a',t),val(c+'b',t)):c==='x'?stands(val('a',t),val('b',t)):val(c,t)};
 const FLAT={},idle=(c,rest)=>held[c]==null&&deck[c]==null&&(FLAT[c]??=C[c].every(y=>y===rest));   // (a filter that does nothing all along is as good as not there: at 0 Hz, or as high as it goes)
 // every gain and filter that moves: {p: its param, c: the control it goes by, f(t): where it is at second t, last}
 function build(){const N=[],out=ctx.createGain(),shape=ctx.createWaveShaper(),param=(p,c,f)=>N.push({p,c,f}),node=(type,hz,q)=>{const f=ctx.createBiquadFilter();f.type=type;f.frequency.value=hz;if(q!=null)f.Q.value=q;return f},gainOf=(c,f)=>{const g=ctx.createGain();g.gain.value=0;param(g.gain,c,f);return g};
  {const n=4097,y=new Float32Array(n);for(let i=0;i<n;i++){const x=(i/(n-1)*2-1)*4,a=Math.abs(x);y[i]=Math.sign(x)*(a<=TOP?a:TOP+(1-TOP)*Math.tanh((a-TOP)/(1-TOP)))}shape.curve=y;const g=ctx.createGain();g.gain.value=.25;out.connect(g).connect(shape).connect(ctx.destination)}   // (as it is up to TOP, and rounded off above it: two loud songs can go over)
  const loud=ctx.createGain();loud.gain.value=Math.pow(10,gain/20);loud.connect(out);const to=[];
  if(h.taken){PARTS.forEach((c,i)=>{const p=t=>pair(val(c+'a',t),val(c+'b',t),c,t);[0,1].forEach(q=>{const g=gainOf(c,t=>p(t)[q]);g.connect(loud);to[q*4+i]=g})});if(h.ch>16)to[8]=loud}
  else{const x=h.controls.includes('x'),p=t=>x?pair(val('a',t),val('b',t),'x',t):[val('a',t),val('b',t)];
   [0,1].forEach(q=>{const side='ab'[q],chain=[],has=c=>h.controls.includes(side+c);
    if(has('l')&&!h.echo)for(let i=0;i<2;i++){const c=side+'l',f=node('highpass',0,QDB);param(f.frequency,c,t=>idle(c,1)?0:h.cut[0]*Math.pow(h.cut[1]/h.cut[0],1-own(c,1,t)));chain.push(f)}
    if(has('l')&&h.echo){const f=node('lowshelf',h.cut[1]);param(f.gain,side+'l',t=>-D.kill*(1-own(side+'l',1,t)));chain.push(f)}
    [['m','peaking',h.bell[0],h.bell[1]],['h','highshelf',h.shelf]].forEach(([c,kind,hz,Q])=>{if(!has(c))return;const f=node(kind,hz,Q);param(f.gain,side+c,t=>-D.kill*(1-own(side+c,1,t)));chain.push(f)});
    [['hp','highpass',v=>20*Math.pow(1000,v)],['lp','lowpass',v=>20000*Math.pow(1000,-v)]].forEach(([c,kind,hz])=>{if(has(c))for(let i=0;i<h.stages;i++){const off=kind==='highpass'?0:sr/2,f=node(kind,off,QDB);param(f.frequency,side+c,t=>{const v=t<s||t>=e?0:own(side+c,0,t);return v>.001?hz(v):off});chain.push(f)}});
    const g=gainOf(x?'x':'',t=>p(t)[q]),first=ctx.createGain();chain.reduce((a,b)=>(a.connect(b),b),first).connect(g).connect(loud);to[q]=first;
    // (what goes round comes back a block of the browser's later than it is told to)
    if(h.echo&&!q){const E=h.echo,send=gainOf('echo',t=>t>s&&t<e?2*stand('echo',val('echo',t),t)*E.wet:0),dull=node('lowpass',E.dull,E.q),late=ctx.createDelay(4),round=ctx.createDelay(4),again=ctx.createGain();late.delayTime.value=E.apart/sr;round.delayTime.value=(E.apart-128)/sr;again.gain.value=E.feedback;first.connect(send).connect(dull).connect(late).connect(loud);dull.connect(round).connect(again).connect(dull)}})}
  return {N,out,to,on:[]}}
 // sets the values from second a of the transition to second b
 function values(a,b,only){if(!G)return;const d=STEP/sr;for(const n of G.N){if(only&&!only.includes(n.c))continue;for(let k=Math.ceil(a/d-1e-6);k*d<=b;k++)n.p.linearRampToValueAtTime(n.f(k*d),at0+k*d-t0)}if(!only)G.till=b}
 const clip=()=>t0+ctx.currentTime-at0;
 return {how:h,secs,clip,
  run(at,t,to){this.quiet();G=build();at0=at;t0=t;G.N.forEach(n=>n.p.setValueAtTime(n.f(t),at));if(to==null){G.out.gain.setValueAtTime(0,at);G.out.gain.linearRampToValueAtTime(1,at+.025)}values(t,to??t+FAR)},
  sound(i,data){if(!G)return;const m=data.length/h.ch,from=i*LEN/sr,late=Math.max(0,clip()+.002-from,t0-from);if(late>=m/sr)return;for(let c=0;c<h.ch;c+=2){const b=ctx.createBuffer(2,m,sr);for(const x of [0,1]){const y=b.getChannelData(x),o=(c+x)*m;for(let j=0;j<m;j++)y[j]=data[o+j]/16384}const n=ctx.createBufferSource();n.buffer=b;n.connect(G.to[c/2]);n.start(at0+from+late-t0,late);G.on.push(n);n.onended=()=>{n.disconnect();if(G)G.on=G.on.filter(x=>x!==n)}}},
  more(){if(!G)return;const t=clip(),b=Math.min(secs,t+(Object.keys(held).length?NEAR:FAR));if(b>G.till+.02)values(Math.max(G.till+1e-4,t+.004),b)},
  // the values set ahead are taken back from here on, and set anew: the move is there within a hundredth of a second
  moved(cs){if(!G)return;const t=Math.max(clip()+.006,t0),near=Object.keys(held).length>0;G.N.forEach(n=>{if(cs.includes(n.c))n.p.cancelScheduledValues(at0+t-t0)});const b=near?Math.min(secs,t+NEAR):Math.max(G.till,t+NEAR);values(t+.003,b,cs);if(near&&G.till>b){G.N.forEach(n=>{if(!cs.includes(n.c))n.p.cancelScheduledValues(at0+b-t0+1e-4)});G.till=b}},
  deck(d){const cs=[...new Set([...Object.keys(deck),...Object.keys(d||{})])].filter(c=>JSON.stringify(deck[c])!==JSON.stringify((d||{})[c]));deck={...d};if(cs.length)this.moved(cs)},
  hold(c,v){if(v==null)delete held[c];else held[c]=v;this.moved([c])},
  quiet(){const g=G;G=null;if(!g)return;const t=ctx.currentTime;g.out.gain.cancelScheduledValues(t);g.out.gain.setValueAtTime(g.out.gain.value,t);g.out.gain.linearRampToValueAtTime(0,t+.03);setTimeout(()=>{g.on.forEach(n=>{n.onended=null;try{n.stop()}catch(e){}n.disconnect()});g.out.disconnect()},80)},
  own:alone,where:c=>{if(!C[c]&&!C[c+'a']&&c!=='x')return null;const u=in01((clip()-s)/Math.max(e-s,1e-3));return stand(c,alone(c,u),s+u*(e-s))},
  get running(){return !!G}}};

SH.mixLive=function(call){
 let AC=null,L=null,turn=0,restT=0;const wait=ms=>new Promise(r=>setTimeout(r,ms)),wake=()=>{clearTimeout(restT);if(!AC)AC=new AudioContext({sampleRate:44100,latencyHint:typeof AUDIO_LOW!=='undefined'&&AUDIO_LOW?'interactive':'playback'});if(AC.state!=='running')AC.resume()};
 const get=async q=>{const r=await fetch('api/mixtape/live?'+q);if(!r.ok)throw new Error('The server did not answer.');return r.arrayBuffer()};
 function open(sig,body){wake();if(L&&L.sig===sig&&!L.bad)return L.ready;shut();const me=L={sig,here:new Map(),el:null,how:null};
  me.ready=(async()=>{const r=await call('live',body),curves=new Float32Array(await get(`id=${r.id}&curves=1`));if(L!==me)throw new Error('');me.id=r.id;me.how=r.how;me.desk=SH.mixDesk(AC,{...r,curves});return r.how})();me.ready.catch(()=>{me.bad=true});return me.ready}
 // the stretches from second t on -> once the first two are here
 function feed(me,t){const a=Math.max(0,Math.floor(t*44100/LEN)),b=Math.min(Math.ceil(me.how.n/LEN)-1,Math.floor((t+AHEAD)*44100/LEN)),run=me.run,first=[];me.here.forEach((_,i)=>{if(i<a||i>b)me.here.delete(i)});
  for(let i=a;i<=b;i++){let x=me.here.get(i);if(!x){x={got:get(`id=${me.id}&from=${i*LEN}&n=${LEN}`).then(d=>new Int16Array(d)),run:0};me.here.set(i,x);x.got.catch(()=>{if(me.here.get(i)===x)me.here.delete(i)})}
   if(i<a+2)first.push(x.got);if(run&&x.run!==run){x.run=run;x.got.then(d=>{if(L===me&&me.run===run)me.desk.sound(i,d)}).catch(()=>{})}}return Promise.all(first)}
 // the second of its clock that is heard now: what an audio element plays and what the page plays both come out a little after they are made
 function heard(){const s=AC.getOutputTimestamp?AC.getOutputTimestamp():null;return s&&s.contextTime>0?Math.min(AC.currentTime,s.contextTime+(performance.now()-s.performanceTime)/1000):AC.currentTime-(AC.outputLatency||AC.baseLatency||0)}
 async function start(el,deck){const me=L,n=++turn,ok=()=>L===me&&n===turn&&!el.paused;if(!me||!el)return false;try{await me.ready;if(AC.state!=='running')await Promise.race([AC.resume(),wait(1000)]);await feed(me,el.currentTime)}catch(e){return false}if(!ok())return false;
  if(deck!==undefined)me.desk.deck(deck);if(me.el!==el){letGo(me);me.el=el;me.jump=()=>{if(me.el===el)start(el)};el.addEventListener('seeking',me.jump);me.timer=setInterval(()=>{me.desk.more();feed(me,me.desk.clip())},60)}
  const at=AC.currentTime+.05,was=heard(),t=Math.max(0,el.currentTime+at-was);me.run=(me.run||0)+1;me.desk.run(at,t);feed(me,t);
  [.7,.35,0].forEach((v,i)=>setTimeout(()=>{if(me.el===el)el.volume=v},(at-was)*1000+8*i));return true}
 function letGo(me){if(!me.el)return;clearInterval(me.timer);me.el.removeEventListener('seeking',me.jump);me.el.volume=1;me.el=null}   // (the file is heard again, if it goes on)
 function quiet(){turn++;const me=L;if(!me)return;letGo(me);if(me.desk)me.desk.quiet();rest()}
 // nothing is mixed: its output is closed after a while, and opens again with the next one
 function rest(){clearTimeout(restT);restT=setTimeout(()=>{if(AC&&!(L&&L.el)&&AC.state==='running')AC.suspend()},5000)}
 function shut(){quiet();L=null}
 const desk=()=>L&&L.desk;
 return {open,start,quiet,shut,deck:d=>{if(desk())desk().deck(d)},hold:(c,v)=>{if(desk())desk().hold(c,v)},own:(c,u)=>desk().own(c,u),where:c=>desk().where(c),get sig(){return L&&!L.bad?L.sig:null},get how(){return L&&L.how},get on(){return L?L.el:null},get at(){return desk()&&desk().running?desk().clip():null}}};
SH.mixAlong=along;
})();
