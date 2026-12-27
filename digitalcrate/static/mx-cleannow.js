// "Clean these voices now": a Vocal Chopper plays its songs' lead vocal alone, its reverb taken off, once that is made; it is made by itself when
// nothing has played for a while. This is for someone who doesn't want to wait: under the chopper's voices, and in its ⋯; and so for a Vocals track that
// plays the lead only (mx-lead.js). Where nothing is left to
// clean there is nothing to see.
//
// The server says how things stand (POST api/stems/cleannow {tracks}: mix/vclean.py), asked every POLL ms while there is something to say and it can be
// seen. One line of its own in the page, changed in place: the tracks are never drawn again for it. The cleaned voice comes in by itself (vcCleanPoll).
(window.MASHUP=window.MASHUP||{}).cleanNow=function({MX,api,L,skIsVC,lead}){
 const POLL=5000,NOW=new Map();   // NOW {track id: {key: its songs, a: the last answer, err: why it was refused, busy: a press on its way}}
 const songs=(id,p)=>lead.on(id,p)?[+p.track]:skIsVC(p)&&p.clean!==false?[...new Set((p.loops||[]).filter(l=>l.track!=null&&!l.bounce).map(l=>+l.track))]:[];
 const min=s=>s<5400?`about ${Math.max(1,Math.round(s/60))} min`:`about ${Math.round(s/3600)} hours`,these=n=>n===1?'this voice':`these ${n} voices`;
 const nameOf=(p,t)=>{const l=(p.loops||[p]).find(l=>+l.track===t)||{};return l.title?`“${l.title}”`:'One of them'};
 // what there is to say of a chopper: {go: how many can be cleaned, takes, left: how many of its own are on their way, secs, waits, failed}, or null
 function about(id){const p=MX.slots[id],n=NOW.get(id),own=songs(id,p);if(!n||!n.a||n.key!==own.join()||!own.length)return null;const a=n.a,mine=l=>(l||[]).filter(t=>own.includes(+t));
  const x={go:mine(a.todo).length,takes:a.takes,left:mine(a.left).length,all:(a.left||[]).length,secs:a.secs,waits:a.waits,failed:mine(a.failed),err:n.err||'',busy:!!n.busy};return x.go||x.left||x.err?x:null}
 const goes=x=>x.waits==='playing'?'Cleaning waits until the mix stops':x.waits==='memory'?'Cleaning waits for free memory':`Cleaning ${these(x.left)}, ${min(x.secs)} left`;
 const WHY='The lead vocal alone, its reverb taken off. It is also done by itself, once nothing has played for a while';
 function line(id){const x=about(id),p=MX.slots[id];if(!x)return '';
  return (x.left?`<span role="status">${goes(x)}</span><button type="button" class="tbtn" data-cnstop="${id}" data-xk="cn:s:${id}" title="Stop cleaning. What is done already is kept">Stop</button>`
   :x.go?`<button type="button" class="tbtn" data-cngo="${id}" data-xk="cn:g:${id}" title="${WHY}" ${x.busy?'disabled':''}>Clean ${these(x.go)} now</button><span>${p.lead?`Lead only needs ${min(x.takes)} for this song${x.failed.length?'':': until then the voice plays as it is'}`:min(x.takes)}</span>`:'')
   +(p.lead&&x.left?'<span>Until then the voice plays as it is</span>':'')+(x.err?`<span class="cnwhy" role="alert">${esc(x.err)}</span>`:x.failed.length?`<span class="cnwhy">${esc(nameOf(p,x.failed[0]))} couldn’t be cleaned, so it plays as it is</span>`:'')}
 // the line under the voices, and the entry in ⋯
 const html=(id,p)=>{look(id,p);const h=line(id);return `<div class="vcclean" data-cn="${id}"${h?'':' hidden'}>${h}</div>`};
 const menu=(id,p)=>{const x=about(id);return !x||!x.left&&!x.go?'':x.left?`<button type="button" data-cnstop="${id}">Stop cleaning (${x.waits?'waiting':min(x.secs)+' left'})</button>`:`<button type="button" data-cngo="${id}" title="${WHY}">Clean ${these(x.go)} now (${min(x.takes)})</button>`};
 function paint(id){const h=line(id);L.querySelectorAll(`[data-cn="${CSS.escape(id)}"]`).forEach(e=>{if(e._h===h)return;const on=e.contains(document.activeElement);e._h=h;e.innerHTML=h;e.hidden=!h;if(on){const b=e.querySelector('button');if(b)b.focus({preventScroll:true})}})}
 // asked when a chopper has other songs than before, and again and again while there is something to say
 let timer=0;
 function look(id,p){const key=songs(id,p).join(),n=NOW.get(id);if(n&&n.key===key)return;NOW.set(id,{key,a:null});if(key)setTimeout(()=>ask(id),0)}
 async function ask(id,more){const n=NOW.get(id);if(!n||!n.key||n.busy&&!more)return;more=more||{};   // (a press is answered before anything else is asked)
  const nth=n.nth=(n.nth||0)+1;
  try{const a=await api('api/stems/cleannow',{tracks:n.key.split(',').map(Number),...more});if(NOW.get(id)!==n||nth!==n.nth)return;n.a=a;if(more.go)lead.cleaning(id);if(more.go||more.stop||(a.left||[]).length)n.err=''}
  catch(e){if(NOW.get(id)!==n||nth!==n.nth)return;if(more.go)n.err=e.message;else if(!more.stop)n.a=null}   // (a server from before it: nothing to see)
  n.busy=false;paint(id);again()}
 function again(){clearTimeout(timer);timer=setTimeout(()=>{NOW.forEach((n,id)=>{if(!MX.slots[id])NOW.delete(id)});const l=[...NOW.keys()].filter(id=>about(id));if(!l.length)return;if(document.hidden||st.tab!=='M'){again();return}l.forEach(id=>ask(id))},MX.cleanPollMs||POLL)}
 L.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-cngo],[data-cnstop]');if(!b||b.disabled)return;const go=b.dataset.cngo!=null,id=b.dataset.cngo||b.dataset.cnstop,n=NOW.get(id);if(!n)return;n.err='';n.busy=true;paint(id);ask(id,go?{go:true}:{stop:true})});
 return {html,menu,about,ask}};
