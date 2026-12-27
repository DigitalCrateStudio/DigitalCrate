// "Lead only": a Vocals track plays its song's lead singer alone, backing voices and most of the reverb taken out (p.lead, off unless set). It is the
// file a Vocal Chopper sings from (mix/vclean.py). While a song has none yet the track goes on with the voice as it is and says so, with the button
// and the line of mx-cleannow.js; once it is made it takes the voice's place, without a gap.
//
// A render says how it stands (api/stems/render {.., lead: true}), kept in p._lead: 'pending' it is still to come, 'failed' it can't be made (both: what
// sounds is the voice as it is), 'quiet' the lead is hardly heard in this loop, 'on'. Anything that asks for a stem's loop adds of(p, stem).
(window.MASHUP=window.MASHUP||{}).lead=function({MX,api,role,sync,draw}){
 const POLL=10000;   // (as a chopper's: also how the server knows that the track stays in the mix)
 const is=(id,p)=>!!p&&p.track!=null&&!p.bounce&&!p.sample&&role(id)==='vocals';   // a track that can
 const on=(id,p)=>is(id,p)&&p.lead===true;
 const says=r=>r.lead_pending?'pending':r.lead_failed?'failed':r.lead_quiet?'quiet':'on';
 // the song's lead asked for every POLL ms until it is there (or can't be made), while alive(); then go()
 function when(track,alive,go){const t=setTimeout(async()=>{if(!alive())return;let r=null;try{r=await api('api/stems/cleaned',{loops:[{track}],away:document.hidden})}catch(e){}if(!alive())return;if(!r||r.pending)when(track,alive,go);else go()},MX.leadPollMs||POLL)}
 // what the last render said of it; while it is to come: its loop rendered again once it is there, which takes the old one's place as it plays
 function took(id,p,say){p._lead=on(id,p)?say||'on':null;const n=p._leadN=(p._leadN||0)+1;if(p._lead==='pending')when(p.track,()=>MX.slots[id]===p&&p._leadN===n&&on(id,p),()=>{p._key=null;sync()})}
 const cleaning=id=>{const p=MX.slots[id];if(on(id,p)&&p._lead==='failed')took(id,p,'pending')};   // (asked for again with the button)
 const WHAT='play the lead singer alone: backing voices and most of the reverb taken out (made once a song: until then it plays as it is)';
 const menu=(id,p)=>is(id,p)?`<button type="button" data-mxlead="${id}" role="menuitemcheckbox" aria-checked="${p.lead===true}" title="${WHAT}">Lead only</button>`:'';
 const note=(id,p)=>on(id,p)&&p._lead==='quiet'?'<div class="vcclean" role="status">Hardly any lead singer in these bars, only backing voices: choose other bars, or turn Lead only off</div>':'';
 return {is,on,says,when,took,cleaning,menu,note,WHAT}};
