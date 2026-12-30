// The renders a one-shot needs besides its own sample: its pitch areas', each shifted by the server, and, for a piece that is only being heard
// (a shorter cut in Explore), all of that piece's. A part of the Mashup in a file of its own: studio.js calls MASHUP.areas(hooks).
(window.MASHUP=window.MASHUP||{}).areas=function({MX,TR,api,decode,osTrim}){
 // a warped track's pitch areas: one render a distinct shift (the server keeps them), in p.wbufs[semis]; until one has
 // come, its hits play the track's own render faster or slower (osPlay)
 // a track that isn't warped: an area's shift is rendered too, of the piece you trimmed it to at its own length (the
 // warp render with nothing to stretch), in p.abufs[semis], so the area changes the pitch and not the timing; until it
 // has come, the area plays tape-style (faster or slower)
 // what one area's render is asked with (warped: at the length you set)
 const areaAsk=(p,dry,key,bpm,r)=>{const trim=osTrim(p);return {sample:p.sample,key:key||null,trim,beats:p.warp||(trim[1]-trim[0])*dry.duration*bpm/60,bpm,semis:p.warp?TR.semis(p.off||0,p)+r:r}};
 const areaAsks=(p,dry,key,bpm)=>[...new Set((p.pr||[]).map(x=>x[2]))].map(r=>areaAsk(p,dry,key,bpm,r));
 async function shiftAreas(p,dry,key,bpm,owns){const rs=[...new Set((p.pr||[]).map(x=>x[2]))],trim=osTrim(p);
  if(!rs.length||!dry){p.abufs=null;return}
  const W=p.abufs||(p.abufs={}),want=r=>[p.sample,key,...trim.map(t=>t.toFixed(5)),bpm,r].join('|');
  Object.keys(W).forEach(r=>{if(!rs.includes(+r)||W[r].want!==want(+r))delete W[r]});
  // (superseded: no more renders of the old part; one already asked for is kept when it comes, as it is the render its
  // want names: dropped, its place would stay empty and the area play tape-style for good)
  for(const r of rs){if(!owns())return;if(W[r])continue;const w=W[r]={want:want(r),buf:null};
   try{const x=await api('api/stems/oswarp',areaAsk(p,dry,key,bpm,r));const buf=await decode(url(x.url));if(W[r]===w)w.buf=buf}
   catch(e){if(W[r]===w)delete W[r]}}}
 async function warpAreas(p,key,bpm,owns){const rs=[...new Set((p.pr||[]).map(x=>x[2]))],W=p.wbufs||(p.wbufs={}),trim=osTrim(p);
  const want=r=>[p.sample,key,...trim.map(t=>t.toFixed(5)),p.warp,bpm,TR.semis(p.off||0,p)+r].join('|');
  Object.keys(W).forEach(r=>{if(!rs.includes(+r)||W[r].want!==want(+r))delete W[r]});
  for(const r of rs){if(!owns())return;if(W[r])continue;const w=W[r]={want:want(r),buf:null};
   try{const x=await api('api/stems/oswarp',{sample:p.sample,key:key||null,trim,beats:p.warp,bpm,semis:TR.semis(p.off||0,p)+r});const buf=await decode(url(x.url));if(W[r]===w)w.buf=buf}
   catch(e){if(W[r]===w)delete W[r]}}}
 // the renders a one-shot with another trim needs to be heard (warped, or with pitch areas), or null: static/mx-explore.js
 async function shotAudio(q,dry){if(!q.warp&&!(q.pr||[]).length||!dry)return null;const p={...q,wbufs:null,abufs:null},key=MX.key||(MX.info||{}).key||'',bpm=MX.bpm,own=()=>true;
  if(!p.warp){await shiftAreas(p,dry,key,bpm,own);return {abufs:p.abufs}}
  const r=await api('api/stems/oswarp',{sample:p.sample,key:key||null,trim:osTrim(p),beats:p.warp,bpm,semis:TR.semis(p.off||0,p)});p.wbuf=await decode(url(r.url));await warpAreas(p,key,bpm,own);return {wbuf:p.wbuf,wbufs:p.wbufs}}
 return {shiftAreas,warpAreas,shotAudio,areaAsks};
};
