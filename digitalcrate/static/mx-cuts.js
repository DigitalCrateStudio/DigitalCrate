// Shorter cuts of a vocal one-shot: pieces of one to four of its words, for Explore and Vary across snapshots. Where the words are is the
// server's (mix/words.py); which pieces are worth hearing is chosen here, and that is pure (of).
//
// A cut begins just before a word that starts from quiet, and ends where its last word has died away, never where the voice goes on or
// glides. Best: one that ends on a held note, two or three words, or one held note alone. Only the trim changes, and the fades where
// they are shorter than a cut needs; a piece fitted to a length keeps the speed it has.
(window.MASHUP=window.MASHUP||{}).cuts=function({api}){
 const HELD=.35,MOST=4,IN=4,OUT=30;  // HELD: s, a held note; IN, OUT: ms, the shortest fades
 const LEADS=new Set('a an the my your his her its our their of to in on at for from with and or but if as so that i you we they is are was be'.split(' '));  // (known words that lead to another: a cut seldom ends on one)
 const ASK=new Map();                // {sample: {words, secs} | null, or the promise of it}
 const known=s=>{const x=ASK.get(s);return x&&!x.then?x:null};
 function words(s){if(!ASK.has(s)){const ask=api('api/stems/words',{sample:s}).then(r=>{ASK.set(s,r);return r},e=>{ASK.delete(s);throw e});ASK.set(s,ask)}return Promise.resolve(ASK.get(s))}
 const count=['','one','two','three','four'],nice=n=>count[n]||n;
 // what a cut of words i to j is called: by its words where all are known, else by its place in what is heard now
 function called(L,i,j){const c=L.slice(i,j+1),held=c[c.length-1].held>=HELD,all=c.every(w=>w.text),end=j===L.length-1;if(all){const t=c.map(w=>w.text).join(' ').replace(/[,.;:]+$/,'');return `“${t.length>30?t.slice(0,29).trim()+'…':t}”`}
  if(i===j)return held?(L.slice(j+1).some(w=>w.held>=HELD)?'A held note':'The last held note'):!i?'The first word':end?'The last word':`Word ${i+1}`;
  return !i?`The first ${nice(c.length)} words`:end?`The last ${nice(c.length)} words`:`Words ${i+1} to ${j+1}`}
 // part: the one-shot as saved; W: the server's answer; avoid: parts shown already -> {ideas: [{id, move: 'cut', name, say, part}], why}
 function of(part,W,{seed=1,avoid=[]}={}){const none=why=>({ideas:[],why}),now=part.trim||[0,1],mid=w=>(w.a+w.b)/2,L=(W&&W.words||[]).filter(w=>mid(w)>=now[0]&&mid(w)<=now[1]);
  if(!L.length)return none('No words were found in it.');if(L.length===1)return none('It is one word already.');
  const rnd=window.STEPGEN.rng((Math.imul(seed,7919)^0x2F6E2B1)>>>0),key=t=>t.map(x=>x.toFixed(4)).join(),had=new Set(avoid.map(p=>key(p.trim||[0,1]))),all=[];
  L.forEach((w,i)=>{for(let j=i;j<Math.min(L.length,i+MOST);j++){const e=L[j],n=j-i+1,secs=(e.tail-w.a)*W.secs,held=e.held>=HELD;
   if(n===L.length||i&&!w.into||j<L.length-1&&!e.out||secs<.15||(e.tail-w.a)>.9*(now[1]-now[0])||had.has(key([w.a,e.tail])))continue;
   all.push({i,j,n,secs,held,w:(held?1.3:0)-(LEADS.has(String(e.text||'').toLowerCase().replace(/[^a-z']/g,''))?1.4:0)+[0,held?.4:-.6,.9,.8,.4][n]+(j===L.length-1?.2:0)+.9*rnd()})}});
  if(!all.length)return none(avoid.length?'Those are all the cuts that begin and end cleanly.':'Its words run into each other, so no cut would be clean.');
  all.sort((a,b)=>b.w-a.w);const out=[];
  all.forEach(c=>{if(out.length<3&&out.every(o=>{const both=Math.max(0,Math.min(o.j,c.j)-Math.max(o.i,c.i)+1);return both/(o.n+c.n-both)<.6}))out.push(c)});
  return {ideas:out.map(c=>{const a=L[c.i].a,b=L[c.j].tail,p=JSON.parse(JSON.stringify(part)),s=x=>x.toFixed(1);p.trim=[a,b];p.fin=Math.max(p.fin||0,IN);p.fout=Math.max(p.fout||0,OUT);if(p.warp)p.warp=+(p.warp*(b-a)/(now[1]-now[0])).toFixed(3);
    return {id:`cut-${c.i}-${c.j}`,move:'cut',name:called(L,c.i,c.j),say:`${s(c.secs)} of its ${s((now[1]-now[0])*W.secs)} seconds.${c.held?` It ends on a note held for ${s(L[c.j].held)}.`:''} Everything else stays.`,part:p}}),
   why:out.length<3?`Only ${nice(out.length)} cut${out.length===1?'':'s'} would begin and end cleanly.`:null}}
 return {words,known,of,HELD};
};
