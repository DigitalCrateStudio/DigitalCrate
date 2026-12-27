// The whole Mixtape as sound (mixtape.js has the rest of it), from any place at once. It comes from the server in pieces (whole.py), each fetched as
// the one before it plays, and they are put end to end on the page's own clock. A piece takes seconds to make, so where one is not there yet a short
// stretch from that very second is asked for as well: it is there at once, and the piece takes over from it unheard.
//
//   player(plan, ask, on)   plan: /whole's answer. ask: {piece(k, ahead) -> its address, stretch(t, ahead) -> {at, end, lead, url}, without url: another one overtook it; null: there are none}
//     on (may be changed)   {wait(true or false), end(), bad(error)}
//     start(t), take(old, map, ok): from another player, on the beat, where map(its second) is, if ok() still holds by then; pause(), currentTime, ready(t), near(t): the pointer rests there, loop: [from, to] or null
//   meetAt(b, e, c, lap, from)   where the sound of c is most like that of b from sample e on
//
// Two to four sources at most are on the graph at any time, each taken off it when it has ended.
(function(){
const SH=window.SHELL;if(!SH)return;
const EARLY=.032,HOP=.012,SOON=4;   // EARLY: seconds a piece has of what comes before it; HOP: the fade of a loop's jump; SOON: how long before it is due the next one is set
// where the sound of c (from sample `from`) is most like that of b from sample e on: [the sample past `from`, how alike they are]
function meetAt(b,e,c,lap,from=0){const sr=b.sampleRate,m=Math.round(2*EARLY*sr),n=Math.round(lap*sr)-m,mono=(b,a,n)=>{const x=new Float32Array(n);for(let c=0;c<b.numberOfChannels;c++){const d=b.getChannelData(c);for(let i=0;i<n;i++)x[i]+=d[a+i]||0}return x},x=mono(b,e,n),y=mono(c,from,n+m);
 let px=0,py=0,best=[m>>1,0],top=-9;for(let i=0;i<n;i++){px+=x[i]*x[i];py+=y[i]*y[i]}for(let k=0;k<m;k++){let r=0;for(let i=0;i<n;i++)r+=x[i]*y[k+i];r/=Math.sqrt(px*py+1e-9);const v=r-.05*Math.abs(k/(m/2)-1);if(v>top){top=v;best=[k,Math.max(0,Math.min(1,r))]}py+=y[k+n]*y[k+n]-y[k]*y[k]}return best}
const sleep=s=>new Promise(r=>setTimeout(r,Math.max(0,s*1000)));

function player(plan,ask,on={}){
 const P=plan.pieces,bufs=new Map(),live=new Set();let short=[],none=false,near=null,want=null;   // bufs {piece: {p: its promise, b: its sound}}; short: the stretches, newest last
 let n=0,at0=0,still=true,line=[],till=Infinity,cur=null,loop=null,arms=0;               // line [{w, t}]: from second w of the clock on, second t of the Mixtape; till: no further, as nothing is there yet to follow
 const tell=(k,...a)=>{if(api.on[k])api.on[k](...a)},of=t=>{const k=P.findIndex(p=>t<p.end-1e-6);return k<0?P.length-1:k};
 const time=()=>{if(still)return at0;const now=AC.currentTime;let l=line[0];for(const x of line)if(x.w<=now)l=x;return Math.max(0,Math.min(plan.length,till,l.t+now-l.w))};
 async function load(url){const f=await fetch(url).catch(()=>null);if(!f||!f.ok)throw new Error('The sound of this Mixtape did not arrive.');return AC.decodeAudioData(await f.arrayBuffer())}
 function get(k,ahead){let e=bufs.get(k);if(e&&!e.b&&e.ahead&&!ahead){e.ahead=false;ask.piece(k).catch(()=>{})}   // (asked for without hurry, and wanted now)
  if(!e){e={b:null,ahead};e.p=(async()=>{e.b=await load(await ask.piece(k,ahead));return e.b})();e.p.catch(()=>{if(bufs.get(k)===e)bufs.delete(k)});bufs.set(k,e)}return e.p}
 async function stretch(t,ahead){const r=await ask.stretch(t,ahead);if(!r){none=true;throw new Error('')}if(!r.url)throw new Error('');   // (another one overtook it)
  const c={at:r.at,end:r.end,lead:r.lead,b:await load(r.url)};short.push(c);if(short.length>4)short.shift();return c}
 const whole=k=>{const e=bufs.get(k);return e&&e.b?{...P[k],k,b:e.b}:null};
 // what is there already that has second t, and goes on for a while
 const have=(t,long=2)=>whole(of(t))||short.findLast(c=>c.at<=t+1e-3&&(c.end-t>=long||c.end>=plan.length-.01))||null;
 const first=l=>Promise.any(l).catch(e=>{throw (e.errors||[]).find(x=>x.message)||e});
 // (a stretch by itself first: whatever is asked for beside it holds it up. The piece is asked for once it plays: arm())
 const piece=t=>get(of(t)).then(()=>whole(of(t))||Promise.reject(new Error('The sound of this Mixtape did not arrive.')));
 const find=async t=>{const c=have(t);if(c)return c;if(!none)try{return await stretch(t)}catch(e){}return piece(t)};
 const mind=t=>{const k=of(t),l=loop&&of(loop[0]);[...bufs.keys()].forEach(i=>{if((i<k-1||i>k+1)&&i!==l)bufs.delete(i)})};
 function drop(v,w=AC.currentTime){live.delete(v);v.src.onended=null;try{v.g.gain.cancelScheduledValues(0);v.g.gain.setTargetAtTime(0,w,.008);v.src.stop(w+.05)}catch(e){}setTimeout(()=>{v.src.disconnect();v.g.disconnect()},250)}
 const hush=()=>{arms++;[...live].forEach(v=>drop(v));cur=null;line=[];till=Infinity};
 // clip c from second t of the Mixtape (`pos` of its sound), at w of the clock
 function sound(me,c,t,w,pos=c.lead+t-c.at,fade,secs){const src=AC.createBufferSource(),g=AC.createGain(),v={c,t,w,pos,src,g,last:false};src.buffer=c.b;src.connect(g).connect(AC.destination);if(fade)g.gain.setValueCurveAtTime(fade,w,secs);src.start(w,Math.max(0,pos));live.add(v);line.push({w,t});
  src.onended=()=>{live.delete(v);src.disconnect();g.disconnect();if(v.last&&me===n){still=true;at0=plan.length;tell('end')}};mind(t);return v}
 // what comes after v, and when: the piece after it, the piece a stretch lies in, or the start of the loop. arms: a newer one makes this one void
 async function arm(me,v){cur=v;const id=++arms,c=v.c,ok=()=>me===n&&id===arms;let h=c.end,to;
  if(loop&&v.t<loop[1]-.02&&loop[1]<=c.end+1e-3){h=loop[1];to=loop[0]}
  else{if(h>=plan.length-1e-3){v.last=true;return}if(c.k==null){const p=P[of(h)];if(p.end-h<.6&&p.end<plan.length-.01&&p.end-.6>v.t+.5)h=p.end-.6}to=h}
  v.last=false;const end=v.w+h-v.t,left=()=>end-AC.currentTime;v.g.gain.setValueAtTime(1,Math.max(end+.1,v.w+.05));v.g.gain.linearRampToValueAtTime(0,Math.max(end+.14,v.w+.09));
  let x=have(to);if(!x){till=h;const late=setTimeout(()=>{if(ok()){at0=h;still=true;tell('wait',true)}},left()*1000);
   try{if(c.k==null&&!none||left()>20){await sleep(Math.min(1.2,left()-6));if(!ok())return}   // (someone who looks around clicks again soon)
    const k=of(to),p=get(k,left()>20).then(()=>whole(k)||have(to)||Promise.reject(new Error('The sound of this Mixtape did not arrive.')));   // (when it runs late, a stretch comes in its place)
    x=await first([p,...(none?[]:[sleep(left()-3).then(()=>!ok()||have(to)?p:stretch(to))])])}
   catch(e){if(!ok())return;await sleep(left());if(ok())tell('bad',e);return}finally{clearTimeout(late)}if(!ok())return}
  if(left()>SOON){await sleep(left()-SOON);if(!ok())return;x=have(to)||x}
  till=Infinity;next(me,v,x,h,to,end)}
 function next(me,v,c,h,to,end){const now=AC.currentTime;
  if(now>end-.05){const w=Math.max(end+.15,now+.05);line=[];still=false;const y=sound(me,c,to,w);tell('wait',false);arm(me,y);return}   // (it came too late: a moment of silence)
  let pos,u,d,F;if(to===h){F=plan.fade;const from=Math.max(0,Math.round((c.lead+to-c.at-EARLY)*c.b.sampleRate)),[o,r]=meetAt(v.c.b,Math.round((v.pos+h-v.t)*v.c.b.sampleRate),c.b,plan.lap,from);pos=(from+o)/c.b.sampleRate;[u,d]=turn(r)}else{F=HOP;pos=c.lead+to-c.at;[u,d]=turn(0)}
  v.g.gain.cancelScheduledValues(Math.max(now,v.w+.04));v.g.gain.setValueCurveAtTime(d,end,F);   // (what brought it in stays)
  v.src.stop(end+F+.01);const y=sound(me,c,to,end,pos,u,F);if(line.length>6)line=line.filter((x,i)=>x.w>now||i>line.length-4);arm(me,y)}
 // how the old one goes and the new one comes, as loud all the way where they are that much alike (r)
 function turn(r){const u=new Float32Array(33),d=new Float32Array(33);for(let i=0;i<33;i++){const w=i/32,e=Math.sqrt((1-w)**2+w*w+2*r*w*(1-w));u[i]=w/e;d[i]=(1-w)/e}return [u,d]}
 async function start(t){t=Math.max(0,Math.min(plan.length-.1,t));const me=++n;hush();still=true;at0=t;if(loop)get(of(loop[0]),true).catch(()=>{});
  try{let c=have(t);if(!c||AC.state!=='running'){tell('wait',true);c=await find(t);if(me!==n)return;if(AC.state!=='running')await AC.resume();if(me!==n)return}
   const w=AC.currentTime+.05;still=false;const v=sound(me,c,t,w);tell('wait',false);arm(me,v)}
  catch(e){if(me===n)tell('bad',e)}}
 // what is set to come is taken back, and set anew
 function anew(){if(still||!cur)return;const now=AC.currentTime+.01;arms++;till=Infinity;let v=null;[...live].forEach(x=>{if(x.w<=now&&(!v||x.w>v.w))v=x});if(!v)[...live].forEach(x=>{if(!v||x.w<v.w)v=x});if(!v)return;const from=Math.max(now,v.w);[...live].forEach(x=>{if(x.w>from)drop(x)});line=line.filter(x=>x.w<=from);   // (one that is about to begin stays)
  if(v.w<now-.04){v.g.gain.cancelScheduledValues(now);v.g.gain.setTargetAtTime(1,now,.004)}else v.g.gain.cancelScheduledValues(v.w+.04);try{v.src.stop(now+1e6)}catch(e){}arm(n,v)}
 // the Mixtape has changed: the other player goes on until this one has the sound of the place it will be at then, and one goes as the other comes
 async function take(old,map,ok=()=>true){const me=++n;for(let i=0;i<4;i++){const c=await find(map(old.currentTime));if(me!==n||!ok())return false;const w=AC.currentTime+.06,t=clampT(map(old.currentTime+.06));if(!(have(t,1)||c.at<=t&&c.end-t>1))continue;
   if(!old.playing){old.pause();start(t);return true}const x=have(t,1)||c,[u]=turn(0);old.leave(w,plan.fade);still=false;line=[];const v=sound(me,x,t,w,undefined,u,plan.fade);arm(me,v);return true}const t=map(old.currentTime);old.pause();start(t);return true}
 const clampT=t=>Math.max(0,Math.min(plan.length-.1,t));
 const api={plan,on,start,take,leave(w,F){n++;arms++;const now=AC.currentTime,[,d]=turn(0);[...live].forEach(v=>{if(v.w>now){drop(v);return}v.src.onended=()=>{live.delete(v);v.src.disconnect();v.g.disconnect()};try{v.g.gain.cancelScheduledValues(Math.max(now,v.w+.04));v.g.gain.setValueCurveAtTime(d,w,F);v.src.stop(w+F+.01)}catch(e){drop(v,w)}});at0=time();still=true;bufs.clear();short=[]},ready:t=>{const c=have(t);return c?Promise.resolve(c):get(of(t))},
  // the pointer rests at t: a stretch from there, for the click that may come. One at a time, then the last place asked for meanwhile; none where there is sound already
  near(t){if(none||have(t,3))return;if(near){want=t;return}near=stretch(Math.max(0,t-1),true).catch(()=>{}).finally(()=>{near=null;const t=want;want=null;if(t!=null)api.near(t)})},has:t=>!!have(t),
  // the piece it stands in and the stretches stay, so that it goes on at once
  pause(){at0=time();n++;hush();still=true;const k=of(at0);[...bufs.keys()].forEach(i=>{if(i!==k)bufs.delete(i)})},
  get loop(){return loop},set loop(l){loop=l&&l[1]-l[0]>=.5?l:null;if(loop&&!still)get(of(loop[0]),true).catch(()=>{});anew()},
  get playing(){return !still},get sources(){return live.size},get currentTime(){return time()},set currentTime(t){start(t)}};
 return api}
SH.mixSound={player,meetAt,EARLY};
})();
