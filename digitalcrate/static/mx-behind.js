// What Explore's Right behind the voice needs of the mix (mx-ideas.js makes the idea): when its voices sing, and how long and how loud the
// track's own sound is heard. The voices are the Vocals stems and Vocal Choppers heard now; without any, the one vocal one-shot that sings
// most. Each is asked of the server once (mix/voice.py), as the request its loop is rendered with.
(window.MASHUP=window.MASHUP||{}).behind=function({MX,BL,AC,api,role,isSk,has,piece}){
 const GOT=new Map(),WANT=new Map(),TAIL=25,HOP=.01;  // GOT: {request: phrases}; WANT: those on their way
 const heard=o=>{const p=MX.slots[o],solo=MX.order.some(s=>MX.slots[s]&&MX.slots[s].solo);return has(p)&&!p.mute&&(!solo||p.solo)};
 // the tracks to listen to: [[ask, track], ...], and whether they are only one-shots
 function who(id){const L=MX.order.filter(o=>o!==id&&heard(o)),sung=L.filter(o=>role(o)==='vocals'&&MX.slots[o].track!=null||isSk(MX.slots[o])&&MX.slots[o].from==='vocals'&&BL.skipPlays(MX.slots[o])),shots=sung.length?[]:L.filter(o=>role(o)==='vox'&&BL.shotPlays(MX.slots[o]));
  return {one:!sung.length,list:[...sung,...shots].map(o=>{const {what,body}=BL.ask(BL.timedPart(MX.slots[o],MX.info),(((MX.info||{}).slots||{})[o]||{}).semis||0,MX.key||(MX.info||{}).key||'');return [JSON.stringify({what:{render:'stem',shotloop:'shot',skiploop:'skip'}[what],...body}),o]})}}
 function pick({one,list}){const v=list.map(([k,o])=>GOT.has(k)&&GOT.get(k)?{...GOT.get(k),loud:GOT.get(k).loud==null?null:GOT.get(k).loud+(MX.slots[o]?.db||0)}:null).filter(x=>x&&x.phrases.length);
  const most=x=>x.phrases.reduce((t,[a,b])=>t+b-a,0)/x.beats;return one&&v.length>1?[v.reduce((a,b)=>most(b)>most(a)?b:a)]:v}
 // the voices around a track: those known already at once; ask: the rest too, when they have come (null: there was nothing to ask)
 const now=id=>pick(who(id));
 function ask(id){const w=who(id),miss=w.list.filter(([k])=>!GOT.has(k));if(!miss.length)return null;
  return Promise.all(miss.map(([k])=>{if(!WANT.has(k))WANT.set(k,api('api/stems/voice',JSON.parse(k)).then(r=>{GOT.set(k,r);if(GOT.size>40)GOT.delete(GOT.keys().next().value)}).catch(()=>{}).finally(()=>WANT.delete(k)));return WANT.get(k)})).then(()=>pick(w))}
 // how long a one-shot's piece is heard (to TAIL dB under its loudest), and how loud it is, as the server counts a voice
 const HEARD=new WeakMap();
 function sound(p){const q=piece(p);if(!q)return {};const key=[q.from,q.len,q.rate].join(),was=HEARD.get(q.buf);if(was&&was.key===key)return {rings:was.rings,loud:was.loud+(p.db||0)};
  const r=q.buf.sampleRate,n=Math.max(1,Math.round(HOP*r*q.rate)),i0=Math.floor(q.from*r),i1=Math.min(q.buf.length,Math.floor((q.from+q.len)*r)),C=Array.from({length:q.buf.numberOfChannels},(_,c)=>q.buf.getChannelData(c)),lev=[];
  for(let i=i0;i+n<=i1;i+=n){let s=0;for(const d of C)for(let k=i;k<i+n;k++)s+=d[k]*d[k];lev.push(10*Math.log10(s/(n*C.length)+1e-10))}if(!lev.length)return {};
  const top=Math.max(...lev),on=lev.filter(x=>x>top-40).sort((a,b)=>a-b),out={key,rings:(lev.findLastIndex(x=>x>=top-TAIL)+1)*HOP,loud:on[Math.floor(.9*(on.length-1))]};HEARD.set(q.buf,out);return {rings:out.rings,loud:out.loud+(p.db||0)}}
 return {now,ask,sound};
};
