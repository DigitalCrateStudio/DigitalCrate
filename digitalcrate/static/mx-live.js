// A stem track's pitch, cents and Tune heard while their slider moves. They are the server's work (a render), so two things at once:
//   a stand-in: the loop that plays, its pitch moved here in small pieces (grains), each read from the loop's own place in the bar, so
//     the time stays. A little grainy. Tune has none: its slider says it is working
//   the true render of where the hand is, one at a time, each taking over in its place in the bar as it comes (p._try); the stand-in then
//     covers only what the hand has moved since
// Let go, the value is the part's and the mixer renders it as ever (sync), which is there already; what stood in for it goes when that
// starts (done()). A one-shot is played here, so its next hits, and those ringing, simply have the new pitch.
(window.MASHUP=window.MASHUP||{}).live=function({MX,AC,TR,isOS,startSrc,loopOf,ringing}){
 // A loop at another pitch in its own time: pieces of LEN s, one every HOP, each crossfaded into the next, played faster or slower from where
 // the loop is at that moment, or up to SEEK s beside it: where the wave goes on best from the piece before.
 //   buf, loop [from, to], at(t): where in it the loop is at time t; dest; semis: to be changed as it goes. fill(until): the pieces up to then
 const HOP=.045,LEN=2*HOP,SEEK=.012,UP=Float32Array.from({length:33},(_,i)=>Math.sin(Math.PI/2*i/32)**2),DOWN=UP.slice().reverse();
 function grains(ctx,buf,loop,at,dest,from){
  const x=buf.getChannelData(0),sr=buf.sampleRate,a=Math.round(loop[0]*sr),n=Math.max(1,Math.round((loop[1]-loop[0])*sr)),S=i=>x[a+((i-a)%n+n)%n],K=Math.round(.006*sr),R=Math.round(SEEK*sr);let next=from,prev=null;const out=new Set();
  // the place near i whose wave is most like the one at j
  function match(i,j){let best=i,top=-Infinity;for(let d=-R;d<=R;d+=3){let s=0,e=1e-9;for(let k=-K;k<K;k+=6){const y=S(i+d+k);s+=S(j+k)*y;e+=y*y}const v=s/Math.sqrt(e)*(1-.15*Math.abs(d)/R);if(v>top){top=v;best=i+d}}return best}
  const G={semis:0,out,fill(until){for(;next<until;next+=HOP){const r=Math.pow(2,G.semis/12),t=next;let i=Math.round((at(t+HOP)-HOP*r)*sr);   // (its middle is where the loop is)
    if(prev&&(r!==1||prev.r!==1))i=match(i,Math.round(prev.i+HOP*prev.r*sr));
    const src=ctx.createBufferSource(),g=ctx.createGain();src.buffer=buf;src.loop=true;[src.loopStart,src.loopEnd]=loop;src.playbackRate.value=r;if(prev)g.gain.setValueCurveAtTime(UP,t,HOP);else g.gain.setValueAtTime(1,t);g.gain.setValueCurveAtTime(DOWN,t+HOP+1e-4,HOP-2e-4);
    src.connect(g);g.connect(dest);src.start(t,(a+((i-a)%n+n)%n)/sr);src.stop(t+LEN);out.add(src);src.onended=()=>{out.delete(src);g.disconnect()};prev={i,r}}}};
  return G}
 // in place of a track's playing loop. V: the loop it stands in for (p._s); when that is another one, or nothing plays, it ends by itself
 let G=null;
 function hush(){const g=G;if(!g)return;G=null;clearInterval(g.timer);const t=AC.currentTime;g.bus.gain.cancelScheduledValues(t);g.bus.gain.setTargetAtTime(0,t,.006);setTimeout(()=>{g.out.forEach(s=>{try{s.stop()}catch(e){}});g.bus.disconnect()},80)}
 function stand(p,semis){const V=p._s;if(!V||!p._c)return;
  if(!G||G.V!==V){hush();if(Math.abs(semis)<.005)return;const t=Math.max(AC.currentTime+.02,V.when+.015),bus=AC.createGain(),pol=V.g.gain.value<0?-1:1,L=V.loop,len=L[1]-L[0];
   bus.connect(p._c.in);bus.gain.setValueAtTime(0,t);bus.gain.linearRampToValueAtTime(pol,t+.012);V.g.gain.cancelScheduledValues(t);V.g.gain.setValueAtTime(pol,t);V.g.gain.linearRampToValueAtTime(0,t+.012);
   G=Object.assign(grains(AC,V.src.buffer,L,q=>L[0]+(((V.offset-L[0]+q-V.when)%len)+len)%len,bus,t),{V,bus});const g=G;g.timer=setInterval(()=>{if(G!==g)return;if(!MX.on||p._s!==V){hush();return}g.fill(AC.currentTime+.14)},25)}
  G.semis=semis;G.fill(AC.currentTime+.09)}
 const done=p=>{p._try=null;hush()};
 // the mixer has nothing new to render for this part (a pitch moved and put back before its render came): what stood in for it ends, and the loop it
 // has plays again. HAND: the part under the hand now, whose stand-in goes on
 let HAND=null;
 function back(id,p){if(HAND===p||!p._try&&!(G&&G.V===p._s))return;done(p);if(MX.on)startSrc(id)}
 // -> {move, end(kept)} for one drag of a 'sync' field (mx-slider.js)
 function drag({id,key,p,busy,put,value,start}){const s=TR.P[key],pitch=key==='st'||key==='ct';
  if(isOS(id)){const now=()=>TR.semis(p.off||0,p),was=now(),go=()=>{const v=now();if(p.wbuf)p._bend=v-was;ringing(p).forEach(x=>{if(x.st!=null)x.source.detune.setTargetAtTime((v-x.st)*100,AC.currentTime,.01)})};
   return {move(){put(value());go()},end:kept=>{put(kept?value():start);go();if(!kept||!p.warp)delete p._bend}}}
  if(p.track==null||!p.buf||Array.isArray(p.loops))return {move:()=>put(value()),end:kept=>put(kept?value():start)};
  // the part as it would be with v. (p.semis is the server's: how far its key asks it to move, and p.off with that)
  const key0=(p.semis||0)-(p.off||0),as=v=>{const q={...p,tune:p.tune?{...p.tune}:p.tune};s.put(q,id,v);q.semis=key0+(q.off||0);return q},semis=v=>{const q=as(v);return TR.semis(q.semis,q)};
  let run=false,off=false,has=start,said=0;HAND=p;   // has: the value of what plays
  const cover=()=>{if(pitch&&MX.on)stand(p,semis(value())-semis(has))};
  const go=async()=>{if(run||off||!MX.on)return;const v=value();if(v===has){busy(false);return}run=true;if(!said)said=setTimeout(()=>busy(true),pitch?600:120);let b=null;try{b=await loopOf(id,as(v))}catch(e){}run=false;if(off)return;
   clearTimeout(said);said=0;if(b&&MX.on){has=v;p._try=b;startSrc(id);hush();cover()}
   if(value()!==has)setTimeout(go,b?30:400);else busy(false)};
  return {move(){cover();go()},end:kept=>{off=true;HAND=null;clearTimeout(said);busy(false);put(kept?value():start);if(!kept){const heard=p._try||G;done(p);if(heard&&MX.on)startSrc(id)}}}}
 return {back,done,drag,grains,get standing(){return G}};
};
