// Mashup sample voices. The caller resolves the buffer, source region and transport time.
// Offset and span are source seconds. Loop points are absolute buffer seconds.
// Duration, decay and fades run on the output clock.
(window.MASHUP=window.MASHUP||{}).voice=function(live){
 function start(ctx,destination,buffer,time,{offset,span,rate,gain,decay,fade,fadeIn,loop,duration}){
  const source=ctx.createBufferSource(),level=ctx.createGain(),amp=level.gain;
  source.buffer=buffer;
  source.playbackRate.value=rate;
  source.connect(level);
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
  const voice={time,
   stop(when=0){source.stop(when)},
   release(when){
    amp.cancelScheduledValues(when);
    amp.setTargetAtTime(0,Math.max(when,ctx.currentTime),0.004);
    source.stop(when+0.06);
   },
   dispose(){
    source.onended=null;
    live.delete(voice);
    source.disconnect();
    level.disconnect();
   }
  };
  source.onended=voice.dispose;
  // Held and shortened pieces stop after a silent 20 ms tail. Keep the
  // original 0.1 ms tolerance for rounding at a natural sample boundary.
  if(duration!=null&&(loop||span===undefined||duration<span/rate-1e-4)){
   source.start(time,offset);
   source.stop(time+duration+0.02);
  }else source.start(time,offset,span);
  live.add(voice);
  return voice;
 }
 return {start};
};
