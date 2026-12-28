// The Mixtape as an Ableton Live set (mixtape.js has the rest of it; the server writes it: POST /api/mixtape/set). "Ableton…" first says what comes: how
// big it is, where it goes, and which joins will sound a little different in Live. Then it is written in the background, with how far it is and Stop on the same
// button, as saving as audio has them; the page can be used meanwhile, and closed. An earlier set of the same name is never written over.
(function(){
const SH=window.SHELL;if(!SH||!SH.mk)return;
SH.mixSet=function({state,call,nameOf,styleOf,say,draw}){
 const {mk,I}=SH,FEW=5,GO='Write the Live set',upper=t=>t?t[0].toUpperCase()+t.slice(1):'',size=mb=>mb>=1000?`${(mb/1000).toFixed(1)} GB`:`${Math.max(1,Math.round(mb))} MB`;
 const box=mk(`<dialog class="mt-ldlg mt-card" aria-labelledby="mtlvt"><div class="mt-din"><div class="mt-ah"><b id="mtlvt">Ableton Live set</b><span class="sh-sp"></span><button data-lv="shut" class="mt-ic" title="Close" aria-label="Close">${I.x}</button></div><div class="mt-lvsay" role="status"></div><div class="mt-af"><span class="sh-sp"></span><button data-lv="shut">Cancel</button><button data-lv="go" class="sh-pri">${GO}</button></div></div></dialog>`),$=s=>box.querySelector(s);
 let NOW=null,timer=0,n=0,asked=0;   // NOW: {id, done, of} while one is written
 const joins=l=>`<p>${l.length===1?'One join sounds':`${l.length} joins sound`} a little different in Live:</p><ul>${l.slice(0,FEW).map(j=>`<li><b>${esc(nameOf(j.a).title)} into ${esc(nameOf(j.b).title)}</b> (${esc(styleOf(j.blend))}): ${esc(j.why)}</li>`).join('')}</ul>${l.length>FEW?`<p>and ${l.length-FEW} more</p>`:''}<p>How ${l.length===1?'it sounds':'they sound'} here is on the muted track <b>As heard</b>: solo it to compare.</p>`;
 async function open(){const me=++asked,go=$('[data-lv=go]');go.hidden=false;go.disabled=true;$('.mt-lvsay').innerHTML='<p>Working out what it comes to</p>';box.showModal();
  try{const r=await call('set',{state:state(),look:true});if(me!==asked)return;$('.mt-lvsay').innerHTML=`<p>A track per song, and one for each part of it where a join is made of parts. Tempo, fades, filters and echoes stay editable.</p>${(r.plain||[]).length?joins(r.plain):''}<p class="mt-lvto">About ${size(r.mb)}, in <span>${esc(r.folder)}</span></p>`;go.disabled=false;go.focus()}
  catch(e){if(me!==asked)return;go.hidden=true;$('.mt-lvsay').innerHTML=`<p>${esc(/[.!?]$/.test(e.message)?e.message:e.message+'.')}</p>`}}
 const shut=()=>{asked++;if(box.open)box.close()};
 async function write(){shut();try{NOW=await call('set',{state:state()},true);look()}catch(e){say(upper(e.message),[['OK',()=>say('')]],true)}draw()}
 async function stop(){try{await call('set',{stop:true},true)}catch(e){}look()}
 // how far it is, until it is done. first: the page has just opened: one that ended before is no news
 async function look(first){clearTimeout(timer);const me=++n;let r;try{r=await call('set')}catch(e){r=NOW}if(me!==n)return;
  if(!r||!r.id||first&&(r.made||r.fault)){NOW=null;return}NOW=r.made||r.fault?null:r;
  if(r.made)done(r.made);else if(r.fault==='stopped')toast('Stopped. No Live set was made');else if(r.fault)say(`The Live set could not be written: ${r.fault}.`,[['Try again',()=>{say('');open()}],['OK',()=>say('')]],true);
  draw();if(NOW)timer=setTimeout(look,1000)}
 // (named by its folder: a second one of the same name is told from the first by that)
 function done(m){say([`“${m.dest.split('/').pop()}” is written, ${size(m.mb)}, and Finder shows it.`,m.turned_down<0?`It is turned down by ${Math.abs(m.turned_down).toFixed(1)} dB so that nothing clips; the level is on the Main track.`:'','If you move a song in Live, its clips and fades come along, but the tempo stays where it is.'].filter(Boolean).join(' '),[['OK',()=>say('')]])}
 box.addEventListener('click',e=>{const b=e.target.closest('[data-lv]');if(b){if(b.dataset.lv==='shut')shut();else if(!b.disabled)write()}else if(e.target===box)shut()});
 box.addEventListener('close',()=>{asked++});
 return {box,press:()=>NOW?stop():open(),shut,look,get open(){return box.open},get now(){return NOW},get label(){return NOW?`Writing ${Math.min(NOW.done+1,NOW.of)} of ${NOW.of}: stop`:'Ableton…'}}};
})();
