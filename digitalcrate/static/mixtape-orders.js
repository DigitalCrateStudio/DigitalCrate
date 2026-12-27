// The Mixtape's other orders (mixtape.js has the rest of it): a list of ways to put the same songs in a row, best first, each with how well its
// transitions fit, what they are, what is particular about it, its tempo as a line, and its weakest transition to hear. Pointed at, the songs and
// the strip show it (hooks.look); clicked, it is the order (hooks.use: one step to undo). The one it began with stays on top, to go back to.
//
// The server ranks them (POST /api/mixtape/orders): the first at once, then up to six. They are of the songs, joins and limits as they were: when one of
// those changes, it is asked again; another order of the same songs is not another question.
(function(){
const SH=window.SHELL;if(!SH||!SH.mk)return;
SH.mixOrders=function({box,state,call,nameOf,mark,look,use,hear,hearing,close,readable}){
 const {mk,I}=SH,WORDS=[['easy','easy'],['works','works'],['rough','rough'],['off','off the beat']],SURE='How well the transitions fit, by key, tempo and how the two songs meet. It can’t hear whether two styles go together.';
 let on=false,N=0,ANS=null,err='',more=false,LIST=[],pointed=-1,timer=0;   // ANS: {key, mine: the order it was asked with, orders, notes}
 const same=(a,b)=>!!a&&!!b&&a+''===b+'',keyOf=s=>JSON.stringify([[...s.songs,...s.aside].sort((a,b)=>a-b),s.joins,s.limits,s.apart,...(s.pins?[s.pins]:[])]);
 box.innerHTML=`<div class="mt-ah"><b>Orders, best first</b><span class="sh-sp"></span><button data-mt="orders" class="mt-ic" title="Close" aria-label="Close">${I.x}</button></div><p class="mt-osure">${SURE} A few points apart mean nothing.</p><div class="mt-ol" role="list"></div><p class="mt-onote" role="status"></p>`;
 const $l=box.querySelector('.mt-ol'),$n=box.querySelector('.mt-onote');
 const words=w=>WORDS.filter(([k])=>w&&w[k]).map(([k,t])=>`${w[k]} ${t}`).join(', ');
 // the tempo from the first song to the last, as a line (a song with no beat leaves a gap)
 function line(t){const v=(t||[]).map(x=>x[1]),has=v.filter(x=>x!=null);if(has.length<2)return '<span></span>';const lo=Math.min(...has),hi=Math.max(...has),R=Math.max(hi-lo,3),X=i=>2+i*(96/(v.length-1)),Y=b=>20-(b-(lo+hi)/2+R/2)/R*16;let d='',pen=false;
  v.forEach((b,i)=>{if(b==null){pen=false;return}d+=`${pen?'L':'M'}${X(i).toFixed(1)} ${Y(b).toFixed(1)}`;pen=true});
  return `<span class="mt-obpm" title="The tempo, song by song: ${Math.round(lo)} to ${Math.round(hi)} bpm"><svg viewBox="0 0 100 24" width="100" height="24" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/></svg></span>`}
 const upper=t=>t?t[0].toUpperCase()+t.slice(1):'';
 function row(o,i){const now=same(o.songs,state().songs),w=o.weakest,title=o.mine?'Yours, as it was':upper(o.say)||'Another order';
  return `<div class="mt-ord${now?' mt-onow':''}" role="listitem" data-o="${i}"><button class="mt-ouse" data-ouse="${i}" ${now?'aria-current="true"':''} title="${now?'The order in use':'Use this order. Undo takes it back'}"><span class="mt-ofit"><b>${o.fit??'–'}</b><em>Fit</em></span><span class="mt-osay"><b>${esc(o.mine&&now?'Yours, as it is':title)}</b><span>${esc(words(o.words))}${o.suggested?' · what Suggest an order gives':''}</span></span>${line(o.tempos)}<span class="mt-ogo">${now?'In use':'Use'}</span></button>
<button class="mt-ohear" data-ohear="${i}" ${w?'':'disabled'} title="${w?esc(`Its weakest transition: ${nameOf(w.a).title} into ${nameOf(w.b).title}${w.say?`. ${upper(w.say)}`:''}`):''}"><span class="mt-play">${I.play}${I.stop}<i class="mt-spin"></i></span><span>${w?`Hear its weakest: ${mark(w.word)}`:''}</span></button></div>`}
 function draw(){if(!on)return;const f=document.activeElement,k=$l.contains(f)&&(f.dataset.ouse!=null?`[data-ouse="${f.dataset.ouse}"]`:`[data-ohear="${f.dataset.ohear}"]`);
  LIST=ANS?[ANS.mine,...ANS.orders.filter(o=>!same(o.songs,ANS.mine.songs))]:[];const had=ANS&&ANS.orders.find(o=>same(o.songs,ANS.mine.songs));if(had&&had.suggested)LIST[0]={...LIST[0],suggested:true};
  $l.innerHTML=LIST.map(row).join('');$n.textContent=err||(more?'Looking for more orders':!ANS?'Working out the orders':[...(ANS.notes||[]).map(upper),LIST.length<2&&!(ANS.notes||[]).length?'No other order of these songs fits about as well':''].filter(Boolean).join('. '));
  marks();if(k){const e=$l.querySelector(k);if(e)e.focus({preventScroll:true})}}
 function marks(){const h=hearing();$l.querySelectorAll('.mt-ord').forEach(r=>{const o=LIST[+r.dataset.o],s=h&&o&&h.order===o.songs+''?h.s:'';r.classList.toggle('mt-on',s==='play');r.classList.toggle('mt-wait',s==='wait')})}
 async function ask(){const st=state(),n=++N,key=keyOf(st);clearTimeout(timer);err='';point(-1);
  const mine=now=>({...now,songs:[...st.songs],aside:[...st.aside],mine:true}),take=r=>{ANS={key,mine:mine(r.now||{}),orders:r.orders||[],notes:r.notes||[]};draw()};
  if(!readable()){ANS=null;err='Two songs that have been read are needed to compare orders';more=false;draw();return}
  if(!ANS||ANS.key!==key)ANS=null;more=true;draw();
  try{const one=await call('orders',{state:st,n:1});if(n!==N)return;take(one);const all=await call('orders',{state:st,n:6});if(n!==N)return;more=false;take(all)}
  catch(e){if(n!==N)return;more=false;err=e.message;draw()}}
 // the song or the limits changed under it: another question, asked once they rest
 function news(){if(!on)return;if(ANS&&ANS.key===keyOf(state())){draw();return}clearTimeout(timer);timer=setTimeout(()=>{if(on&&!(ANS&&ANS.key===keyOf(state())))ask()},400)}
 // the fewest songs that have to go to another place to make b of a: all but the longest run that keeps its order
 function moved(a,b){const at=new Map(a.map((x,i)=>[x,i])),l=b.filter(x=>at.has(x)),best=l.map(()=>1),from=l.map(()=>-1);let z=0;for(let i=0;i<l.length;i++){for(let j=0;j<i;j++)if(at.get(l[j])<at.get(l[i])&&best[j]+1>best[i]){best[i]=best[j]+1;from[i]=j}if(best[i]>best[z])z=i}
  const stay=new Set();if(l.length)for(let i=z;i>=0;i=from[i])stay.add(l[i]);return new Set(b.filter(x=>!stay.has(x)))}
 function point(i){if(i===pointed)return;pointed=i;const o=LIST[i];look(o&&!same(o.songs,state().songs)?{songs:o.songs,aside:o.aside,moved:moved(state().songs,o.songs)}:null)}
 const at=e=>{const r=e.target.closest('.mt-ord');return r?+r.dataset.o:-1};
 $l.addEventListener('pointerover',e=>point(at(e)));$l.addEventListener('pointerleave',()=>point(-1));$l.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible'))point(at(e))});box.addEventListener('focusout',e=>{if(!box.contains(e.relatedTarget))point(-1)});
 $l.addEventListener('click',e=>{const u=e.target.closest('[data-ouse]'),h=e.target.closest('[data-ohear]');if(h){hear(LIST[+h.dataset.ohear]);return}if(!u)return;const o=LIST[+u.dataset.ouse];if(same(o.songs,state().songs))return;pointed=-1;look(null);use(o);draw()});
 box.addEventListener('keydown',e=>{const d={ArrowDown:1,ArrowUp:-1}[e.key];if(!d)return;const l=[...$l.querySelectorAll('.mt-ouse')],r=document.activeElement.closest('.mt-ord'),n=l[r?Math.max(0,Math.min(l.length-1,+r.dataset.o+d)):0];if(n)n.focus()});
 return {SURE,marks,news,moved,get on(){return on},get list(){return LIST},get busy(){return more},open(x){if(x===on)return;on=x;box.hidden=!on;if(on)ask();else{N++;clearTimeout(timer);point(-1)}}}};
})();
