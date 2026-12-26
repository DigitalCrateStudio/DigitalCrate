// Mashup sample voices. The caller resolves the buffer, source region and transport time.
// Offset and span are source seconds. Loop points are absolute buffer seconds.
// Duration, decay and fades run on the output clock.
(window.MASHUP=window.MASHUP||{}).voice=function(live){
 // Matches hits.groove_shift. The profile is in fractions of a 16th.
 function grooveShift(mix,k,step,res=16){
  const g=mix.grooveHits&&mix.info?.groove?.prof;
  if(!g)return 0;
  const pos=k*16/res,i=Math.floor(pos),a=g[i%16];
  return (a+(pos-i)*(g[(i+1)%16]-a))*step*res/16;
 }
 // Stateless so hold lookahead, preview and playback agree even after a jump.
 function draw(seed,pass,s){
  if(!Number.isInteger(seed)||seed<1||seed>0x7fffffff)seed=1;
  let x=seed^Math.imul(pass%8+1,0x9e3779b9)^Math.imul(s+1,0x85ebca6b);
  x=Math.imul(x^(x>>>16),0x85ebca6b);
  x=Math.imul(x^(x>>>13),0xc2b2ae35);
  return ((x^(x>>>16))>>>0)/4294967296;
 }
 // Each local step repeats the same timing and dynamics across passes.
 function feel(p,s,step,master=0){
  const amount=(v,max=1)=>Number.isFinite(v)?Math.min(max,Math.max(0,v)):0;
  const swing=amount(p.shotSwing,.4),time=amount(p.shotTime),dynamics=amount(p.shotDynamics);
  let offset=master;
  if(swing||time){
   offset+=(s%2?swing*step:0)+(2*draw(p.feelSeed,0,s)-1)*.012*time;
   offset=Math.max(-.45*step,Math.min(.45*step,offset));
  }
  const gain=dynamics?1+(2*draw(p.feelSeed,1,s)-1)*.15*dynamics:1;
  return {offset,gain};
 }
 function connectSource(ctx,destination,buffer){
  const source=ctx.createBufferSource();
  source.buffer=buffer;
  source.connect(destination);
  return source;
 }
 // The Slicer's gate spans many steps. Join at the transport phase for a
 // continuous loop, or at the elapsed time in a pass with an exact stop.
 function layer(ctx,gate,buffer,time,origin,end){
  const source=connectSource(ctx,gate,buffer),elapsed=time-origin;
  source.onended=()=>source.disconnect();
  try{
   if(end==null){
    const d=buffer.duration;
    source.loop=true;
    source.start(time,((elapsed%d)+d)%d);
   }else{
    source.start(time,elapsed);
    source.stop(end);
   }
  }catch(error){
   source.disconnect();
   return null;
  }
  return source;
 }
 function start(ctx,destination,buffer,time,{offset,span,rate,gain,decay,fade,fadeIn,loop,duration,bend,glide,after}){
  const level=ctx.createGain(),amp=level.gain,source=connectSource(ctx,level,buffer);
  source.playbackRate.value=rate;
  // Bend points are [absolute time, semitones]. The first sets the initial pitch.
  if(bend){
   let last=bend[0][1];
   source.detune.setValueAtTime(last*100,time);
   for(let i=1;i<bend.length;i++){
    const [at,shift]=bend[i];
    if(at<=time||at>=time+duration||shift===last)continue;
    if(glide>0)source.detune.setTargetAtTime(shift*100,at,glide);
    else source.detune.setValueAtTime(shift*100,at);
    last=shift;
   }
  }
  level.connect(destination);
  if(loop){
   source.loop=true;
   [source.loopStart,source.loopEnd]=loop;
  }
  if(fadeIn){
   amp.setValueAtTime(0,time);
   amp.linearRampToValueAtTime(gain,time+fadeIn);
  }else amp.setValueAtTime(gain,time);
  if(decay){
   amp.setTargetAtTime(0,time+0.005,decay/4.6);
   span=Math.min(span,decay*1.5*rate);
  }else if(fade){
   const length=duration??span/rate;
   const fadeAt=duration==null?time+Math.max(0,length-fade):time+length-fade;
   amp.setValueAtTime(gain,fadeAt);
   amp.linearRampToValueAtTime(0,time+length);
  }
  // The Chopper tracks sources in its own per-track list for live retuning.
  const voice={time,source,
   stop(when=0){source.stop(when)},
   release(when){
    amp.cancelScheduledValues(when);
    amp.setTargetAtTime(0,Math.max(when,ctx.currentTime),0.004);
    source.stop(when+0.06);
   },
   dispose(){
    source.onended=null;
    live?.delete(voice);
    source.disconnect();
    level.disconnect();
    after?.disconnect();   // (a gain of this voice's own that it plays through)
   }
  };
  source.onended=voice.dispose;
  // Held and shortened pieces stop after a silent 20 ms tail. Keep the
  // original 0.1 ms tolerance for rounding at a natural sample boundary.
  if(duration!=null&&(loop||span===undefined||duration<span/rate-1e-4)){
   source.start(time,offset);
   source.stop(time+duration+0.02);
  }else source.start(time,offset,span);
  live?.add(voice);
  return voice;
 }
 return {start,layer,grooveShift,draw,feel};
};
