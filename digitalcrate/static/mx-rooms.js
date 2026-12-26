// The rooms the Mashup's reverbs are made of, as impulse responses: pure (ROOMS.ir, ROOMS.hall: sample rate and settings in, samples out),
// and run in a worker of their own (this same file), so that none is made while the page has a slider to move. MASHUP.rooms(hooks) is
// the page's side: hall() makes the Spatial FX hall ready before it is asked for, drag() is a reverb's Decay or Pre-delay under the hand.
(function(G){
 // One room: stereo noise (left and right different, so it is wide) in three bands, each with its own decay: lows ring 15% longer, highs half as
 // long (less for a bright plate); a short pre-delay, a few early reflections, a soft onset. R: BLEND.REVERBS' entry; T: seconds; extra: a
 // track's own pre-delay, ms, before all of it. -> [left, right]
 function ir(sr,R,T,extra,big){
  const off=Math.floor(Math.max(0,+extra||0)*sr/1000),n0=Math.ceil((T*1.25+R.pre)*sr),n=n0+off,pre=Math.floor(R.pre*sr),out=[new Float32Array(n),new Float32Array(n)];
  let seed=1234567;const rnd=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296};   // the same room every time
  const gauss=()=>{let u=0;for(let k=0;k<4;k++)u+=rnd();return (u-2)*1.2};
  const kL=Math.exp(-2*Math.PI*350/sr),kH=Math.exp(-2*Math.PI*3500/sr),tL=T*1.15,tM=T,tH=T*(0.35+0.45*R.bright),att=Math.floor(0.012*sr);
  for(const d of out){let lp=0,lp2=0;
   for(let i=pre;i<n0;i++){const t=(i-pre)/sr,x=gauss();lp=kL*lp+(1-kL)*x;lp2=kH*lp2+(1-kH)*x;const low=lp,high=x-lp2,mid=lp2-lp,e=b=>Math.pow(10,-3*t/b);   // -60 dB at each band's decay time
    d[off+i]=(low*e(tL)*1.6+mid*e(tM)+high*e(tH)*R.bright)*Math.min(1,(i-pre)/att)}
   for(let k=0;k<R.er;k++){const at=pre+Math.floor((0.004+rnd()*0.05)*sr*(big?1.6:1));if(at<n0)d[off+at]+=(rnd()<0.5?-1:1)*(0.9-k*0.08)}}   // early reflections: a few discrete echoes
  let e=0;for(const d of out)for(let i=0;i<n;i++)e+=d[i]*d[i];
  const g=1/Math.sqrt(e/2+1e-12);for(const d of out)for(let i=0;i<n;i++)d[i]*=g;   // the same loudness whatever its length
  return out}
 const HALL = { pre: 0.030, length: 6.5, onset: 0.09, bands: [[250, 6.0], [1000, 5.0], [3000, 3.2], [null, 1.6]], lp: 5500, hp: 90 };
 // the dark hall of the Spatial FX (mix/breath.hall_ir, the same arithmetic)
 function hall(sr){
   const pre = Math.floor(HALL.pre * sr), n = Math.ceil((HALL.pre + HALL.length) * sr), m = n - pre, out = [new Float64Array(n), new Float64Array(n)];
   const kk = f => Math.exp(-2 * Math.PI * f / sr), k1 = kk(250), k2 = kk(1000), k3 = kk(3000), klp = kk(HALL.lp), khp = kk(HALL.hp);
   const one = (x, k) => { const y = new Float64Array(x.length); let v = 0; for (let i = 0; i < x.length; i++) { v = (1 - k) * x[i] + k * v; y[i] = v; } return y; };
   for (let ch = 0; ch < 2; ch++) {
     let s = (7654321 + 99991 * ch) >>> 0;
     const x = new Float64Array(m);
     for (let i = 0; i < m; i++) { let u = 0; for (let j = 0; j < 4; j++) { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; u += s / 4294967296; } x[i] = (u - 2) * 1.2; }
     const l1 = one(x, k1), l2 = one(x, k2), l3 = one(x, k3);
     let y = new Float64Array(m);
     for (let i = 0; i < m; i++) {
       const t = i / sr, d = rt => Math.pow(10, -3 * t / rt);
       y[i] = (l1[i] * d(6.0) + (l2[i] - l1[i]) * d(5.0) + (l3[i] - l2[i]) * d(3.2) + (x[i] - l3[i]) * d(1.6)) * (1 - Math.exp(-t / HALL.onset));
     }
     y = one(one(y, klp), klp);
     for (let r = 0; r < 2; r++) { const l = one(y, khp); for (let i = 0; i < m; i++) y[i] -= l[i]; }
     const f = Math.floor(0.5 * sr);
     for (let i = 0; i < f; i++) y[m - f + i] *= Math.cos(Math.PI / 2 * i / (f - 1));
     out[ch].set(y, pre);
   }
   let e = 0; for (const d of out) for (let i = 0; i < n; i++) e += d[i] * d[i];
   const g = 1 / Math.sqrt(e / 2);
   for (const d of out) for (let i = 0; i < n; i++) d[i] *= g;
   return out;
 }
 G.ROOMS={ir,hall};
 if(typeof document==='undefined'&&G.postMessage)G.onmessage=e=>{const {id,what,args}=e.data,out=G.ROOMS[what](...args).map(x=>x instanceof Float32Array?x:Float32Array.from(x));G.postMessage({id,out},out.map(x=>x.buffer))};
})(self);

if(typeof window==='undefined')self.window=self;  // (in the worker)
(window.MASHUP=window.MASHUP||{}).rooms=function({MX,AC,BL,BR,apply}){
 let W=null,n=0;const wait=new Map();
 try{W=new Worker((((document.querySelector('script[src*="mx-rooms.js"]')||{}).src)||'studio/mx-rooms.js'));W.onmessage=e=>{const w=wait.get(e.data.id);wait.delete(e.data.id);if(w)w[0](e.data.out)};W.onerror=()=>{W=null;wait.forEach(w=>w[1](new Error('no worker')));wait.clear()}}catch(e){W=null}
 // made in the worker; without one, here
 const made=(what,...args)=>W?new Promise((ok,no)=>{const id=++n;wait.set(id,[ok,no]);W.postMessage({id,what,args})}).catch(()=>ROOMS[what](...args)):Promise.resolve().then(()=>ROOMS[what](...args));
 const buffer=d=>{const b=AC.createBuffer(2,d[0].length,AC.sampleRate);d.forEach((x,c)=>b.copyToChannel(x instanceof Float32Array?x:Float32Array.from(x),c));return b};
 // the Spatial FX hall, ahead of its first use: until it has come a track asked for it stays dry (BR.hallIR gives null), then it is told again
 let halling=false;
 function hall(){if(halling||BR.halls.has(AC))return;halling=true;BR.halls.set(AC,null);made('hall',AC.sampleRate).then(d=>{BR.halls.set(AC,buffer(d));MX.order.forEach(apply)})}
 // a room for BL.makeIR's cache
 async function ready(type,decay,pre){const key=BL.irKey(AC,type,decay,pre);if(BL.IRS.has(key))return;const {R,T}=BL.irOf(type,decay);BL.IRS.set(key,buffer(await made('ir',AC.sampleRate,R,T,pre,type==='hall')));if(BL.IRS.size>12)BL.IRS.delete(BL.IRS.keys().next().value)}
 // Decay or Pre-delay as it moves: each room made off the page's thread, the one the hand is at when it is back; it says so when that takes long
 // (BL.revQuick: the rooms it leaves are taken apart at once, so two run at most)
 function drag({busy,put,value,start,res}){let run=false,off=false,said=0,last='';
  const go=async()=>{if(run||off)return;run=BL.revQuick=true;const v=value(),r=res(v);if(!said)said=setTimeout(()=>busy(true),150);const key=BL.irKey(AC,r.type,r.decay,r.pre),had=BL.IRS.has(key);try{await ready(r.type,r.decay,r.pre)}catch(e){}if(!off)put(v);run=false;BL.IRS.delete(last);last=had?'':key;   // (those passed on the way are not kept)
   if(!off&&value()!==v){setTimeout(go,150);return}clearTimeout(said);said=0;busy(false)};
  return {move:go,end:kept=>{off=true;clearTimeout(said);busy(false);put(kept?value():start);BL.revQuick=false}}}
 // (and the mixer's own room, for the first press of play)
 (window.requestIdleCallback||(f=>setTimeout(f,600)))(()=>{hall();const r=BL.rvbRes(null,MX.reverb);ready(r.type,r.decay,0).catch(()=>{})},{timeout:3000});
 return {hall,ready,drag};
};
