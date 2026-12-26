// The other frame's views and places: Songs, Crate, Map and Kept in the Library; Sketches; Import, Check a mix, Settings.
// shell.js loads this. Each is still drawn by the page's own code (or is one of the app's other pages, shown inside); here
// what was drawn is put in order: a heading and a line on what it is, the things themselves, and what to do with them.
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH)return;
const {mk,I,wv,what,from,dot,short,clean,upper,openMenu,closeMenu,fire,words,place,placeOf,listBar,subBar,searchBox,ways,sortP,sortWrap,viewBtn,attic,tray,cols}=SH,B=document.body,L=$('list');
const n1=(n,w)=>`${(+n).toLocaleString()} ${w}${+n===1?'':'s'}`;
const once=(e,k)=>{if(!e||e['sh_'+k])return false;e['sh_'+k]=true;return true};
const set=(e,t)=>{if(e&&e.textContent!==t)e.textContent=t};
const html=(e,h)=>{if(e&&e.shH!==h){e.shH=h;e.innerHTML=h}};
// the frame's words for the page's marks: a star keeps, a cross hides
const SAY=[[/A ★ or ✕ on these/g,'Keep or Hide on these'],[/★ and ✕ train/g,'Keep and Hide train'],[/★ and ✕ samples/g,'Keep and hide samples'],[/\(★, ✕, listening\)/g,'(kept, hidden, listened to)'],[/Stars and ✕ always win/g,'Keeping and hiding always win'],[/whenever you star, ✕ or play/g,'whenever you keep, hide or play'],
 [/★ favorites?/gi,'kept samples'],[/✕ not for me/g,'hidden'],[/✕ samples/g,'Hidden samples'],[/marked ✕/g,'hid'],[/while starring/g,'while keeping'],[/starring more/g,'keeping more'],[/\bstar a few\b/gi,'keep a few'],[/\bStar about\b/g,'Keep about'],[/your stars come/gi,'your kept samples come'],[/\bstarred\b/g,'kept'],[/\bstar\b/g,'keep'],
 [/one of the group's favorites/g,'one the group kept'],[/your favorite\b/g,'a sample you kept'],[/\bfavorites\b/g,'kept samples'],[/\bFavorites\b/g,'Kept samples'],[/\bfavorite\b/g,'kept sample'],[/\bmaster check\b/gi,'Check a mix'],[/✕/g,'hidden'],[/★/g,'kept'],[/👍/g,'liked'],[/👎/g,'disliked'],[/📁/g,'Collection'],[/⚙ /g,'']];
const say=root=>{const w=(root.ownerDocument||document).createTreeWalker(root,NodeFilter.SHOW_TEXT),l=[];while(w.nextNode())l.push(w.currentNode);
 l.forEach(n=>{if(n.parentElement.closest('button,code,pre,script,style,.sh-raw'))return;let t=n.nodeValue;if(!/[★✕👍👎📁⚙]|star|avorite|aster check/i.test(t))return;SAY.forEach(([a,b])=>t=t.replace(a,b));if(t!==n.nodeValue)n.nodeValue=t})};
// a choice of words the page draws as a row of buttons, as one menu
function menuOf(label,box,btns,{on='on',notes={},name}={}){const nm=b=>name?name(b):upper(clean(b.textContent)),b=mk(`<button type="button" class="sh-pick" aria-haspopup="menu">${label?`<span class="sh-lb">${esc(label)}</span>`:''}<b></b>${I.down}</button>`);
 b.shSay=()=>set(b.querySelector('b'),nm(btns().find(x=>x.classList.contains(on))||btns()[0]));b.shSay();
 b.onclick=e=>{e.preventDefault();e.stopPropagation();openMenu(b,btns().map(x=>({t:nm(x),note:notes[nm(x)]||'',on:x.classList.contains(on),act:()=>{x.click();b.shSay()}})),{cls:Object.keys(notes).length?'sh-wide':''})};
 btns().forEach(x=>{x.classList.add('sh-real');x.shProxy=b});return b}

// ================= the list bar, for the view it is over =================
// the categories stay in the bar: over the crate they are what it is made of, over the songs they lead to the list
const catTab=(v,on)=>{const n=S.reduce((a,s,i)=>a+(!v||s[F.cat]===v?1:0),0);return `<button data-shcat="${esc(v)}" class="${on?'on':''}" title="${esc(v||'every category')}">${v?`<i style="background:${col(v)}"></i>`:''}${esc(v?short(v):'All')}<span class="n">${n.toLocaleString()}</span></button>`};
const cats2=mk('<div class="cattabs sh-cats2" hidden></div>');$('cats').after(cats2);
const mixNow=()=>{try{const m=JSON.parse(localStorage.getItem('atlasCrateMix')||'[]');return Array.isArray(m)?m:[]}catch(e){return []}};
cats2.addEventListener('click',e=>{const b=e.target.closest('[data-shcat]');if(!b)return;const v=b.dataset.shcat;
 if(st.tab==='C'){const m=mixNow(),many=e.metaKey||e.ctrlKey,t=L.querySelector(`[data-crmix="${CSS.escape(v)}"]`);if(!t)return;
  if(v&&!many&&!(m.length===1&&m[0]===v))try{localStorage.setItem('atlasCrateMix','[]')}catch(x){}
  t.click();return}
 st.cats.clear();st.subs.clear();if(v)st.cats.add(v);C.setTab('S')});
// the songs' own order, beside the list's: newest first is the page's list of what was processed last
const songSort=mk(`<button class="sh-pick" aria-haspopup="menu" hidden><span class="sh-lb">Sort</span><b></b>${I.down}</button>`);sortWrap.append(songSort);
songSort.onclick=()=>openMenu(songSort,[['az','A–Z',''],['n','Most samples',''],['new','Newest first','the songs you imported last']].map(([v,t,note])=>({t,note,on:v===(st.tab==='R'?'new':st.asort),act:()=>{if(v==='new'){$('tabR').click();return}st.asort=v;C.setTab('A')}})),{cls:'sh-wide'});
let listQ='',wasSongs=false;
// the field finds songs over the songs, samples elsewhere: each keeps its own words (changed before the list is drawn)
function swapWords(){const songs=st.tab==='A'||st.tab==='R';if(songs===wasSongs)return;wasSongs=songs;const f=$('search');if(songs){listQ=f.value;f.value=st.aq}else f.value=listQ}
function paintBar(){const t=st.tab,songs=t==='A'||t==='R',own=songs||t==='C'||t==='F';cats2.hidden=!own||placeOf()!=='library';
 if(own){const m=mixNow();html(cats2,['',...CATS.filter(c=>S.some(s=>s[F.cat]===c))].map(c=>catTab(c,t==='C'&&(c?m.includes(c):!m.length))).join(''))}
 songSort.hidden=!songs;sortP.classList.toggle('sh-gone',songs);set(songSort.querySelector('b'),t==='R'?'Newest first':st.asort==='n'?'Most samples':'A–Z');
 // a search by sound, by reference or for a track brings its own order
 const sb=$('sbanner'),by=!sb.hidden&&t==='S'?(/best fit/.test(sb.textContent)?'Best fit':'Closest'):'';sortP.shBy=by;sortP.disabled=!!by||t==='C'||t==='G';if(by)set(sortP.querySelector('b'),by);
 paintWays()}
{const sync=sortP.shSync;sortP.shSync=()=>{sync();const by=sortP.shBy;if(by){set(sortP.querySelector('b'),by);sortP.disabled=true}else if(st.tab==='C'||st.tab==='G')sortP.disabled=true}}
window.addEventListener('input',e=>{if(e.target.id!=='search'||st.tab!=='A'&&st.tab!=='R')return;e.stopImmediatePropagation();st.aq=e.target.value;if(st.tab==='A')renderArtists();else SH.soon()},true);

// ================= the search's four ways =================
const WAYS={words:['Search','Every word must match, in any order: artist, title, mood, instrument, category, genre, sung words or an id.'],
 sound:['Describe a sound','Describe it. A comma means and; -word pushes away from something. It matches timbre and mood, not key or tempo.'],
 ref:['Artist and title, a link, or a file path','The reference is only listened to: never sampled, never added. Results come from your library, without the cuts of the reference itself.'],
 my:['or paste the path of your bounce','Its key and tempo are detected and the library is ranked by what would fit: key, tempo for loops, and sound. The file is only listened to, then deleted. It is never added or sent anywhere.']};
let WAY='words';const refB=$('refbtn'),myB=$('mybtn'),refGo=refB.onclick,myGo=myB.onclick,sField=$('search');
const wayMsg=mk('<div class="sh-waymsg sh-m"></div>'),wayDrop=mk('<div class="sh-waydrop"></div>');ways.querySelector('p').before(wayDrop);ways.append(wayMsg);
// the page's own dialog for these two does the asking; it is made, never shown, and its message is written here
let asking=false;
function behind(open,k){if(modalEl.classList.contains('sh-hosting'))unhost();asking=true;open();modalEl.hidden=true;asking=false;const m=$(k==='ref'?'refMsg':'myMsg');wayMsg.replaceChildren(m);return m}
let passing=false;  // (the page's own click on By sound, let through)
function setWay(k){const f=sField;if(WAY===k)return;const snd=$('sndbtn').classList.contains('on');if((k==='sound')!==snd){passing=true;$('sndbtn').click();passing=false}WAY=k;wayDrop.replaceChildren();wayMsg.replaceChildren();
 if(k==='ref'||k==='my'){if(!SERVED){toast('needs the local server');WAY='words'}else{behind(k==='ref'?refGo:myGo,k);
  if(k==='my'){const d=$('mydrop'),i=$('myfile');d.replaceChildren(mk('<span>Drop a bounce of your track here</span>'),mk('<label for="myfile" class="sh-q">Choose a file</label>'),i);wayDrop.append(d)}}}
 f.focus();paintWays()}
function paintWays(){if(st.tab==='A'||st.tab==='R'){ways.hidden=true;if(sField.placeholder!=='Search artists and songs')sField.placeholder='Search artists and songs';return}
 const snd=$('sndbtn').classList.contains('on');if(snd!==(WAY==='sound')&&(snd||WAY==='sound'))WAY=snd?'sound':'words';
 [['words',ways.querySelector('[data-sh=words]')],['sound',$('sndbtn')],['ref',refB],['my',myB]].forEach(([k,b])=>b.classList.toggle('sh-on',WAY===k));
 const p=ways.querySelector('p');set(p,WAYS[WAY][1]);ways.querySelector('.sh-find').hidden=WAY==='words';if(sField.placeholder!==WAYS[WAY][0])sField.placeholder=WAYS[WAY][0]}
const openWays=()=>{if(st.tab==='A'||st.tab==='R')return;ways.hidden=false;searchBox.classList.add('sh-foc');paintWays()},shutWays=()=>{ways.hidden=true;searchBox.classList.remove('sh-foc');if(WAY==='ref'||WAY==='my'){WAY='words';sField.value=''}paintWays()};
searchBox.addEventListener('focusin',openWays);
searchBox.addEventListener('focusout',e=>{if(!asking&&!searchBox.contains(e.relatedTarget)&&document.hasFocus())shutWays()});  // (a file being chosen or dragged in takes the window's focus, not the field's)
document.addEventListener('pointerdown',e=>{if(!ways.hidden&&!searchBox.contains(e.target))shutWays()},true);
ways.addEventListener('mousedown',e=>{if(e.target.tagName!=='INPUT')e.preventDefault()});  // the field keeps the focus
function find(){const t=sField.value.trim();if(WAY==='sound'){fire2();return}if(!t)return;const k=WAY,inp=$(k==='ref'?'refIn':'myIn'),go=$(k==='ref'?'refGo':'myGo');if(!inp||!go){behind(k==='ref'?refGo:myGo,k)}
 $(k==='ref'?'refIn':'myIn').value=t;$(k==='ref'?'refGo':'myGo').click()}
// a reference or a track in the field is for the search, never words that narrow the list
{const _f=filtered;filtered=function(...a){if(WAY!=='ref'&&WAY!=='my')return _f.apply(this,a);const v=sField.value;sField.value='';try{return _f.apply(this,a)}finally{sField.value=v}}}
const fire2=()=>sField.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
ways.addEventListener('click',e=>{const b=e.target.closest('button');if(!b||passing)return;const k={sndbtn:'sound',refbtn:'ref',mybtn:'my'}[b.id]||(b.dataset.sh==='words'?'words':'');
 if(k){e.stopPropagation();if(b.id)e.preventDefault();setWay(k);return}if(b.dataset.sh==='find')find()},true);
refB.onclick=myB.onclick=null;
sField.addEventListener('keydown',e=>{if(e.key==='Enter'&&(WAY==='ref'||WAY==='my')){e.preventDefault();e.stopImmediatePropagation();find()}
 else if(e.key==='Enter'){if(WAY==='sound'){asked=!!sField.value.trim();hadS=''}else shutWays()}  // the answer is the list: the panel over it goes
 else if(e.key==='Escape'){e.stopPropagation();if(sField.value){sField.value='';fire(sField,'input')}else sField.blur()}},true);
// over a list by reference the field's own words do not filter it, so typing in it is for the next search only
sField.addEventListener('input',e=>{if(WAY==='ref'||WAY==='my')e.stopImmediatePropagation()},true);
let hadS='',asked=false;const waysDone=()=>{const l=$('sbanner').hidden?'':($('sbanner').querySelector('b')||{}).textContent||'';if(l!==hadS){hadS=l;if(l&&(WAY==='ref'||WAY==='my'||WAY==='sound'&&asked)){asked=false;shutWays();sField.blur()}}};
// why a result is there, after its name
function dressWhy(){L.querySelectorAll('.sh-row .meta[data-at]').forEach(m=>{const s=m.querySelector(':scope>span[style]');if(!s)return;const r=m.closest('.sh-row'),p=s.previousSibling;if(p&&p.nodeType===3&&p.nodeValue.trim()==='·')p.remove();s.removeAttribute('style');s.className='sh-tk';s.textContent=s.textContent.replace(' @ ',' at ');r.querySelector('.name').append(s)})}

// ================= Songs =================
const HEAD=(t,d,...r)=>`<div class="sh-hd"><b>${t}</b>${d?`<span class="sh-m">${d}</span>`:''}<span class="sh-sp"></span>${r.join('')}</div>`;
const when=t=>{const e=(D.tracks[t]||[])[0];return e?'imported '+new Date(e*1000).toLocaleString([],{day:'numeric',month:'short',hour:'numeric',minute:'2-digit'}):''};
function dressSongs(){const bar=L.querySelector('.artbar'),none=L.querySelector('.empty');if(bar&&once(bar,'d')){
  const N=ARTISTS.length,l=bar.querySelector('.letters');$('aq').shProxy=sField;$('asort').shProxy=songSort;$('aq').classList.add('sh-real');$('asort').classList.add('sh-real');
  bar.prepend(mk(`<span class="sh-m">${n1(N,'artist')} · ${n1(ARTISTS.reduce((a,x)=>a+x.tracks.length,0),'song')}</span>`));if(l)l.before(mk('<span class="sh-m">Jump to</span>'));
  L.append(mk('<p class="sh-note">A click on an artist, an album or a song lists its samples. One with drum hits also has a Drum Rack.</p>'))}
 L.querySelectorAll('.arow>.sub').forEach(s=>{if(/^1 samples/.test(s.textContent))s.textContent=s.textContent.replace('1 samples','1 sample')});
 if(none&&st.tab==='A')set(none,'No artist or song matches.');
 L.querySelectorAll('.song').forEach(r=>{const a=r.querySelector('[data-showt]'),s=r.querySelector(':scope>.sub');if(!once(r,'d')||!a)return;s.textContent=n1(s.textContent,'sample');{const w=when(a.dataset.showt);if(w)s.after(mk(`<span class="sh-m">${w}</span>`))}r.append(mk('<span class="sh-sp"></span>'),mk(`<button class="sh-show" data-showt="${a.dataset.showt}" data-tlabel="${esc(a.dataset.tlabel)}">Show its samples ${I.go}</button>`))});
 L.querySelectorAll('.rackb').forEach(b=>{if(once(b,'d'))b.innerHTML=`Drum Rack <em>${b.textContent.replace(/\D/g,'')}</em>`});
 L.querySelectorAll('.alb').forEach(a=>{if(once(a,'d')){const h=mk('<div class="sh-alb"></div>');a.prepend(h);while(h.nextSibling&&!(h.nextSibling.classList&&h.nextSibling.classList.contains('song')))h.append(h.nextSibling)}})}
// the songs you imported last
function dressRecent(){const q=st.aq.toLowerCase();if(!L.querySelector('.sh-newest')){L.prepend(mk('<div class="artbar sh-newest"><span class="sh-m">The songs you imported last</span></div>'));
  L.querySelectorAll('.row').forEach(r=>{const b=r.querySelector('[data-showt]'),t=b.dataset.showt,x=D.tracks[t];r.className='song sh-song';r.removeAttribute('style');r.innerHTML=`<a href="#" data-showt="${t}" data-tlabel="${esc((x[1]||'')+' — '+(x[2]||''))}">${esc(SH.named(x[1],x[2]||'untitled'))}</a><span class="sub">${n1(trk(t).length||trk(+t).length,'sample')}</span><span class="sh-m">${[when(t),esc(x[3]||'')].filter(Boolean).join(' · ')}</span><span class="sh-sp"></span><button class="sh-show" data-showt="${t}" data-tlabel="${esc((x[1]||'')+' — '+(x[2]||''))}">Show its samples ${I.go}</button>`})}
 L.querySelectorAll('.sh-song').forEach(r=>r.hidden=!!q&&!r.textContent.toLowerCase().includes(q))}

// ================= Crate =================
function dressCrate(){const k=L.querySelectorAll(':scope>.kit');if(!k.length||!once(k[0],'d'))return;const hq0=k[0].querySelector('.hq'),nw=$('crnew'),m=$('count').textContent.match(/(\d+)\/(\d+) rated/);
 const h=mk(HEAD('For you','what the taste model rates highest that you have not heard',m?`<span class="sh-m">${m[1]} of ${m[2]} rated today</span>`:''));h.append(...[hq0,nw].filter(Boolean));nw.textContent='New crate';k[0].querySelector('h3').replaceWith(h);h.after(cols.cloneNode(true));{const c=h.nextSibling;c.removeAttribute('id');c.hidden=false;c.querySelectorAll('button').forEach(b=>b.replaceWith(mk(`<span class="sh-r">${b.textContent}</span>`)))}
 if(k[1]){k[1].querySelector('h3').replaceWith(mk(HEAD('Wildcards','outside your usual, picked to teach the model fastest')));if(!k[1].querySelector('.sh-row'))k[1].append(mk('<p class="sh-note">None today.</p>'))}
 const n=L.querySelector(':scope>.hint');if(n){n.className='sh-note';n.removeAttribute('style');n.textContent='Keep and Hide train the taste model. A new crate appears each day, and a sample that was in one does not come back.'}}

// ================= Map =================
let MAPAT=null;
const near=i=>{const g=C.galNow(),me=g.pts.find(p=>p[0]===i);if(!me)return [];return g.pts.filter(p=>p[3]&&p[0]!==i).map(p=>[p[0],(p[1]-me[1])**2+(p[2]-me[2])**2]).sort((a,b)=>a[1]-b[1]).slice(0,8).map(p=>p[0])};
function dressMap(){const g=$('gal');if(!g)return;let side=L.querySelector('.sh-mapside');
 if(!side){side=mk('<div class="sh-mapside"><p class="sh-mapn"></p><div class="sh-mapo"></div><div class="sh-under" hidden></div><div class="sh-lb">Nearest on the map</div><div class="sh-nearl"></div><p class="sh-note">Wheel to zoom, drag to move, click to open the sample.</p></div>');L.append(side);MAPAT=null}
 const gl=$('gll'),hv=$('ghov'),n=C.galNow().pts.filter(p=>p[3]).length;
 if(hv&&gl.contains(hv)){const o=side.querySelector('.sh-mapo'),h=gl.querySelector('.hq'),a=hv.closest('label'),b=$('gtaste').closest('label');[a,b].forEach((l,k)=>{l.removeAttribute('style');l.childNodes.forEach(x=>{if(x.nodeType===3&&x.nodeValue.trim())x.nodeValue=['Hover to hear','Show taste'][k]})});o.replaceChildren(a,b,mk('<span class="sh-m">Kept samples are ringed</span>'),mk('<span class="sh-sp"></span>'));if(h)o.append(h);gl.replaceChildren();gl.hidden=true;paintNear(true)}
 else if(!gl.hidden&&/unavailable/.test(gl.textContent)&&once(gl,'d')){side.hidden=true;gl.textContent='The map needs more samples than this library has yet.'}
 set(side.querySelector('.sh-mapn'),`${n1(n,'sample')} by sound. Dots near each other sound alike; a cluster is a family of sounds.`)}
function paintNear(force){const side=L.querySelector('.sh-mapside');if(!side)return;const g=C.galNow(),i=g.at?g.at[0]:st.sel!=null?st.sel:MAPAT;const u=side.querySelector('.sh-under'),nl=side.querySelector('.sh-nearl');
 side.querySelector('.sh-lb').hidden=i==null;u.hidden=i==null||st.sel!=null;if(i==null||(i===MAPAT&&!force))return;MAPAT=i;const s=S[i];
 u.innerHTML=`<span class="sh-m">Under the pointer</span><div>${dot(s[F.cat])}<span class="sh-cat">${esc(short(s[F.cat]))}</span><b>${esc(what(i))}</b><span class="sh-m">${[s[F.cam]?`${s[F.cam]} ${s[F.key]}`:'no key',s[F.bpm]?s[F.bpm]+' bpm':'free'].join(' · ')}</span></div><span class="sh-m">${esc(from(i))}</span>${wv(i,560,44)}`;
 nl.innerHTML=near(i).map(j=>`<button class="sh-nr" data-shnear="${j}" title="open it">${wv(j,60,18)}<span>${dot(S[j][F.cat])}${esc(what(j))}</span><span class="sh-m">${esc(from(j))}</span></button>`).join('');SH.litGo()}
L.addEventListener('mousemove',e=>{if(st.tab==='G'&&e.target.id==='galc')requestAnimationFrame(()=>paintNear())});
L.addEventListener('click',e=>{const b=e.target.closest('[data-shnear]');if(!b)return;e.stopPropagation();const j=+b.dataset.shnear;select(j,'list');if(!players.has(j))toggle(j,null)},true);
let mapOpen=null;

// ================= Kept =================
function dressKept(){const v=L.querySelector(':scope>.chips [data-favview]');if(v)v.closest('.chips').hidden=true;
 const e=L.querySelector(':scope>.empty');if(e)set(e,'Nothing kept yet. The star on a row, or F, keeps a sample.');
 L.querySelectorAll('.row:not(.sh-row)').forEach(r=>r.classList.add('sh-vrow'));
 if(!e&&!L.querySelector(':scope>.sh-note')&&FAV.size)L.append(mk('<p class="sh-note">Also kept as files in SampleLibrary/Favorites. Sets made from these are in Sketches.</p>'))}

// ================= Sketches: one page, four sections =================
const SECS=[['kits','Kits','each starts from a vocal your taste model rates highly and adds samples from other songs that fit it'],['sets','Sets from Kept','kept samples grouped into sets where every pair fits: key, tempo, role and sound'],['saved','Saved sketches','the sketches you saved, and pairs you saved'],['cols','Collections','samples put aside for a project you have in mind']];
const sec=k=>document.getElementById('shsec-'+k),body=k=>document.getElementById('shsecb-'+k);
C.into=k=>st.tab==='K'?body(k):null;
const EMPTY={saved:'None yet. Save in the sketch (⌘S) and it is listed here.',cols:'None yet. Add a sample to one from Send, or press C while it plays.'};
function dressSketches(){if(!L.querySelector('.sh-secs')){const old=[...L.children],w=mk('<div class="sh-secs"></div>');
  SECS.forEach(([k,t,d])=>w.append(mk(`<section class="sh-sec" id="shsec-${k}">${HEAD(t,d)}<div id="shsecb-${k}"></div></section>`)));L.replaceChildren(w);
  body('kits').append(...old);body('saved').append(mk(`<p class="sh-note">${EMPTY.saved}</p>`));
  if(SERVED){C.renderSets();C.renderCollections()}}
 const late=L.querySelector(':scope>.kit');if(late)body('saved').replaceChildren(late);
 // kits
 const kb=body('kits'),hint=kb.querySelector(':scope>.hint'),head=k=>sec(k).firstElementChild;
 if(hint){const nw=$('kitnew');nw.textContent='New kits';if(/Loading/.test(hint.textContent))head('kits').querySelector('.sh-m').textContent='loading your taste model: kits are dealt for you in a moment';head('kits').append(nw);hint.remove()}
 kb.querySelectorAll('.kit').forEach((c,j)=>{const h=c.querySelector('h3');if(!h||!once(h,'d'))return;const s=h.querySelector('span'),m=s.textContent.match(/_(\d{1,2}[AB])-([^_]*)_(\d+)bpm/),n=c.querySelectorAll('.sh-row').length;
  s.insertAdjacentHTML('beforeend',` <span class="sh-m">${n1(n,'sample')}${m?` · ${m[1].replace(/^0/,'')} ${esc(m[2])} · ${m[3]} bpm`:''}</span>`);
  const r=h.querySelector('[data-kitrack]'),k=h.querySelector('[data-kitsk]');if(r)r.textContent='Export with a Drum Rack';if(k){k.textContent='Open in sketch';if(!j)k.classList.add('sh-pri')}});
 const ke=kb.querySelector('.empty');if(ke)note(ke,'No kits yet. They are dealt once there are samples from a few songs that fit.');
 // sets
 const sb=body('sets');sb.querySelectorAll(':scope>.chips').forEach(x=>x.remove());const sh=sb.querySelector(':scope>.hint'),se=sb.querySelector('.empty');
 if(sh){const l=C.setsNow&&C.setsNow(),loose=l&&l.loose?`${n1(l.loose,'kept sample')} ${l.loose===1?'does':'do'} not fit a set strongly yet.`:'';if(se)note(se,`No sets yet: keep a few more samples that sound good together. ${loose}`);sh.remove();if(!se&&loose)sb.append(mk(`<p class="sh-note">${loose} Keeping more fills them in.</p>`))}
 sb.querySelectorAll('.kit h3').forEach(h=>{if(!once(h,'d'))return;const k=h.querySelector('[data-setsk]');k.textContent='Open in sketch';h.append(k)});
 // saved
 body('saved').querySelectorAll('.kit').forEach(c=>{const h=c.querySelector('h3');if(!once(c,'d'))return;h&&h.remove();c.classList.add('sh-saved');c.querySelectorAll('.prow').forEach(p=>{const b=p.querySelector('[data-skload]'),x=p.querySelector('[data-skdel]'),o=mk('<button>Open in sketch</button>');o.onclick=()=>{SH.letOpen();b.click()};x.innerHTML='Delete';x.title='delete this sketch';p.append(o)})});
 // collections
 const cb=body('cols');cb.querySelectorAll(':scope>.chips').forEach(c=>{if(c.querySelector('[data-favview]'))c.remove();else c.className='sh-colsel'});const ce=cb.querySelector(':scope>.empty');if(ce)note(ce,EMPTY.cols);
 cb.querySelectorAll('.kit h3').forEach(h=>{if(!once(h,'d'))return;const k=h.querySelector('[data-colsk]');k.textContent='Open in sketch';h.append(k);const e=h.parentNode.querySelector('.empty');if(e)note(e,'Empty. Add samples from Send, Collection.')});
 if(!SERVED)['sets','cols'].forEach(k=>{if(!body(k).children.length)body(k).append(mk('<p class="sh-note">Needs the local server.</p>'))});
 const cnt={kits:kb.querySelectorAll('.kit').length,sets:sb.querySelectorAll('.kit').length,saved:body('saved').querySelectorAll('.prow').length,cols:cb.querySelectorAll('[data-colsel]').length};
 html(subBar,`<span class="sh-m">Jump to</span>${SECS.map(([k,t])=>`<button data-shjump="${k}">${t}<em>${cnt[k]}</em></button>`).join('')}`)}
const note=(e,t)=>{e.className='sh-note';e.removeAttribute('style');set(e,t)};
subBar.addEventListener('click',e=>{const b=e.target.closest('[data-shjump]');if(!b)return;const s=sec(b.dataset.shjump),m=document.querySelector('main');if(s)m.scrollTop+=s.getBoundingClientRect().top-m.getBoundingClientRect().top});

// ================= places with a pane at the left =================
const pane=mk('<nav id="shpane" class="sh-pane" hidden></nav>');$('app').append(pane);
const PV={},PANES={import:['Import',[['add','A link, a file or a folder',()=>'one source you name'],['music','Your music folder',()=>PV.songs||'mine songs you own'],['Y','Scout',()=>PV.finds||'finds on YouTube'],0,['running','Running now',()=>PV.run||'nothing'],['analysis','Library analysis',()=>PV.passes||'whole-library passes'],['past','Past runs',()=>PV.past||'none yet']]],
 settings:['Settings',[['midi','MIDI controller and audio',()=>PV.midi||'pads, keys, the audio buffer'],['taste','Taste',()=>TASTE.n?n1(TASTE.n,'rating'):'what it has learned'],['folders','Folders',()=>'your music, the samples'],['recent','Recent actions',()=>'undo any of them'],0,['off','Turn DigitalCrate off',()=>'']]]};
SH.pane=p=>{const d=PANES[p];pane.hidden=!d;B.classList.toggle('sh-paned',!!d);if(!d)return;const now=SH.VIEW||st.tab;
 html(pane,`<b>${d[0]}</b>${d[1].map(x=>x?`<button data-shsub="${x[0]}" class="${x[0]===now?'sh-on':''}"${x[0]===now?' aria-current="page"':''}><span>${x[1]}</span>${x[2]()?`<em>${esc(x[2]())}</em>`:''}</button>`:'<hr>').join('')}`);if(p==='import')news()};
let newsT=0;async function news(){if(!SERVED||performance.now()-newsT<4000)return;newsT=performance.now();
 try{const a=await C.api('api/activity'),c=a.coverage||{},s=c.status||{},t=Object.values(s).reduce((x,y)=>x+y,0),j=a.jobs||[],r=j.filter(x=>x.running),A=a.analysis||[];
  PV.songs=`${(s.done||0).toLocaleString()} of ${t.toLocaleString()} songs mined`;PV.run=r.length?(a.paused?'pausing':r.map(x=>x.progress?`${Math.round(100*x.progress[0]/Math.max(1,x.progress[1]))}%`:'running').join(', ')):a.paused?'paused':'nothing';PV.passes=`${A.filter(x=>x.done>=x.total).length} of ${A.length} passes done`;PV.past=j.length-r.length?String(j.length-r.length):'none yet';PV.genres=c.genres}catch(e){}
 try{const y=(await C.api('api/ytscout')).results||[],n=y.filter(r=>r.auto&&!r.seen&&!/skipped|filtered|ingested/.test(r.status)).length;PV.finds=n?n1(n,'new find')+' on YouTube':y.length?n1(y.length,'find')+' on YouTube':'finds on YouTube'}catch(e){}
 const p=placeOf();if(PANES[p])SH.pane(p);SH.soon()}
setInterval(()=>{if(placeOf()==='import'&&document.visibilityState==='visible')news()},6000);

// ---------- each place: a dialog's contents, or one of the app's other pages
const PAGES={music:'activity',running:'activity',analysis:'activity',past:'activity',taste:'taste',folders:'setup'},host=mk('<div class="sh-in1" id="shhost" hidden></div>');place.append(host);
const HOSTED={add:['addsrc','A link, a file or a folder'],midi:['midibtn','MIDI controller and audio']};
SH.show=function(v){closeMenu();stash(PAGES[v]);SH.VIEW=v;place.dataset.v=v;
 if(PAGES[v]){let f=place.querySelector('iframe');if(!f){f=frameOf(PAGES[v]);place.append(f)}f.dataset.sec=v;secOf(f)}
 else if(HOSTED[v]){host.hidden=false;$(HOSTED[v][0]).click();hostModal();host.scrollTop=0}
 else if(v==='check'){place.append($('mcwrap'));$('mcbtn').click()}
 else if(v==='recent'){host.hidden=false;host.replaceChildren(mk(HEAD('Recent actions','newest first')),mk('<div id="shrecent"></div>'));recent()}
 else if(v==='off'){host.hidden=false;host.replaceChildren(mk(HEAD('Turn DigitalCrate off','mining runs you started keep going; open the app to turn it back on')),$('quitbtn'));$('quitbtn').className='sh-pri';$('quitbtn').textContent='Turn off'}
 place.scrollTop=0;SH.paint();SH.soon()};
// what a place borrowed goes back before the next one opens (keep: the page that stays, on another of its sections)
function stash(keep){const p=$('actpop');if(p&&place.contains(p)){B.append(p);p.hidden=true}attic.append($('quitbtn'));if($('mcwrap').parentNode===place){$('mcwrap').hidden=true;B.append($('mcwrap'))}unhost();host.replaceChildren();host.hidden=true;
 const f=place.querySelector('iframe');if(f&&f.title!==keep)f.remove()}
// (a hosted dialog stays "open" for the page's own code, which stops asking for news once it is closed; it is only not seen)
const modalEl=$('modal');
function hostModal(){if(modalEl.hidden)return;host.append($('modalBody'));modalEl.classList.add('sh-hosting')}
function unhost(){if(!modalEl.classList.contains('sh-hosting'))return;modalEl.classList.remove('sh-hosting');$('modalBody').innerHTML='';modalEl.append($('modalBody'));modalEl.hidden=true}
const _closeModal=closeModal;closeModal=function(){if(!modalEl.classList.contains('sh-hosting')){_closeModal();return}const e=window.event;if(e&&e.key==='Escape')escHere();else SH.go('library')};
// Escape in a place closes a menu, or leaves the field; it never empties the place or leaves it
const escHere=()=>{const m=document.querySelector('.sh-menu');if(m)SH.closeMenu();else if(document.activeElement&&document.activeElement!==document.body)document.activeElement.blur()};
window.addEventListener('keydown',e=>{if(e.key!=='Escape'||SH.VIEW!=='check'||e.isComposing)return;e.preventDefault();e.stopImmediatePropagation();escHere()},true);
function recent(){const b=$('shrecent');if($('actpop'))$('actpop').hidden=true;$('actbtn').click();const p=$('actpop');if(p&&!p.hidden&&!/nothing yet/.test(p.textContent)){b.append(p);p.removeAttribute('style')}else{if(p)p.hidden=true;b.innerHTML='<p class="sh-note">Nothing to undo yet. What you keep, hide, move or delete is listed here.</p>'}}
{const _paint=render;render=function(...a){swapWords();if(!SH.VIEW)stash();const r=_paint.apply(this,a);SH.soon();return r}}

// ---------- the app's other pages, in the frame's look
const frameOf=page=>{const f=mk(`<iframe class="sh-frame" title="${page}" src="${page}"></iframe>`);f.style.visibility='hidden';f.addEventListener('load',()=>{let w,d;try{w=f.contentWindow;d=w.document;const p=w.location.pathname.split('/').pop();
   // a link in there that opens the library opens it here
   if(p===''||p==='Browser.html'){const h=w.location.hash;f.remove();SH.go('library');if(h){location.hash=h;location.reload()}return}
   if(!/^(activity|taste|setup)$/.test(p)){f.style.visibility='';return}
   d.documentElement.classList.add('sh-hosted');d.documentElement.dataset.page=p;const l=d.createElement('link');l.rel='stylesheet';l.href='/studio/shell-hosted.css';l.onload=l.onerror=()=>f.style.visibility='';d.head.append(l);
   d.addEventListener('pointerdown',closeMenu,true);d.addEventListener('click',e=>{const h=e.target.closest('[data-shf]');if(h)fold(d,h.parentNode)},true);d.addEventListener('keydown',e=>{const h=e.target.closest&&e.target.closest('[data-shf]');if(h&&(e.key==='Enter'||e.key===' ')){e.preventDefault();fold(d,h.parentNode)}});
   let due=false;const go=()=>{due=false;dressPage(d,p);ob.takeRecords()},ob=new w.MutationObserver(()=>{if(!due){due=true;w.queueMicrotask(go)}});go();ob.observe(d.body,{childList:true,subtree:true,characterData:true})}catch(e){f.style.visibility=''}});return f};
const secOf=f=>{try{const h=f.contentDocument&&f.contentDocument.documentElement;if(h)h.dataset.sec=f.dataset.sec}catch(e){}};
const OPEN=new Set();  // the folds that are open, by their heading: a page that redraws itself keeps them
const slug=t=>t.toLowerCase().replace(/[^a-z]+/g,'-').replace(/^-|-$/g,'');
function fold(d,s){const k=s.dataset.shs;OPEN.has(k)?OPEN.delete(k):OPEN.add(k);dressPage(d,d.documentElement.dataset.page)}
const STAY=new Set(['running-now','start-a-mining-run','library-analysis','past-runs','library','how-well-it-knows-you','teach-it-the-most']);
function dressPage(d,page){const f=place.querySelector('iframe');if(f)secOf(f);
 d.querySelectorAll('section.card').forEach(s=>{const h=s.querySelector('h2');if(!h)return;if(!s.dataset.shs){s.dataset.shs=slug(clean(h.textContent));if(!STAY.has(s.dataset.shs)){h.dataset.shf=1;h.tabIndex=0;h.setAttribute('role','button');h.prepend(d.importNode(mk(I.tri),true))}}
  if(h.dataset.shf){const on=OPEN.has(s.dataset.shs);s.classList.toggle('sh-shut',!on);h.setAttribute('aria-expanded',on)}});
 if(page==='activity'){const g=d.getElementById('skip');if(g&&PV.genres)g.querySelectorAll('.chip').forEach(b=>{if(b.querySelector('em'))return;const x=PV.genres.find(y=>y[0]===b.dataset.g);if(x)b.insertAdjacentHTML('beforeend',`<em>${x[1]} / ${x[2]}</em>`)});
  const m=d.querySelector('.modes');if(m&&!m.previousElementSibling.classList.contains('sh-pick')){const b=d.importNode(mk('<button class="sh-pick" aria-haspopup="menu"><span class="sh-lb">Pick</span><b></b></button>'),true);b.insertAdjacentHTML('beforeend',I.down);m.before(b);
   const nm=x=>x.querySelector('b').textContent.replace('my favorites','my kept samples'),paint=()=>set(b.querySelector('b'),nm(d.querySelector('.mode.on')));b.onclick=()=>openMenu(b,[...d.querySelectorAll('.mode')].map(x=>({t:nm(x),note:{breadth:'one song per artist, for variety',promising:'the songs the scout rated best',like:'closest in style to what you kept'}[x.dataset.mode],on:x.classList.contains('on'),act:()=>{x.click();paint()}})),{cls:'sh-wide'});paint();d.querySelectorAll('.mode').forEach(x=>x.shProxy=b)}}
 if(page==='taste')d.querySelectorAll('[data-reco]').forEach(b=>{const r=b.parentNode;if(r.shD)return;r.shD=true;const bs=[...r.querySelectorAll('[data-reco]')],p=d.importNode(mk('<button class="sh-pick" aria-haspopup="menu"><b></b></button>'),true);p.insertAdjacentHTML('beforeend',I.down);p.querySelector('b').textContent=(bs.find(x=>x.classList.contains('on'))||bs[0]).textContent;p.onclick=()=>openMenu(p,bs.map(x=>({t:x.textContent,note:x.title,on:x.classList.contains('on'),act:()=>x.click()})),{cls:'sh-wide'});bs[0].before(p);bs.forEach(x=>{x.classList.add('sh-real');x.shProxy=p})});
 if(page==='activity'){const q=d.getElementById('allq'),n=d.getElementById('n');if(q&&q.textContent==='?')q.textContent='How it works';if(n&&!n.shProxy)SH.num(n,{key:5})}
 d.querySelectorAll('label').forEach(l=>l.childNodes.forEach(n=>{if(n.nodeType===3&&/^\s*[a-z]/.test(n.nodeValue))n.nodeValue=' '+upper(n.nodeValue.trim())}));
 say(d.body);const w=d.createTreeWalker(d.body,NodeFilter.SHOW_TEXT),l=[];while(w.nextNode())l.push(w.currentNode);l.forEach(words)}

// ---------- what the hosted dialogs and the mix check say, in the frame's words
function dressHosted(){const v=SH.VIEW;if(!v)return;
 if(HOSTED[v]){const b=$('modalBody'),h=b.querySelector('h2');if(h&&once(h,'d')){h.textContent=HOSTED[v][1];h.removeAttribute('style')}
  b.querySelectorAll('[data-close],#midipanel button[onclick]').forEach(x=>x.classList.add('sh-real'));
  b.querySelectorAll('label').forEach(l=>l.childNodes.forEach(n=>{if(n.nodeType===3&&/^\s*[a-z]/.test(n.nodeValue))n.nodeValue=upper(n.nodeValue.trim())}));
  if(v==='add'){const s=b.querySelector('h2+.sub');if(s)set(s,'It is downloaded or read and prepared for every tool in one go: samples, drum hits, stems, words. Then it is in the library.')}
  if(v==='midi'){const s=b.querySelector('.midibuf+.sub'),q=b.querySelector('.midibuf .seg');if(s){const t=/no |connect/i.test(s.textContent)&&!/connected:/i.test(s.textContent)?s.textContent.replace('connecting…','no controller connected'):s.textContent;s.hidden=/no controller connected/.test(t);if(PV.midi!==t){PV.midi=t;SH.pane('settings')}}
   if(q&&once(q,'d')){const m=menuOf('Audio buffer',q,()=>[...q.querySelectorAll('button')],{notes:{Stable:'a heavy mix has time to render','Low latency':'pads and keys answer quicker'}});q.before(m);const l=q.parentNode.querySelector('span');if(l&&/audio buffer/i.test(l.textContent))l.hidden=true}
   b.querySelectorAll('[style*=grid]>span:nth-child(3n+1)').forEach(x=>{if(once(x,'d'))x.textContent=upper(x.textContent.replace('★ favorite','keep').replace('✕ not for me','hide').replace(' / ',' or ').replace('selected','open'))})}}
 if(v==='check')dressCheck()}
const MEAS=[['Loudness','integrated, as streaming services measure it'],['True peak','between the samples; -1 dBTP or lower'],['Clipping','flat tops a limiter cannot undo'],['Dynamics','the loudness range, and peaks above the average'],['Low end in mono','below 120 Hz'],['Stereo','the width overall'],['DC offset',''],['Tone','described, not judged, without a reference'],['The start',''],['The ending','a cut-off end, silence, the fade'],['Delivery','format and bit depth']];
function dressCheck(){const w=$('mcwrap'),box=w.querySelector('.mcbox');if(once(box,'d')){const l=mk('<div class="sh-mcl"></div>'),r=mk('<div class="sh-mcr"></div>');box.prepend(l,r);l.append(box.querySelector('.mchead'),box.querySelector('.mcin'));r.append($('mcmsg'),$('mcout'),mk(`<div class="sh-mcm">${HEAD('What it measures','a finished mix, in plain words: is it ready to release, and what to do if not')}${MEAS.map(([a,b])=>`<div class="sh-mcline"><b>${a}</b><span class="sh-m">${b}</span></div>`).join('')}<p class="sh-note">It does not change the audio. It says which devices to put on the Main track in Live, in order.</p></div>`));
  $('mctitle').textContent='Check a mix';$('mcdrop').before(mk('<span class="sh-lb">The mix</span>'));{const i=$('mcfile');$('mcdrop').replaceChildren(mk('<span>Drop your bounce here, or</span>'),mk('<label for="mcfile">Choose a file</label>'),i)}}
 w.querySelector('.sh-mcm').hidden=!!$('mcout').children.length;
 const o=$('mcout');if(!o.children.length||!once(o.firstElementChild,'d'))return;
 o.querySelectorAll('.mccard').forEach(c=>{const fine=c.classList.contains('v-fine');c.classList.toggle('sh-shut',fine);if(fine){c.tabIndex=0;c.title='what this means';c.addEventListener('click',()=>c.classList.toggle('sh-shut'));c.addEventListener('keydown',e=>{if(e.key==='Enter')c.classList.toggle('sh-shut')})}});
 const cs=o.querySelector('.mccards');[...cs.children].sort((a,b)=>a.classList.contains('v-fine')-b.classList.contains('v-fine')).forEach(c=>cs.append(c));
 o.querySelectorAll('.mccharts figure').forEach(f=>{const c=f.querySelector('figcaption'),d=mk('<details class="sh-fig"><summary></summary></details>');d.firstElementChild.append(...c.childNodes);c.remove();f.before(d);d.append(f)})}

// ================= Scout =================
function dressScout(){const w=L.querySelector('.ytwrap');if(!w||!once(w,'d'))return;const h=w.querySelector('.ythead'),c=h.querySelector('.chips'),m=[...c.querySelectorAll('[data-ytmode]')],q=c.querySelector('.hq'),row=h.querySelector('.edrow'),go=$('ytgo'),ls=[...c.querySelectorAll('label')],learned=[...c.querySelectorAll('.sub')].find(x=>/teach|learned/.test(x.textContent));
 const hd=mk(HEAD('Scout','searches YouTube and listens to a minute of each result. Nothing enters the library until you add it'));if(q)hd.append(q);h.prepend(hd);
 row.prepend(menuOf('Listen for',c,()=>m,{name:b=>({voice:'Voice',pads:'Pads and textures',guided:'Your styles'}[b.dataset.ytmode])}));go.textContent='Scout';row.append(mk('<span class="sh-sp"></span>'),...ls);ls.forEach(l=>{const i=l.querySelector('input');l.childNodes.forEach(n=>{if(n.nodeType===3&&n.nodeValue.trim())n.nodeValue=upper(n.nodeValue.trim())})});
 c.hidden=true;m.forEach(b=>c.append(b));const foot=$('ytsk').closest('.edrow');if(learned){learned.textContent=learned.textContent.replace('✕ and add source teach the ranking','Add source and not for me teach the ranking').replace('✕','dismissed');foot.append(learned)}foot.querySelector('label').childNodes.forEach(n=>{if(n.nodeType===3&&n.nodeValue.trim())n.nodeValue='Show dismissed and filtered'})}
function dressFinds(){L.querySelectorAll('.yt').forEach(r=>{if(!once(r,'d'))return;r.querySelectorAll('.ymoms button').forEach(b=>{b.innerHTML=I.play+I.stop+`<span>${clean(b.textContent)}</span>`;b.classList.add('sh-own')});const m=r.querySelector('[data-ytmore]'),a=r.querySelector('[data-ytadd]');if(m)m.textContent='More like this';if(a){a.textContent='Add source';a.classList.remove('pill')}
  r.querySelectorAll('.bars i').forEach((b,k)=>{b.style.background=k===0?'var(--ink2)':k===1?'var(--mute)':'var(--acc)'});const g=r.querySelector('.meta');g&&g.childNodes.forEach(n=>{if(n.nodeType===3)n.nodeValue=n.nodeValue.replace('🧭 ','')})})}

// ================= dialogs: the export, the Drum Rack, the keyboard, help =================
function dressDialogs(){document.querySelectorAll('.hq').forEach(b=>{if(b.closest('.mx,#shattic'))return;if(once(b,'d')){b.textContent='How it works';b.classList.add('sh-how')}});
 const b=$('modalBody');if(modalEl.hidden)return;const h=b.querySelector('h2');
 if($('rackgrid')&&h&&once(h,'d')){const q=h.querySelector('.hq'),s=h.querySelector('.sub');h.removeAttribute('style');h.className='sh-dh';h.childNodes.forEach(n=>{if(n.nodeType===3)n.nodeValue=n.nodeValue.replace(/^[^\w]*/,'Drum Rack · ')});if(s)s.textContent=s.textContent.split(' · ')[0];if(q)h.append(mk('<span class="sh-sp"></span>'),q);
  const d=b.querySelector('h2+.sub');if(d)d.textContent='Click a pad or press its key to hear it. The cross drops a pad; Shift-click opens its sample.';if($('racksk'))$('racksk').textContent='To the sketch';if($('rackexp'))$('rackexp').textContent='Drum Rack to Ableton'}
 if($('expGo')&&h&&once(h,'d')){h.removeAttribute('style');b.querySelectorAll('label').forEach(l=>{const i=l.querySelector('input'),t=l.textContent.trim(),m=t.match(/^([^()]*?)\s*(\(.*|with .*|to the .*)?$/s);if(!i)return;const w={expRack:['Also build a Drum Rack','every sample on a pad, the first 92'],expConf:['Conform copies to the project',PROJ.key||PROJ.bpm?[PROJ.key,PROJ.bpm&&PROJ.bpm+' bpm'].filter(Boolean).join(' · '):'no project key or tempo is set'],expMidi:['Add a .mid of the notes','beside each tonal sample; slower']}[i.id];if(!w)return;l.replaceChildren(i,document.createTextNode(w[0]));l.title=t;l.className='';const r=mk('<div class="sh-opt"></div>');l.before(r);r.append(l,mk(`<span class="sh-m">${esc(w[1])}</span>`))})}
 b.querySelectorAll('[data-close]').forEach(x=>{if(/^close$/.test(x.textContent))x.textContent='Close'});say(b)}
window.addEventListener('keydown',e=>{const p=$('khelp');if(e.key!=='Escape'||!p||p.hidden)return;p.hidden=true;e.preventDefault();e.stopImmediatePropagation()},true);
function dressKeys(){const p=$('khelp');if(!p||!once(p,'d'))return;p.style.cssText='';p.classList.add('sh-keysbox');p.querySelectorAll('span').forEach(s=>{s.textContent=s.textContent.replace('★ favorite','keep').replace('✕ not for me','hide').replace(/^📁 /,'').replace(/^＋ /,'').replace('sketchpad is open','sketch is open').replace('sketchpad','sketch').replace(/ \/ /g,' or ').replace(' · on Mashup:','; on Mashup,').replace(' · close','; close')});$('khclose').textContent='Close';p.append($('khclose'))}

SH.dress.push(()=>{const lib=!SH.VIEW,t=st.tab;paintBar();waysDone();dressKeys();if(!lib)dressHosted();dressDialogs();
 if(lib){if(t==='A')dressSongs();else if(t==='R')dressRecent();else if(t==='C')dressCrate();else if(t==='G')dressMap();else if(t==='F')dressKept();else if(t==='K')dressSketches();else if(t==='Y'){dressScout();dressFinds()}else if(t==='S')dressWhy();
  if(t==='G'){const o=SH.isOpen();if(o!==mapOpen){mapOpen=o;setTimeout(()=>window.dispatchEvent(new Event('resize')),0);paintNear(true)}}}});
if(st.tab!=='S')render();SH.places=true;SH.soon();
})();
