// Mashup sample voices. The caller resolves the buffer, source region and transport time.
// Offset and span are source seconds. Decay and the end fade run on the output clock.
(window.MASHUP=window.MASHUP||{}).voice=function(live){
 function start(ctx,destination,buffer,time,{offset,span,rate,gain,decay,fade}){
  const source=ctx.createBufferSource(),level=ctx.createGain(),amp=level.gain;
  source.buffer=buffer;
  source.playbackRate.value=rate;
  source.connect(level);
  level.connect(destination);
  amp.setValueAtTime(gain,time);
  if(decay){
   amp.setTargetAtTime(0,time+0.005,decay/4.6);
   span=Math.min(span,decay*1.5*rate);
  }else if(fade){
   const length=span/rate;
   amp.setValueAtTime(gain,time+Math.max(0,length-fade));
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
  source.start(time,offset,span);
  live.add(voice);
  return voice;
 }
 return {start};
};
