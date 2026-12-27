// The Mixtape's offers (mixtape.js has the rest of it): songs that could take a song's place (Swap), or stand between two that don't join well (Find a
// bridge), in the place of the join while they are open. Each says what its joins would be and what the fit becomes, and each join can be heard
// (hooks.hear) before anything changes; taken (hooks.take), it is one step to undo.
//
// The server finds them among the songs that are read already (POST /api/mixtape/swap {state, id}, /bridge {state, a, b}). Many of them fit about as well as each
// other, and nobody has judged their styles: none of them is called the best. When the Mixtape changes under the list, it is asked for again.
(function(){
const SH=window.SHELL;if(!SH||!SH.mk)return;
SH.mixOffers=function({box,state,call,nameOf,mark,hear,hearing,take,shut}){
 const {mk,I}=SH,FEW=3,$=s=>box.querySelector(s),upper=t=>t?t[0].toUpperCase()+t.slice(1):'',title=i=>nameOf(i).title;
 let Q=null,N=0,ANS=null,err='',all=false,timer=0,asked='';   // Q: {id} or {a, b}: what is asked for; ANS: as the server says it; all: those behind More too
 box.innerHTML=`<div class="mt-ah"><b></b><span class="sh-sp"></span><button data-mt="offers" class="mt-ic" title="Close" aria-label="Close">${I.x}</button></div><p class="mt-osure" hidden>All of these fit in tempo and key. Whether they go together is for your ear: play a join to hear it first. Nothing changes until you choose.</p><p class="mt-fnow"></p><div class="mt-fl" role="list"></div><p class="mt-onote" role="status"></p><div class="mt-fmore" hidden><span></span><button class="mt-btn" data-mt="add">Add songs</button></div>`;
 const $l=$('.mt-fl'),keyOf=s=>JSON.stringify([s.songs,s.aside,s.joins,s.semis,s.limits,s.apart]);
 // still something to ask: the song is in the order, or the two are neighbors
 const holds=()=>{const l=state().songs;return !!Q&&(Q.id!=null?l.includes(Q.id):l.indexOf(Q.a)>=0&&l[l.indexOf(Q.a)+1]===Q.b)};
 const same=(a,b)=>a==null||b==null||Math.abs(a-b)<=2;   // (a point or two is no difference)
 const fit=o=>o.fit==null?'':same(o.fit,ANS.now.fit)?`Fit stays about ${o.fit}`:`Fit ${ANS.now.fit} → ${o.fit}`;
 function join(o,i,j,n){const name=x=>esc(x===o.track?o.title:title(x)),how=[j.tempo,j.key].filter(Boolean).map(upper).join(' · ');
  return `<button class="mt-fhear" data-fhear="${i}:${n}" title="Hear this join. Nothing changes"><span class="mt-play">${I.play}${I.stop}<i class="mt-spin"></i></span><span><span>${mark(j.word)}: ${name(j.a)} into ${name(j.b)}</span>${how?`<em>${esc(how)}</em>`:''}${j.flaw?`<em class="mt-flaw">${esc(upper(j.flaw))}</em>`:''}</span></button>`}
 function row(o,i){const say=[o.bpm&&`${Math.round(o.bpm*10)/10} bpm`,o.semis&&`shifted ${o.semis>0?'+':'−'}${Math.abs(o.semis)} semitone${Math.abs(o.semis)===1?'':'s'}`,o.ref&&'Reference',o.source==='aside'&&'from Not placed'].filter(Boolean).join(' · ');
  return `<div class="mt-offer" role="listitem" data-o="${i}"><div class="mt-fh"><span class="mt-fn"><b title="${esc(o.title)}">${esc(o.title)}</b><span>${esc(o.artist||'')}</span></span><span class="mt-fs">${esc(say)}</span><span class="mt-ff">${fit(o)}</span><button class="mt-btn" data-ftake="${i}" title="${Q.id!=null?`${esc(title(Q.id))} goes to Not placed`:'Between the two'}. One step to undo">${Q.id!=null?'Swap in':'Put it in'}</button></div>${o.joins.map((j,n)=>join(o,i,j,n)).join('')}</div>`}
 function draw(){if(!Q)return;const f=document.activeElement,k=$l.contains(f)&&(f.dataset.fhear!=null?`[data-fhear="${f.dataset.fhear}"]`:f.dataset.ftake!=null?`[data-ftake="${f.dataset.ftake}"]`:''),l=ANS?ANS.offers:[];
  $('.mt-ah b').textContent=Q.id!=null?`In place of “${title(Q.id)}”`:`Between “${title(Q.a)}” and “${title(Q.b)}”`;$('.mt-osure').hidden=!l.length;
  const now=ANS&&ANS.now;$('.mt-fnow').innerHTML=now&&now.joins.length&&l.length?`Now: ${now.joins.map(j=>mark(j.word)).join(' and ')}${now.fit!=null?` · Fit ${now.fit}`:''}`:'';
  $l.innerHTML=l.slice(0,all?99:FEW).map(row).join('')+(!all&&l.length>FEW?`<button class="mt-btn mt-fall" data-fall>${l.length-FEW} more</button>`:'');
  $('.mt-onote').textContent=err||(!ANS?'Looking for songs that fit here':[l.length?'':ANS.say,...(ANS.notes||[])].filter(Boolean).map(t=>upper(t).replace(/([^.!?])$/,'$1.')).join(' '));
  const more=ANS&&ANS.more||0,$m=$('.mt-fmore');$m.hidden=!more;$m.firstElementChild.textContent=`${more} more song${more===1?'':'s'} might fit once ${more===1?'it is':'they are'} read. A song is read when you add it.`;
  marks();if(k){const e=$l.querySelector(k);if(e)e.focus({preventScroll:true})}}
 const idOf=(o,j)=>`offer ${o.songs}|${j.a}>${j.b}`;
 function marks(){if(!Q)return;const h=hearing();$l.querySelectorAll('[data-fhear]').forEach(b=>{const [i,n]=b.dataset.fhear.split(':'),o=ANS.offers[i],s=h&&h.order===idOf(o,o.joins[n])?h.s:'';b.classList.toggle('mt-on',s==='play');b.classList.toggle('mt-wait',s==='wait')})}
 async function ask(){const n=++N,st=state();clearTimeout(timer);asked=keyOf(st);err='';ANS=null;draw();
  try{const r=await call(Q.id!=null?'swap':'bridge',{state:st,...Q});if(n!==N)return;ANS={now:{joins:[]},offers:[],...r}}catch(e){if(n!==N)return;err=e.message}draw()}
 function news(){if(!Q)return;if(!holds()){shut();return}if(keyOf(state())===asked){draw();return}clearTimeout(timer);timer=setTimeout(()=>{if(holds()&&keyOf(state())!==asked)ask()},400)}
 $l.addEventListener('click',e=>{const h=e.target.closest('[data-fhear]'),t=e.target.closest('[data-ftake]');if(h){const [i,n]=h.dataset.fhear.split(':'),o=ANS.offers[i],j=o.joins[n];hear(o,j,idOf(o,j))}
  else if(t){const o=ANS.offers[t.dataset.ftake];if(keyOf(state())===asked)take(o,Q)}else if(e.target.closest('[data-fall]')){all=true;draw();const b=$l.querySelector(`[data-ftake="${FEW}"]`);if(b)b.focus({preventScroll:true})}});
 return {marks,news,get on(){return !!Q},get list(){return ANS?ANS.offers:[]},get q(){return Q},open(x){if(!x&&!Q)return;Q=x;all=false;box.hidden=!Q;if(Q)ask();else{N++;clearTimeout(timer);ANS=null}}}};
})();
