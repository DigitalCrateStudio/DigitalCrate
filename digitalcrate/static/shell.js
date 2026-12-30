// The page's other frame: the same page, laid out so only what matters now is showing. It is the one the page opens in;
// ?shell=1 in the address goes back to the page without it and ?shell=2 returns (remembered per browser). Without it nothing here runs.
//
// It builds no feature of its own. Browser.html and studio.js draw every control as they always did; this file, loaded
// last, moves those elements (by id, or by their data- attribute) into named places, and its style sheets (shell.css, shell-look.css) are
// the only ones it uses. Clicks keep working because they are handled on the page, not on the place an element is in.
// What it does not recognise in the sample's panel is put under Details, where it shows.
(function(){
let want=null;try{want=new URLSearchParams(location.search).get('shell');if(want)localStorage.setItem('dcShell',want);else want=localStorage.getItem('dcShell')}catch(e){}
const shown=()=>document.documentElement.classList.remove('sh-wait');  // (browser.py's SHELL_WAIT keeps the page unseen until this)
if(want==='1'||typeof S==='undefined'||!window.CRATE||!$('head')){shown();return}
const C=window.CRATE,B=document.body,app=$('app'),SH=window.SHELL={};
B.classList.add('sh2');
// (shell.css lays the frame out; shell-look.css, after it, is its colours, type and edges)
{let left=2;const show=()=>{app.style.visibility='';shown()};app.style.visibility='hidden';setTimeout(show,3000);
 ['shell.css','shell-look.css'].forEach(f=>{const css=document.createElement('link');css.rel='stylesheet';css.href='studio/'+f;css.onload=css.onerror=()=>{if(!--left)show()};document.head.append(css)})}

// ================= small parts =================
const svg=(d,s=14)=>`<svg class="sh-i" viewBox="0 0 14 14" width="${s}" height="${s}" aria-hidden="true">${d}</svg>`;
const LN='fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"';
const STARP='M7 1.9l1.55 3.2 3.5.5-2.55 2.45.6 3.5L7 9.9l-3.1 1.65.6-3.5L1.95 5.6l3.5-.5z';
const I={play:svg('<path d="M4.2 2.6v8.8L11.4 7z" fill="currentColor"/>'),stop:svg('<rect x="3.6" y="3.6" width="6.8" height="6.8" rx=".6" fill="currentColor"/>'),
 star:svg(`<path class="sh-st" d="${STARP}" ${LN}/>`),x:svg(`<path d="M3.6 3.6l6.8 6.8M10.4 3.6l-6.8 6.8" ${LN}/>`),plus:svg(`<path d="M7 2.8v8.4M2.8 7h8.4" ${LN}/>`),
 check:svg(`<path d="M2.8 7.4l2.8 2.8 5.6-6" ${LN}/>`),go:svg(`<path d="M2.8 7h8.2M7.8 3.8L11 7l-3.2 3.2" ${LN}/>`),back:svg(`<path d="M8.8 3L4.8 7l4 4" ${LN}/>`),
 tri:'<svg class="sh-tri" viewBox="0 0 8 8" width="8" height="8" aria-hidden="true"><path d="M2 .8l4.4 3.2L2 7.2z" fill="currentColor"/></svg>',
 down:'<svg class="sh-dn" viewBox="0 0 8 8" width="7" height="7" aria-hidden="true"><path d="M1 2.4h6L4 6.4z" fill="currentColor"/></svg>',
 grip:`<svg viewBox="0 0 8 14" width="8" height="14" aria-hidden="true">${[2,6].map(x=>[3,7,11].map(y=>`<circle cx="${x}" cy="${y}" r="1.1" fill="currentColor"/>`).join('')).join('')}</svg>`};
SH.I=I;
const mk=html=>{const t=document.createElement('template');t.innerHTML=html.trim();return t.content.firstElementChild};
const at=t=>`${Math.floor((t||0)/60)}:${String(Math.floor((t||0)%60)).padStart(2,'0')}`;
const secs=d=>`${d<10?+(+d).toFixed(1):+(+d).toFixed(1)} s`;
const short=c=>SHORT[c]||c;
const fire=(el,...types)=>types.forEach(t=>el.dispatchEvent(new Event(t,{bubbles:true})));
// what a sample is, in words: its type, and its bars or its note
const what=i=>{const s=S[i];return `${s[F.sub]}${s[F.kind]==='loop'&&s[F.bars]?` · ${s[F.bars]} bar${s[F.bars]>1?'s':''}`:s[F.kind]==='oneshot'&&s[F.note]?` · ${s[F.note]}`:''}`};
const named=(a,t)=>[a,t].filter(Boolean).join(' — '),mixed=i=>(/^from a mix · (.+)$/.exec(S[i][F.ops]||'')||[])[1],from=i=>mixed(i)||named(S[i][F.artist],S[i][F.title]);  // (bars kept from a mix go by the name you gave them: static/mx-keep.js; a file without tags has no artist)
const dot=c=>`<i class="sh-dot" style="background:${col(c)}"></i>`;
// a waveform that stretches to its box; the played part is lit by paintPlay
function wv(i,w,h,cls=''){const env=S[i][F.env];if(!env||!env.length)return `<svg class="sh-wv ${cls}"></svg>`;
 const n=env.length,b=w/n,t=(b*.62).toFixed(2);
 return `<svg class="sh-wv ${cls}" data-shw="${i}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><path d="${env.map((v,k)=>{const y=Math.max(1,v/99*h);return `M${(k*b).toFixed(1)} ${((h-y)/2).toFixed(1)}h${t}v${y.toFixed(1)}h-${t}z`}).join('')}"/></svg>`}
const playBtn=(i,cls='')=>`<button class="play sh-play ${cls}" data-play="${i}" title="play or stop">${I.play}${I.stop}</button>`;

// ---------- words, not pictures: the glyphs the page's labels carry are taken off, and a button that was only a glyph
// gets a drawn mark or a word (its title stays as its name)
const GL='[\\s\\uFE0F]*(?:[\\u{1F000}-\\u{1FAFF}\\u2190-\\u21FF\\u2300-\\u23FF\\u25A0-\\u27BF\\u2900-\\u297F\\u2B00-\\u2BFF\\u266A\\u223F\\u221E\\u2248＋][\\s\\uFE0F]*)+';
const LEAD=new RegExp('^'+GL,'u'),TAIL=new RegExp(GL+'$','u');
const GLYPH={'▶':I.play,'■':I.stop,'✕':I.x,'×':I.x,'★':I.star,'＋':I.plus,'→':I.go,'✓':I.check,'📁':'Collection','💾':'Save pair','🗑':'Delete','⇩':'Export','👍':'Like','👎':'Dislike','⋯':'More','⧉':'Together','◀':'Earlier','↶':'Undo','↷':'Redo','ⓘ':'?','⏻':'Turn off','▸':I.tri,'▾':I.tri.replace('sh-tri','sh-tri sh-down')};
const LABELS='button,label,summary,h1,h2,h3,option,.tag,.badge,.yghead,.skminibar,.edrow>b,.prov>b,.edrow>.sub';
function words(n){  // one text node
 const p=n.parentElement;if(!p||p.closest('.sh-i,code,.mx,#khelp'))return;const el=p.closest(LABELS);if(!el)return;
 const t=n.nodeValue,s=t.trim();if(!s)return;
 const btn=p.closest('button');
 if(btn&&btn.textContent.trim()===s&&GLYPH[s.replace(/\uFE0F/g,'')]){const g=GLYPH[s.replace(/\uFE0F/g,'')];if(btn.dataset.sknudge!=null){n.nodeValue=s==='◀'?'Earlier':'Later';return}
  if(g[0]==='<'){btn.innerHTML=btn.classList.contains('play')?I.play+I.stop:g;btn.classList.add('sh-ic');if(!btn.getAttribute('aria-label'))btn.setAttribute('aria-label',btn.title||g)}else n.nodeValue=g;return}
 let r=t.replace(LEAD,'').replace(TAIL,'');if(r!==t&&btn)r=r.replace(/^\s*[a-z]/,c=>c.toUpperCase());
 else if(btn&&btn.closest('#detail,#sk,#modalBody,#mcwrap,.kit,#shplace,.ytwrap')&&!btn.closest('.sh-own')&&n===btn.firstChild)r=r.replace(/^\s*[a-z]/,c=>c.toUpperCase());
 if(r!==t){const pre=/\s$/.test(t)&&!/\s$/.test(r)?' ':'';n.nodeValue=(/^\s/.test(t)&&!/^\s/.test(r)&&n!==el.firstChild?' ':'')+r+pre}}

// ---------- a choice of words is a menu; a number is dragged up or down (or typed); on and off is a dot. Each stands in
// for the page's own select or slider, which stays in place, hidden, and is what the page's code listens to
const clean=s=>String(s).replace(LEAD,'').replace(TAIL,'').trim();
const upper=s=>s.replace(/^[a-z]/,c=>c.toUpperCase());
let MENU=null;
function closeMenu(){if(!MENU)return;const m=MENU;MENU=null;m.el.remove();m.by&&m.by.setAttribute('aria-expanded','false');m.off&&m.off()}
SH.closeMenu=closeMenu;
// a menu under (or over) the button that asked for it. items: {t text, note, on, act, off: can't be chosen, head, sep} or an element
function openMenu(by,items,{cls='',width=0}={}){const was=MENU&&MENU.by===by;closeMenu();if(was)return;
 const el=mk(`<div class="sh-menu ${cls}" role="menu"></div>`);
 items.forEach(it=>{if(it instanceof Element){el.append(it);return}if(it.sep){el.append(mk('<hr>'));return}if(it.head){el.append(mk(`<div class="sh-mh">${esc(it.head)}</div>`));return}
  const b=mk(`<button role="menuitemradio" aria-checked="${!!it.on}" class="${it.on?'sh-on':''}"${it.off?' disabled':''}><span>${esc(it.t)}</span>${it.note?`<em>${esc(it.note)}</em>`:''}</button>`);b.onclick=()=>{closeMenu();it.act()};el.append(b)});
 B.append(el);if(width)el.style.width=width+'px';const r=by.getBoundingClientRect(),h=el.offsetHeight,w=el.offsetWidth;
 el.style.left=Math.max(8,Math.min(innerWidth-w-8,r.left-10))+'px';el.style.top=(r.bottom+6+h<innerHeight?r.bottom+6:Math.max(8,r.top-6-h))+'px';
 // (no room above or below it: beside the button, never over it, where the next click of the same press would choose something)
 if(r.bottom+6+h>=innerHeight&&r.top-6-h<8){const x=r.right+8;el.style.left=(x+w+8<=innerWidth?x:Math.max(8,r.left-8-w))+'px'}
 by.setAttribute('aria-expanded','true');MENU={el,by};return el}
document.addEventListener('pointerdown',e=>{if(MENU&&!MENU.el.contains(e.target)&&!(MENU.by&&MENU.by.contains(e.target)))closeMenu()},true);
window.addEventListener('keydown',e=>{if(!MENU)return;if(e.key==='Escape'){const b=MENU.by;closeMenu();b&&b.focus&&b.focus({preventScroll:true});e.preventDefault();e.stopImmediatePropagation();return}
 if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;const bs=[...MENU.el.querySelectorAll('button:not(:disabled)')];if(!bs.length)return;const k=bs.indexOf(document.activeElement);
 bs[(k+(e.key==='ArrowDown'?1:-1)+bs.length)%bs.length].focus();e.preventDefault();e.stopImmediatePropagation()},true);
const PROXY=new Set();
const stand=(real,el,sync)=>{el.shReal=real;real.shProxy=el;real.classList.add('sh-real');real.tabIndex=-1;el.shSync=sync;PROXY.add(el);sync();return el};
const syncAll=()=>PROXY.forEach(p=>{if(!p.isConnected){PROXY.delete(p);return}p.shSync()});
// the menu for a select. o: {label, notes: {value: words}, name: value's words}
function pick(sel,o={}){if(sel.shProxy)return sel.shProxy;
 const b=mk(`<button type="button" class="sh-pick" data-shv="${esc(sel.id||'')}" aria-haspopup="menu" title="${esc(sel.title||'')}">${o.label?`<span class="sh-lb">${esc(o.label)}</span>`:''}<b></b>${I.down}</button>`),v=b.querySelector('b');
 b.onclick=e=>{e.preventDefault();e.stopPropagation();const items=[];[...sel.options].forEach(x=>items.push({t:upper(clean(o.name?o.name(x.value,x.textContent):x.textContent)),note:(o.notes||{})[x.value],on:x.value===sel.value,act:()=>{sel.value=x.value;fire(sel,'input','change');syncAll()}}));
  openMenu(b,items.concat(o.more?o.more():[]),{cls:o.cls||''})};
 sel.after(b);return stand(sel,b,()=>{const x=sel.options[sel.selectedIndex],t=x?upper(clean(o.name?o.name(x.value,x.textContent):x.textContent)):'—';if(v.textContent!==t)v.textContent=t;b.disabled=sel.disabled;b.hidden=sel.hidden})}
SH.pick=pick;
// the number for a slider or a number box: up and down by dragging, by the arrow keys, or typed after a click. Where the
// page writes the value in words beside it ("open", "0 dB"), those words are the number
function num(inp,o={}){if(inp.shProxy)return inp.shProxy;
 let lab=o.lab;if(!lab&&inp.type==='range'){const n=inp.nextElementSibling;if(n&&(n.tagName==='OUTPUT'||(inp.id&&n.id===inp.id+'v')))lab=n}
 const b=mk(`<span class="sh-num" role="spinbutton" tabindex="0" data-shv="${esc(inp.id||'')}" title="${esc([inp.title,'drag up or down, or click to type'].filter(Boolean).join(' · '))}">${o.label?`<span class="sh-lb">${esc(o.label)}</span>`:''}<b></b></span>`),v=b.querySelector('b');
 if(lab)lab.classList.add('sh-real');
 const lo=inp.min===''?-Infinity:+inp.min,hi=inp.max===''?Infinity:+inp.max,st0=+inp.step||1,span=isFinite(hi-lo)?hi-lo:o.span||100,px=Math.max(st0,span/(o.px||180));
 const set=(x,type='input')=>{x=Math.max(lo,Math.min(hi,Math.round(x/st0)*st0));const s=String(+x.toFixed(4));if(inp.value!==s){inp.value=s;fire(inp,type)}syncAll()};
 const base=()=>inp.value===''?(o.from!=null?o.from:Math.max(lo,Math.min(hi,0))):+inp.value;
 let d=null,edT=0;
 const type=()=>{if(b.querySelector('input'))return;const t=mk(`<input class="sh-type" value="${esc(inp.value)}" inputmode="decimal">`);v.hidden=true;b.append(t);t.focus();t.select();
  let done=false;const end=ok=>{if(done)return;done=true;const x=t.value.trim();t.remove();v.hidden=false;if(ok){if(x===''&&inp.type==='number'){inp.value='';fire(inp,'input','change')}else if(isFinite(+x)&&x!==''){set(+x);fire(inp,'change')}}syncAll()};
  t.onblur=()=>end(true);t.onkeydown=e=>{e.stopPropagation();if(e.key==='Enter'){end(true);b.focus()}else if(e.key==='Escape'){e.preventDefault();end(false);b.focus()}}};
 b.addEventListener('pointerdown',e=>{if(e.button||e.target.tagName==='INPUT'||inp.disabled)return;e.preventDefault();e.stopPropagation();b.focus({preventScroll:true});d={y:e.clientY,v:base(),m:false};b.setPointerCapture(e.pointerId)});
 b.addEventListener('pointermove',e=>{if(!d)return;const dy=d.y-e.clientY;if(!d.m&&Math.abs(dy)<3)return;d.m=true;set(d.v+dy*px*(e.shiftKey?.1:1))});
 const up=e=>{if(!d)return;const m=d.m;d=null;if(m)fire(inp,'change');else if(e.type==='pointerup'){clearTimeout(edT);edT=setTimeout(type,230)}};
 b.addEventListener('pointerup',up);b.addEventListener('pointercancel',up);
 b.addEventListener('dblclick',()=>{clearTimeout(edT);inp.value=inp.defaultValue;fire(inp,'input','change');syncAll()});
 b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation()});
 b.addEventListener('keydown',e=>{if(e.target!==b)return;if(e.key==='ArrowUp'||e.key==='ArrowDown'){set(base()+(e.key==='ArrowUp'?1:-1)*(e.shiftKey?10:1)*Math.max(st0,o.key||0));fire(inp,'change')}else if(e.key==='Enter')type();else return;e.preventDefault();e.stopPropagation()});
 inp.after(b);return stand(inp,b,()=>{const t=lab?lab.textContent.trim():inp.value===''?(o.none||'any'):inp.value+(o.unit||'');if(v.textContent!==t)v.textContent=t;b.setAttribute('aria-valuenow',inp.value);b.classList.toggle('sh-off',!!inp.disabled);b.hidden=inp.hidden})}
SH.num=num;Object.assign(SH,{mk,at,secs,short,what,from,dot,wv,clean,upper,openMenu,syncAll,playBtn,dress:[],paints:[]});  // dress, paints: what shell-tools.js adds
// a closed line: a word and its value; open, what it holds is under it
const open=(o,on)=>{o.classList.toggle('sh-open',on);const b=o.querySelector('[aria-expanded]');if(b)b.setAttribute('aria-expanded',on)};

// ================= the frame =================
// ---------- the top bar: seven words
const topBar=mk(`<nav id="shtop" class="sh-top" aria-label="places"><b class="sh-mark">DigitalCrate</b>
 <span class="sh-well"><button data-sh="library">Library</button><button data-sh="sketches">Sketches</button><button data-sh="mashup">Studio</button><button data-sh="mixtape">Mixtape</button></span><span class="sh-sp"></span>
 <button data-sh="import" class="sh-far">Import</button><button data-sh="check" class="sh-far">Check a mix</button><button data-sh="settings" class="sh-far">Settings</button></nav>`);
const head=$('head'),oldTop=head.querySelector('.top'),attic=mk('<div id="shattic" hidden></div>');  // attic: what has no place of its own while it has nothing to say
head.prepend(topBar);head.append(attic);B.append($('toast'),$('helppop'),$('modal'));
// ---------- the list bar
const listBar=mk(`<div id="shlist" class="sh-bar"><button data-sh="filters" class="sh-q" aria-expanded="false" title="narrow the list">${I.tri}Filters</button><div class="sh-cats"></div><span class="sh-sp"></span></div>`);
topBar.after(listBar);
const chipBar=mk('<div id="shchips" class="sh-chips" hidden></div>'),subBar=mk('<div id="shsub" class="sh-sub" hidden></div>');
listBar.after(chipBar);topBar.after(subBar);
listBar.querySelector('.sh-cats').append($('cats'),$('tabF'));$('tabF').textContent='Kept';$('tabF').dataset.favview='list';$('tabF').title='what you kept';
$('cats').after(mk('<span id="shmain" hidden></span>'));
const searchBox=mk('<div id="shsearch" class="sh-search"></div>');listBar.append($('refresh'),searchBox);searchBox.append($('search'));
$('refresh').textContent='Recommendations updated';
const viewBtn=mk(`<button data-sh="view" class="sh-pick" aria-haspopup="menu"><span class="sh-lb">View</span><b>List</b>${I.down}</button>`);
const sortWrap=mk('<span class="sh-sort"></span>');listBar.append(sortWrap,viewBtn);sortWrap.append($('sort'),$('grp'));
const SORTN={div:'the best of each artist in turn',you:'what your taste rates highest',vibe:'the same, weighted to your last few hours',disc:'what the taste model is least sure about',ref:'most like your reference artists'};
$('grp').classList.add('sh-real');
const GRPN={'':'None',track:'By song',type:'By type',genre:'By genre'};
const sortP=pick($('sort'),{label:'Sort',notes:SORTN,cls:'sh-wide',name:(v,t)=>v==='div'?'diverse':t,more:()=>[{sep:1},{head:'Group'},...Object.entries(GRPN).map(([v,t])=>({t,on:$('grp').value===v,act:()=>{$('grp').value=v;fire($('grp'),'input','change')}}))]});
$('grp').shProxy=sortP;sortP.shAlso=[$('grp')];
// the search's ways: shown while the field has the focus. The page's own three buttons are the ways
const ways=mk(`<div id="shways" class="sh-ways" hidden><div class="sh-line"><button data-sh="words">Words</button></div><p></p><div class="sh-line sh-find"><button data-sh="find" class="sh-pri">Find</button><span class="sh-m">or press Enter</span></div></div>`);
searchBox.append(ways);['sndbtn','refbtn','mybtn'].forEach(id=>ways.firstElementChild.append($(id)));
$('sndbtn').textContent='By sound';$('refbtn').textContent='Feels like';$('mybtn').textContent='Fits my track';
// ---------- the filters: every group a line with its value
const aside=document.querySelector('aside');aside.id='shrail';
const G=(name,key,...els)=>{const g=mk(`<section class="sh-g" data-shg="${key}"><button class="sh-gh" aria-expanded="false">${I.tri}<span>${name}</span><em></em></button><div class="sh-gb"></div></section>`);g.lastElementChild.append(...els.filter(Boolean));return g};
{const lab=(t,el)=>{const d=mk(`<div class="sh-gl"><span>${t}</span></div>`);d.append(el);return d},half=$('half').closest('label'),tempo=mk('<div class="sh-line"></div>');
 half.childNodes.forEach(n=>{if(n.nodeType===3)n.nodeValue=' Half and double time too'});
 tempo.append($('bmin'),$('bmax'),mk('<span class="sh-m">loops only</span>'));
 $('nbr').textContent='With neighbours';$('clrkey').textContent='Clear';
 const groups=[G('Key','key',$('wheel'),$('nbr').parentNode),G('Tempo','tempo',tempo,half),G('Genre','genre',lab('Only',$('genres')),lab('Leave out',$('excl'))),G('Kind','kind',$('kinds')),G('Mood','mood',$('moods')),
  G('Added','since',$('since')),G('Section','secsel',$('secsel')),G('Words','wsel',$('wsel')),G('Quality','q',$('q'))];
 const old=[...aside.children];
 aside.replaceChildren(mk(`<div class="sh-rh"><b>Filters</b><span class="sh-sp"></span><button data-sh="clearall">Clear</button></div>`),...groups,mk('<span class="sh-sp"></span>'));
 aside.append($('expbtn'));$('expbtn').className='sh-exp';attic.append(...old);
 num($('bmin'),{label:'From',none:'min',from:80,span:180});num($('bmax'),{label:'to',none:'max',from:120,span:180});num($('q'),{label:'At least'});
 ['since','secsel','wsel'].forEach(id=>{const sel=$(id),box=mk('<div class="sh-list"></div>');sel.after(box);sel.classList.add('sh-real');
  [...sel.options].forEach(o=>{const b=mk(`<button>${esc(upper(o.textContent.replace(/ · /g,', ')))}</button>`);b.onclick=()=>{sel.value=o.value;fire(sel,'input','change')};b.shVal=o.value;box.append(b)});box.shReal=sel;sel.shProxy=box})}
// ---------- the foot: the sketch's tray
const dock=document.querySelector('.dock'),tray=mk(`<div id="shtray" class="sh-tray"><span class="sh-skh"></span><div class="sh-now"></div><div class="sh-lanes"></div><span class="sh-sp"></span><span class="sh-proj"></span><button data-sh="live" class="sh-pri sh-live" title="writes a Live set of the sketch, one track per lane, and opens it">Open in Live</button></div>`);
dock.append(tray);tray.querySelector('.sh-skh').append($('skbtn'));tray.querySelector('.sh-now').append($('np'));
$('skbtn').classList.add('sh-q');
{const p=tray.querySelector('.sh-proj'),on=$('pjon').closest('label');
 on.childNodes.forEach(n=>{if(n.nodeType===3&&n.nodeValue.trim())n.nodeValue='In key'});on.className='sh-tog';on.title='every preview is moved into the key and tempo at the left';
 p.append($('pjkey'),$('pjbpm'),on,mk(`<button data-sh="link" class="sh-q" aria-haspopup="menu">Link<i class="sh-lamp"></i></button>`));
 pick($('pjkey'),{label:'Key',cls:'sh-keys',name:(v,t)=>v?t.replace(' · ',' '):'none'});num($('pjbpm'),{label:'Tempo',none:'none',from:120,px:200,span:180})}
const linkBox=mk('<div class="sh-linkbox"><div class="sh-line"><b>Live</b><span class="sh-sp"></span></div></div>');
{const lt=$('pjlt').closest('label');lt.childNodes.forEach(n=>{if(n.nodeType===3&&n.nodeValue.trim())n.nodeValue='Start and stop with Live'});lt.className='sh-tog';
 linkBox.firstElementChild.append($('pjlk'));$('pjlink').textContent='Follow Live’s tempo';$('pjlink').className='sh-dotb';linkBox.append($('pjlink'),lt,mk('<p>Turn on Link in Live’s top bar. For start and stop, also Start Stop Sync.</p>'))}
attic.append(linkBox);
$('stop').textContent='Stop all';$('stop').title='stop everything that sounds';tray.querySelector('.sh-now').after($('stop'));if($('mxstopg'))attic.append($('mxstopg'));   // (what plays, and its Stop, are in the top bar: shell-playing.js)
// ---------- places that are not the list: what they hold is moved in when they open
const place=mk('<section id="shplace" class="sh-place" hidden></section>');app.append(place);
// ---------- the head of the slim list, and the columns' names over the whole one
const main=document.querySelector('main'),backBar=mk(`<div id="shback" class="sh-back"><button data-sh="close" title="close the sample (Esc)">${I.back}<span>All samples</span><em></em></button></div>`);
const cols=mk(`<div id="shcols" class="sh-cols"><span></span><span></span><span>Name</span><span>Source</span><button data-shsort="key">Key</button><button data-shsort="bpm">BPM</button><button data-shsort="dur">Length</button><span></span></div>`);
main.prepend(backBar,cols);
attic.append(oldTop,$('projbar'),$('tbanner'));attic.append($('sbanner'));
if($('subsBox'))listBar.after($('subsBox'));

// ================= where we are =================
let VIEW=null,lastTab=st.tab;  // VIEW: one of the frame's own places (add, processing, check, midi, taste…); none: the page's tab
const favView=()=>{try{return JSON.parse(localStorage.getItem('atlasFavView')||'"list"')}catch(e){return 'list'}};
const IMPORTS=['add','music','running','analysis','past'];
const placeOf=()=>VIEW?(IMPORTS.includes(VIEW)?'import':VIEW==='check'||VIEW==='mixtape'?VIEW:'settings'):st.tab==='M'?'mashup':st.tab==='Y'?'import':st.tab==='K'?'sketches':'library';
const isOpen=()=>st.sel!=null&&!VIEW&&st.tab!=='M'&&st.tab!=='Y';
const VIEWS=[['S','List'],['A','Songs'],['C','Crate'],['G','Map']];
// a tab's own button is what opens it, so everything the page does on that click still happens
function tabGo(k){VIEW=null;if(k==='F'&&favView()!=='list'){const b=mk('<button data-favview="list" hidden></button>');B.append(b);b.click();b.remove()}
 if(k==='M'){$('tabM').click();return}if(k==='F'){$('tabF').click();return}C.setTab(k)}
let libTab='S';
function goTo(p,sub){closeMenu();if(p==='library'){if(placeOf()==='library'){if(st.sel!=null)deselect();else if(st.tab!=='S')tabGo('S');return}if(st.sel!=null)deselect();tabGo(libTab);return}
 if(st.sel!=null&&p!=='mashup')deselect();
 if(p==='sketches')return tabGo(sub||'K');if(p==='mashup')return tabGo('M');
 if(p==='mixtape'&&st.tab==='M')C.setTab(libTab);  // (or the Mashup's keys would go on working under it)
 const v=sub||{import:'add',check:'check',settings:'midi',mixtape:'mixtape'}[p];if(v==='Y')return tabGo('Y');SH.show(v)}
SH.go=goTo;
function paintFrame(){const p=placeOf(),o=isOpen();if(p==='library'&&!VIEW)libTab=st.tab;
 B.dataset.shp=p;B.classList.toggle('sh-openn',o);B.classList.toggle('sh-lib',p==='library'&&!VIEW);
 topBar.querySelectorAll('[data-sh]').forEach(b=>{const on=b.dataset.sh===p;b.classList.toggle('sh-on',on);on?b.setAttribute('aria-current','page'):b.removeAttribute('aria-current')});
 place.hidden=!VIEW;B.classList.toggle('sh-view',!!VIEW);
 listBar.hidden=p!=='library'||o;const lst=st.tab==='S'||st.tab==='G';
 $('subsBox').hidden=listBar.hidden||!lst||!st.cats.size;
 subBar.hidden=p!=='sketches'||o;SH.pane&&SH.pane(p);
 Object.entries({...tabs,C:'tabC',G:'tabG',Y:'tabY',M:'tabM'}).forEach(([k,id])=>$(id)&&$(id).classList.toggle('on',!VIEW&&st.tab===k));
 $('tabF').classList.toggle('sh-on',st.tab==='F');B.classList.toggle('sh-norail','CAR'.includes(st.tab));B.dataset.sht=VIEW?'':st.tab;viewBtn.querySelector('b').textContent=st.tab==='R'?'Songs':(VIEWS.find(v=>v[0]===st.tab)||VIEWS[0])[1];
 cols.hidden=!(p==='library'&&!o&&(st.tab==='S'||st.tab==='F'));const srt=$('sort').value;cols.querySelectorAll('[data-shsort]').forEach(b=>b.classList.toggle('sh-on',b.dataset.shsort===srt));
 listBar.querySelector('[data-sh=filters]').disabled='CAR'.includes(st.tab);
 backBar.hidden=!o;if(o){const n=HIST.length?`${from(HIST[HIST.length-1].i)}`:p==='sketches'?'Sketches':st.tab==='F'?'Kept':st.tab==='R'?'Songs':(VIEWS.find(v=>v[0]===st.tab)||[])[1]==='List'?'All samples':(VIEWS.find(v=>v[0]===st.tab)||['','All samples'])[1];
  const b=backBar.firstElementChild;b.dataset.sh=HIST.length?'prev':'close';b.title=HIST.length?'back to the sample you came from (Backspace)':'close the sample (Esc)';b.querySelector('span').textContent=n;b.querySelector('em').textContent=HIST.length||st.tab!=='S'?'':filteredN()}
 paintFilters();paintTray();syncAll()}
let FN=0;const filteredN=()=>FN.toLocaleString();
SH.paint=paintFrame;

// drawn again under the focus: it stays where it was, or goes to what is left (or)
const rewrite=(el,h,or)=>{const k=el.contains(document.activeElement)?[...el.querySelectorAll('button')].indexOf(document.activeElement):-1;el.innerHTML=h;if(k<0)return;const l=el.querySelectorAll('button'),b=l[Math.min(k,l.length-1)]||or;if(b)b.focus({preventScroll:true})};

// ================= filters: values, chips =================
const RAIL={get on(){return B.classList.contains('sh-rail')},set on(v){B.classList.toggle('sh-rail',v);listBar.querySelector('[data-sh=filters]').setAttribute('aria-expanded',v);listBar.querySelector('[data-sh=filters]').classList.toggle('sh-open',v)}};
const list=a=>[...a].join(', ');
const Q0=$('q').defaultValue,EXS=new Set(st.excl),EX0=list([...EXS].sort());  // (what is left out of every visit is a standing choice: counted at Filters, a chip only when it leaves nothing to list)
// each set filter: its group, its words, and what takes it off
function filters(){const o=[],v=id=>$(id).value,t=id=>upper($(id).options[$(id).selectedIndex].textContent.replace(/ · /g,', '));
 if(st.key)o.push(['key',`${st.key}${st.nbr?' and neighbours':''}`,()=>$('clrkey').click(),'Key']);
 const a=v('bmin'),b=v('bmax'),hd=$('half').checked;if(a||b)o.push(['tempo',(a&&b?`${a} to ${b}`:a?`${a} and up`:`up to ${b}`),()=>{$('bmin').value=$('bmax').value='';$('half').checked=false;fire($('bmin'),'input')},'Tempo',hd?', half and double':'']);
 if(st.genres.size||st.excl.size)o.push(['genre',[st.genres.size?list(st.genres):'',st.excl.size?`without ${list(st.excl)}`:''].filter(Boolean).join(', '),()=>{const g=$('genres').querySelectorAll('.on');if(g.length)g.forEach(b=>b.click());else $('excl').querySelectorAll('input:checked').forEach(b=>b.click())},'Genre','',!st.genres.size&&list([...st.excl].sort())===EX0]);
 if(st.kinds.size)o.push(['kind',list(st.kinds),()=>$('kinds').querySelectorAll('.on').forEach(b=>b.click()),'Kind']);
 if(st.moods.size)o.push(['mood',list(st.moods),()=>$('moods').querySelectorAll('.on').forEach(b=>b.click()),'Mood']);
 [['since','Added'],['secsel','Section'],['wsel','Words']].forEach(([id,n])=>{if(v(id))o.push([id,t(id),()=>{$(id).value='';fire($(id),'input','change')},n])});
 if(v('q')!==Q0)o.push(['q',`${(+v('q')).toFixed(2)} and up`,()=>{$('q').value=Q0;fire($('q'),'input','change')},'Quality']);
 return o}
function paintFilters(){const fs=filters(),val=Object.fromEntries(fs.map(f=>[f[0],f[1]]));
 aside.querySelectorAll('.sh-g').forEach(g=>{const k=g.dataset.shg,e=g.querySelector('em'),t=val[k]||{since:'any time',q:`${(+$('q').value).toFixed(2)} and up`}[k]||'any';if(e.textContent!==t)e.textContent=t;e.classList.toggle('sh-has',!!val[k])});
 aside.querySelectorAll('.sh-list').forEach(b=>[...b.children].forEach(x=>x.classList.toggle('sh-on',x.shVal===b.shReal.value)));
 $('secsel').closest('.sh-g').hidden=$('secsel').hidden;
 const kept=FAV.size,kb=$('tabF');if(kb.shN!==kept){kb.shN=kept;kb.innerHTML=`${svg(`<path d="${STARP}" fill="currentColor"/>`,11)}Kept<span class="n">${kept.toLocaleString()}</span>`}
 // the chips: a set filter, a search by sound, one song's samples
 const chips='CAR'.includes(st.tab)?[]:fs.map((f,k)=>f[5]&&FN?'':`<span class="sh-chip">${esc(f[3]+' '+f[1]+(f[4]||''))}<button data-shoff="${k}" title="take this filter off" aria-label="take ${esc(f[3])} off">${I.x}</button></span>`);
 const sb=$('sbanner'),tb=$('tbanner'),ext=[];
 if(!sb.hidden&&$('sclear')){const l=sb.querySelector('b').textContent;ext.push(`<span class="sh-chip">${esc(upper(l))}<button data-shclick="sclear" title="clear the search" aria-label="clear the search">${I.x}</button></span>`);if($('myproj'))ext.push(`<button class="sh-q" data-shclick="myproj" title="${esc($('myproj').title)}">${esc(upper($('myproj').textContent))}</button>`)}
 if(!tb.hidden&&$('tclear')){const l=(st.tlabel||'').replace(/^ — /,'')||[...tb.querySelectorAll('b')].slice(1).map(x=>x.textContent)[0]||[...(st.tracks||[])].map(t=>D.tracks[t]?named(D.tracks[t][1],D.tracks[t][2]):t).slice(0,2).join(', ');
  ext.push(`${$('tback')?`<button class="sh-q" data-shclick="tback">${I.back}Songs</button>`:''}<span class="sh-chip">${esc(l)}<button data-shclick="tclear" title="show every sample again" aria-label="show every sample again">${I.x}</button></span>`);const r=tb.querySelector('[data-rack]');if(r)ext.push(`<button class="sh-q" data-rack="${esc(r.dataset.rack)}" data-rname="${esc(r.dataset.rname)}" title="${esc(r.title)}">Drum Rack</button>`)}
 const fb=listBar.querySelector('[data-sh=filters]'),fn=fs.length?`<em>${fs.length}</em>`:'';if(fb.shN!==fn){fb.shN=fn;fb.innerHTML=`${I.tri}Filters${fn}`}
 const h=[...ext,...chips].join('');chipBar.hidden=!h||listBar.hidden;if(chipBar.shH!==h){chipBar.shH=h;rewrite(chipBar,h,fb)}
 const n=st.tab==='F'?FAV.size:FN,ex=st.tab==='F'?`Export ${n} kept`:`Export ${n.toLocaleString()} listed`;if($('expbtn').textContent!==ex)$('expbtn').textContent=ex}
chipBar.addEventListener('click',e=>{const a=e.target.closest('[data-shoff]'),b=e.target.closest('[data-shclick]');if(a){const f=filters()[+a.dataset.shoff];if(f)f[2]()}else if(b&&$(b.dataset.shclick))$(b.dataset.shclick).click()});
aside.addEventListener('click',e=>{const g=e.target.closest('.sh-gh');if(g)open(g.parentNode,!g.parentNode.classList.contains('sh-open'))});

// ================= the list =================
// a row at rest is a waveform, what it is, where it comes from, key, tempo, length; its marks come with the pointer.
// (The page's own markers stay: #list .row[data-i], .grip, .name, .meta and the data- attributes.)
const takes=i=>C.takesOf?C.takesOf(i).length:0;
rowHTML=function(i){const s=S[i],k=FAV.has(s[F.path]),w=WORDS[i],tk=takes(i),vs=(D.variants[i]||[]).length;
 return `<div class="row sh-row${st.sel===i?' sel':''}${k?' sh-kept':''}" data-i="${i}"${TASTE.disliked.has(s[F.path])?' style="opacity:.35"':''}><span class="grip" title="drag into Live (press here and pull)"></span>${playBtn(i)}${wv(i,132,26)}
<div class="name">${dot(s[F.cat])}<span class="sh-cat">${esc(short(s[F.cat]))}</span>${esc(what(i))}${s[F.parent]?'<span class="sh-tk">edit</span>':''}${vs?`<span class="sh-tk">${vs} variation${vs>1?'s':''}</span>`:''}${tk>1?`<span class="sh-tk" data-takes="${i}" title="other takes of this in the same song: click to play through them all">${tk} takes</span>`:''}${C.GRAINY&&C.GRAINY.has(i)?'<span class="sh-tk" title="watery artifacts from pulling it out of the mix: it ranks lower">grainy</span>':''}</div>
<div class="meta">${esc(from(i))}<span class="sh-at">${at(s[F.start])}</span>${w?` <i class="lyr">“${esc(w.length>70?w.slice(0,70)+'…':w)}”</i>`:''}</div>
<span class="sh-n sh-key">${s[F.cam]?`<b>${s[F.cam]}</b> ${esc(s[F.key])}`:'—'}</span><span class="sh-n">${s[F.bpm]?Math.round(s[F.bpm]*10)/10:'free'}</span><span class="sh-n">${secs(s[F.dur])}</span>
<span class="sh-acts">${star(s[F.path],s[F.id],lbl(i))}${nope(s[F.path],s[F.id])}<button class="xp" data-sk="${i}" title="add to the sketch (A)">＋</button></span></div>`};
// a click on a row plays it and opens it; the row that is open plays or stops. (A capture: the page's own click selects)
$('list').addEventListener('click',e=>{const r=e.target.closest('.sh-row[data-i]');if(!r||e.target.closest('[data-fav],[data-nope],[data-sk],[data-takes],a'))return;
 e.stopPropagation();e.preventDefault();const i=+r.dataset.i,on=players.has(i);
 if(st.sel===i){toggle(i,null);return}if(on&&e.target.closest('[data-play]')){toggle(i,null);return}
 openAt(i,'list');if(!on)toggle(i,null)},true);
// open a sample, keeping its row in view as the list goes slim
function openAt(i,how){if(VIEW||st.tab==='M'||st.tab==='Y'){VIEW=null;C.setTab('S')}select(i,how)}
SH.open=openAt;
const keepRow=()=>{const r=st.sel!=null&&document.querySelector(`#list .row[data-i="${st.sel}"]`);if(r)r.scrollIntoView({block:'nearest'})};
cols.addEventListener('click',e=>{const b=e.target.closest('[data-shsort]');if(!b)return;const s=$('sort');s.value=s.value===b.dataset.shsort?'div':b.dataset.shsort;fire(s,'input','change')});
const _render=render;render=function(...a){if(st.tab!==lastTab){VIEW=null;lastTab=st.tab}const was=B.classList.contains('sh-openn');const r=_render.apply(this,a);
 if(st.tab==='S'||st.tab==='G'){const m=$('count').textContent.match(/^([\d,.]+)/);FN=st.tab==='S'&&m?+m[1].replace(/\D/g,''):filtered().length}
 paintFrame();if(was)keepRow();return r};
const _deselect=deselect;deselect=function(){const i=st.sel;_deselect();PAIR=null;paintFrame();if(i!=null){const r=document.querySelector(`#list .row[data-i="${i}"]`);if(r)r.scrollIntoView({block:'nearest'})}};

// ================= an open sample =================
let DET=false,SEND=false,PAIR=null,GWF='',AT=null;  // the details and the Send menu, open or not; the partner heard with it; the list's filter; the sample they belong to
const TOOLS={edopen:'editor',padsopen:'pads',chordsopen:'chordbox',midiopen:'midibox',playit:'shplaybox'};
const TILE={edopen:['Edit','trim, stretch, pitch, fades, loop'],padsopen:['Chop','playable chops on keys'],chordsopen:['Chords','progressions that fit its notes'],midiopen:['MIDI','its notes as a clip'],playit:['Playable','an instrument tuned to its chord'],
 sliceit:['Slice into pads','each hit a pad on its step, in the sketch'],kitaround:['Build a kit around this','into the sketch, then finds the rest'],
 xp:['Export to Ableton','into your User Library'],reveal:['Show in Finder','the file, selected'],dragpad:['Drag window','a window to drag from'],mxosadd:['To Studio','as a one-shot there'],col:['Collection','for a project in mind']};
// where each of the page's buttons goes: a tool under the waveform, a way into the sketch on the action line, a way out in the Send menu
const ORDER={make:['edopen','padsopen','chordsopen','midiopen','playit'],sketch:['sliceit','kitaround'],send:['xp','reveal','dragpad','mxosadd','col']};
const kindOf=b=>b.id||(b.dataset.xp!=null?'xp':b.dataset.col!=null?'col':b.dataset.sk!=null?'sk':b.dataset.del!=null?'del':b.dataset.fav!=null?'fav':b.dataset.play!=null?'play':'');
// a button of the page as a tile: its name, and a line on what it does (or on what it just did: the page writes there)
function dress(b){const k=kindOf(b),t=TILE[k];if(!t)return;if(b.querySelector(':scope>b')&&b.childElementCount===2)return;
 const said=b.shSet?clean(b.textContent):'';b.shSet=true;b.classList.add('sh-tile','sh-own');b.innerHTML=`<b>${t[0]}</b><em>${esc(said||(b.textContent.trim()==='✓'?'done':t[1]))}</em>`}
// the editor and the chops keep what was done in them: put away for another tool, they come back as they were
let edReady=null;{const _open=openEditor;openEditor=async function(i){edReady=null;await _open(i);if($('editor')&&!$('editor').hidden)edReady=i}}
const KEEP={edopen:{box:'editor',ready:i=>edReady===i&&ED&&ED.i===i&&ED.buf,off:()=>edStop(),on:()=>edDraw()},
 padsopen:{box:'pads',ready:i=>C.PADS.i===i&&C.PADS.buf&&$('pdrec'),off:()=>{if(C.PADS.loop)$('pdplay').click()},on:()=>{}}};
const workOf=k=>`${st.sel}|${k==='padsopen'&&PROJ.on?PROJ.key+'|'+PROJ.bpm:''}`;
function putAway(k){const w=KEEP[k],b=w&&$(w.box);if(!w||!w.ready(st.sel)){if($(k))$(k).click();return}w.off();b.hidden=true;b.shWork=workOf(k)}
function takeOut(k){const w=KEEP[k],b=w&&$(w.box);if(!b||!b.hidden||b.shWork!==workOf(k)||!w.ready(st.sel))return false;b.shWork=null;b.hidden=false;w.on();return true}
const tool=()=>Object.entries(TOOLS).find(([,box])=>$(box)&&!$(box).hidden)?.[0]||'';
SH.tool=tool;
function arrange(){const d=$('detail'),i=st.sel;if(i==null||!d.querySelector(':scope>.big'))return;const s=S[i];
 if(AT!==i){DET=SEND=false;PAIR=null;if(GWF!=='song')GWF='';AT=i}
 const q=x=>d.querySelector(x),kids=[...d.children],used=new Set(),take=e=>{if(e)used.add(e);return e};
 const sv=mk(`<article class="sh-sv"><div class="sh-one"><header class="sh-hdr"><div class="sh-id"><div class="sh-crumb">${dot(s[F.cat])}<b>${esc(s[F.cat])}</b> <span>${esc(s[F.sub])}</span></div><h3 class="sh-h"></h3><div class="sh-facts"></div><button class="sh-dline" data-shgr="details" aria-expanded="false">${I.tri}<span>Details</span><em></em></button></div>
  <div class="sh-sendw"><button class="sh-sendb" data-shgr="send" aria-expanded="false" aria-haspopup="true">Send${I.tri}</button><div class="sh-pop" data-shs="send" hidden></div></div></header>
  <div class="sh-det" data-shs="details" hidden><div class="sh-facts2"></div><div class="sh-do"></div><div class="sh-more"></div></div>
  <div class="sh-hear"><div class="sh-hearb" title="play or stop">${playBtn(i,'sh-big')}<div class="sh-wave">${wv(i,984,104,'sh-main')}<div class="sh-over"></div></div></div><span class="sh-grip" title="drag into Live (Send, then Drag window, for a window to drag from)">${I.grip}</span></div>
  <div class="sh-lane" hidden></div><div class="sh-set sh-toolrow"><span class="sh-well sh-tabs" data-shs="make"></span><span class="sh-m sh-hint"></span></div><div class="sh-set sh-pj"></div><div class="sh-box"></div>
  <div class="sh-act"></div></div><section class="sh-gw"></section></article>`);
 const $s=x=>sv.querySelector(x);
 // the name, with its star
 const big=take(q('.big'));if(!s[F.artist]&&/^\s*—/.test(big.textContent)||mixed(i))big.textContent=from(i);$s('.sh-h').append(big);const row=q(':scope>div:has(#edopen)');take(row);
 const bs=[...row.querySelectorAll('button')],by={};bs.forEach(b=>by[kindOf(b)]=b);
 $s('.sh-h').append(by.fav);by.play&&by.play.remove();
 $s('.sh-facts').textContent=[s[F.cam]?`${s[F.cam]} ${s[F.key]}`:'no key',s[F.note]&&s[F.kind]!=='oneshot'?`root ${s[F.note]}`:'',s[F.bpm]?`${s[F.bpm]} bpm`:'free',s[F.kind]==='loop'&&s[F.bars]?`${s[F.bars]} bar${s[F.bars]>1?'s':''}`:'',secs(s[F.dur]),`from ${at(s[F.start])}`].filter(Boolean).join(' · ');
 // the tools, under the waveform they work on; the ways out, in the menu under Send; the ways into the sketch wait for the action line
 const make=$s('[data-shs=make]'),send=$s('[data-shs=send]');
 ORDER.make.forEach(k=>{if(by[k]){dress(by[k]);make.append(by[k]);delete by[k]}});make.hidden=!make.children.length;
 ORDER.send.forEach(k=>{if(by[k]){dress(by[k]);send.append(by[k]);delete by[k]}});
 send.append(mk(`<button class="sh-tile sh-own" data-id="${s[F.id]}" title="copy the id: paste it into Live's browser to find the file"><b>Copy id</b><em>${s[F.id]}</em></button>`));
 {const c=send.querySelector('[data-col]');c&&send.append(c)}  // (last: its list of collections opens under it, over nothing else in the menu)
 const xpn=$('xpname'),xpb=send.querySelector('[data-xp]');if(xpn&&xpb){xpb.after(mk('<div class="sh-sendset"><span class="sh-lb">Export folder</span><span class="sh-m sh-xpath"></span></div>'));send.querySelector('.sh-lb').after(xpn)}
 const intoSketch=ORDER.sketch.map(k=>{const b=by[k];if(b){dress(b);delete by[k]}return b}).filter(Boolean);
 // the details: the facts, what corrects them, and whatever has no other place
 const kv=take(q('.kv')),path=take(q(':scope>.path')),facts=$s('.sh-facts2');if(kv)facts.append(kv);if(path){kv.append(mk('<span>File</span>'),path)}
 const doB=$s('.sh-do'),more=$s('.sh-more');
 if(by.whybtn){by.whybtn.textContent='Why this';by.whybtn.prepend(mk(I.tri));doB.append(by.whybtn)}delete by.whybtn;
 const hide=mk(nope(s[F.path],s[F.id]));hide.innerHTML='Hide';hide.className='sh-hide';hide.classList.toggle('on',TASTE.disliked.has(s[F.path]));hide.title='not for me (X)';doB.append(hide);
 if(by.del){by.del.textContent='Delete';doB.append(by.del);delete by.del}
 if(by.holdit){const h=$s('.sh-pj');by.holdit.innerHTML='Hold';by.holdit.className='sh-dotb';$s('.sh-toolrow').append(mk('<span class="sh-hold"></span>'));$s('.sh-hold').append(by.holdit,mk('<span class="sh-m"></span>'));delete by.holdit}
 const add=by.sk;delete by.sk;delete by.fav;delete by.play;
 Object.values(by).forEach(b=>doB.append(b));  // a button added since: here, in view
 const pj=take($('pjinfo'));if(pj)$s('.sh-pj').append(pj);
 ['dmeta','whybox'].forEach(id=>{const e=$(id);if(e){used.add(e);more.append(e)}});
 if($s('#playit'))$s('.sh-box').append(mk(`<div id="shplaybox" class="ed" hidden></div>`));
 Object.values(TOOLS).forEach(id=>{const e=id!=='shplaybox'&&take($(id));if(e)$s('.sh-box').append(e)});
 // the action line, and what goes with it
 const act=$s('.sh-act');if(add){add.className='sh-pri sh-own';act.append(add)}act.append(mk(`<button class="sh-pri" data-sh="addboth" hidden>${I.plus}Add both to sketch</button>`),mk(`<span class="sh-in" hidden>${I.check}In the sketch</span>`),mk('<button class="sh-q" data-shpair="save" hidden title="keep this pair as a saved sketch, to open later">Save the pair</button>'),mk('<button class="sh-q" data-shpair="off" hidden title="back to the open sample by itself">Without the partner</button>'),mk('<span class="sh-paira"></span>'),...intoSketch);
 const gw=$s('.sh-gw'),vars=take($('vars')),tk=take($('tkbox')),gow=$('gowith')||mk('<div id="gowith"></div>');
 gw.append(mk('<div class="sh-gh2"></div>'),gow);if(vars)gw.append(vars);if(tk)gw.append(tk);
 used.add($('back'));used.add($('dclose'));
 kids.forEach(k=>{if(used.has(k)||!k.isConnected||k.contains(gow)&&k!==gow)return;if(k.tagName==='H2'||k.classList.contains('hint')||k.tagName==='svg'||k.id==='gowith'||k.querySelector('#back'))return;if(k.matches('.badge,.sub:not([id])')&&!k.querySelector('button,a,input'))return;if(k.matches('.prow')&&k.querySelector('[data-pair]'))return;more.append(k)});
 $('dclose').className='sh-real2';attic.querySelectorAll('.sh-old').forEach(x=>x.remove());
 d.replaceChildren(sv);d.append(Object.assign($('dclose')||mk('<button id="dclose"></button>'),{}));
 d.scrollTop=0;fillGW();paintSample()}
// the panel, again whenever something in it changed
function paintSample(){const d=$('detail'),i=st.sel,sv=d.querySelector('.sh-sv');if(!sv||i==null)return;const s=S[i],T=tool();
 sv.querySelectorAll('.sh-tile').forEach(b=>{dress(b);b.classList.toggle('sh-cur',!!(T&&b.id===T||b.dataset.col!=null&&$('colpop')&&!$('colpop').hidden))});
 // Details says what it holds while it is shut, and opens under its own line; Send's menu hangs from its button
 const say=[s[F.inst].replace('_',' '),s[F.tags].slice(0,3).join(', '),s[F.genre]].filter(Boolean).join(' · ');
 sv.querySelectorAll('[data-shgr]').forEach(b=>{const on=b.dataset.shgr==='send'?SEND:DET;b.classList.toggle('sh-open',on);b.setAttribute('aria-expanded',on);const e=b.querySelector('em'),t=on?'':say;if(e&&e.textContent!==t)e.textContent=t});
 sv.querySelector('[data-shs=details]').hidden=!DET;sv.querySelector('[data-shs=send]').hidden=!SEND;
 const xh=sv.querySelector('.sh-xpath');if(xh)xh.textContent='User Library / Samples / DigitalCrate / '+xpName();
 const dsb=sv.querySelector('.sh-delsong [data-delsong]');if(dsb&&dsb.dataset.armed!=='1'&&dsb.textContent!=='Delete this song’s samples')dsb.textContent='Delete this song’s samples';
 const wb=$('whybtn');if(wb&&$('whybox')){wb.classList.toggle('sh-open',!$('whybox').hidden)}
 const hb=$('holdit');if(hb){const on=players.has('hold'),l=C.LOOPS[i],m=hb.nextElementSibling,t=`${on?'going round its loop':'on its loop'}${l?`, ${l[0].toFixed(1)} – ${l[1].toFixed(1)} s`:''}`;hb.classList.toggle('on',on);if(m.textContent!==t)m.textContent=t}
 sv.dataset.tool=T;sv.querySelector('.sh-pj').hidden=!($('pjinfo')&&$('pjinfo').textContent.trim()&&PROJ.on);
 // the lane of a partner, and the one filled button
 const lane=sv.querySelector('.sh-lane'),act=sv.querySelector('.sh-act');if(PAIR==null){lane.hidden=true;lane.shI=null}else if(lane.shI!==PAIR){const p=S[PAIR];lane.shI=PAIR;lane.hidden=false;
  lane.innerHTML=`<div class="sh-lb2">${dot(p[F.cat])}<span class="sh-lb">${esc(short(p[F.cat]))}</span> ${esc(what(PAIR))}<span class="sh-m">${esc(from(PAIR))}</span><span class="sh-kt">${[p[F.cam]?`${p[F.cam]} ${p[F.key]}`:'no key',p[F.bpm]?p[F.bpm]+' bpm':'free'].join(' · ')}</span></div>${wv(PAIR,984,40,'sh-second')}`}
 const inn=j=>inSketch(j),me=inn(i),both=PAIR!=null&&me&&inn(PAIR),b1=act.querySelector('[data-sk]'),b2=act.querySelector('[data-sh=addboth]'),done=PAIR==null?me:both;
 act.hidden=!!T;if(b1){b1.hidden=PAIR!=null||me;if(b1.textContent!=='Add to sketch')b1.innerHTML=I.plus+'Add to sketch'}
 b2.hidden=PAIR==null||done;act.querySelector('.sh-in').hidden=!done;act.querySelectorAll('[data-shpair]').forEach(b=>b.hidden=PAIR==null);
 const live=tray.querySelector('[data-sh=live]');live.classList.toggle('sh-pri',liveIsNext());
 sv.querySelectorAll('.sh-prow').forEach(r=>{const j=+r.dataset.shj;r.classList.toggle('sh-playing',PAIR===j);const a=r.querySelector('[data-sk]');if(a&&a.shIn!==inn(j)){a.shIn=inn(j);a.innerHTML=inn(j)?I.check:I.plus;a.title=inn(j)?'in the sketch':'add to the sketch'}});
 SH.paints.forEach(f=>f(sv,i));sayTool()}
// beside the tools, a line on what the one pointed at does, or else the one in use
function sayTool(){const sv=$('detail').querySelector('.sh-sv'),h=sv&&sv.querySelector('.sh-hint');if(!h)return;
 const t=sv.querySelector('.sh-tabs .sh-tile:hover')||sv.querySelector('.sh-tabs .sh-tile.sh-cur'),e=t&&t.querySelector('em'),x=e?e.textContent:'';if(h.textContent!==x)h.textContent=x}
$('detail').addEventListener('mouseover',sayTool);$('detail').addEventListener('mouseleave',sayTool);
const inSketch=j=>SK.lanes.some(l=>l.i===j||(l.pads&&l.pads.some(p=>p.i===j)));
const liveIsNext=()=>SK.lanes.length>0&&(!isOpen()||(tool()?!!SH.toolDone:inSketch(st.sel)&&(PAIR==null||inSketch(PAIR))));

// ---------- goes well with: one list, filtered on its own line
const song=i=>trk(S[i][F.tid]).filter(j=>j!==i);
function prowHTML(j,sc,h,v,same){const t=S[j];return `<div class="sh-prow${PAIR===j?' sh-playing':''}" data-shj="${j}"><button class="play sh-play" data-pair="${j}" title="play it with the open sample, or stop">${I.play}${I.stop}</button>${wv(j,150,24)}
<span class="name">${dot(t[F.cat])}<span class="sh-cat">${esc(short(t[F.cat]))}</span>${esc(what(j))}</span><span class="meta">${same?`${at(t[F.start])} · ${t[F.cam]?t[F.cam]+' '+esc(t[F.key]):'no key'} · ${secs(t[F.dur])}`:esc(from(j))}</span>
<span class="sh-pmore"><button class="sh-alone" data-shalone="${j}" title="hear it without the open sample">Alone</button><button data-savepair="${j}" title="keep the two as a saved sketch">Save pair</button>${star(t[F.path],t[F.id],lbl(j))}${nope(t[F.path],t[F.id])}<button data-go="${j}" title="open it (Enter)">→</button></span>
<span class="sh-n"${sc==null?'':` title="harmony ${h} · vibe ${v}"`}>${sc==null?'':Math.round(sc*100)}</span><button class="xp" data-sk="${j}" title="add to the sketch">＋</button></div>`}
goHTML=function(i){if(P[i]===null)return '<div class="sh-m" id="goload">What goes well with it is listed here a few minutes after the music stops.</div>';
 if(!P_READY)return '<div class="sh-m" id="goload">loading what goes with it…</div>';
 if(P_FAIL&&!(P[i]||[]).length)return '<div class="sh-m">What goes with it did not load (Browser-partners.js is missing). Rebuild with <code>digitalcrate build</code>.</div>';
 const was=st.gcat;st.gcat=['song','vars','takes'].includes(GWF)?'':GWF;const l=goList(i);st.gcat=was;
 setTimeout(paintGWHead,0);return l.map(([j,sc,h,v])=>prowHTML(j,sc,h,v)).join('')||'<div class="sh-m">Nothing in the library fits it yet.</div>'};
function paintGWHead(){const i=st.sel,h=document.querySelector('.sh-gh2');if(!h||i==null)return;const pool=P_READY?goPool(i):[],cnt={};pool.forEach(([j])=>{const c=S[j][F.cat];cnt[c]=(cnt[c]||0)+1});
 const vs=(D.variants[i]||[]).length,tk=takes(i),b=(k,t,n,a)=>`<button ${a} class="${GWF===k?'sh-on':''}">${t}<em>${n}</em></button>`;
 const x=`<b>Goes well with</b><span class="sh-well">${b('','All',pool.length,'data-gcat="" data-rel="go"')}${CATS.filter(c=>cnt[c]).map(c=>b(c,dot(c)+esc(short(c)),cnt[c],`data-gcat="${esc(c)}"`)).join('')}${b('song','Same song',song(i).length,'data-rel="song"')}${vs?b('vars','Variations',vs,'data-shgw="vars"'):''}${tk>1?b('takes','Takes',tk,'data-shgw="takes"'):''}</span><span class="sh-sp"></span>${GWF==='song'||GWF==='vars'||GWF==='takes'?'':'<span class="sh-fit">Fit</span>'}`;
 if(h.shH!==x){h.shH=x;rewrite(h,x)}}
function fillGW(){const i=st.sel,g=$('gowith');if(i==null||!g)return;if(GWF==='vars'&&!$('vars')||GWF==='takes'&&!$('tkbox'))GWF='';
 g.hidden=GWF==='vars'||GWF==='takes';if($('vars'))$('vars').hidden=GWF!=='vars';if($('tkbox'))$('tkbox').hidden=GWF!=='takes';
 if(GWF==='song'){const l=song(i);g.innerHTML=(l.map(j=>prowHTML(j,null,0,0,true)).join('')||'<div class="sh-m">Nothing else was cut from this song.</div>')+(SERVED?`<div class="sh-delsong"><button data-delsong="${S[i][F.tid]}" title="delete every sample cut from this song, except what you kept and your edits">Delete this song’s samples</button><span class="sh-m">Kept samples and your edits stay.</span></div>`:'')}
 else if(!g.hidden)g.innerHTML=goHTML(i);
 paintGWHead();mark()}
// its clicks: a filter, a row (hear it with the open sample), an arrow (open it)
$('detail').addEventListener('click',e=>{const d=$('detail'),i=st.sel;if(i==null)return;const stop=()=>{e.stopPropagation();e.preventDefault()};
 const f=e.target.closest('.sh-gh2 button');if(f){stop();GWF=f.dataset.shgw||(f.dataset.rel==='song'?'song':f.dataset.gcat||'');fillGW();return}
 const g=e.target.closest('[data-shgr]');if(g){stop();if(g.dataset.shgr==='send')SEND=!SEND;else DET=!DET;paintSample();return}
 const t=e.target.closest('.sh-tile');if(t&&TOOLS[t.id]){const o=tool();if(o&&o===t.id&&KEEP[o]&&KEEP[o].ready(i)){stop();putAway(o);paintSample();return}if(o&&o!==t.id)putAway(o);if(takeOut(t.id)){stop();paintSample();return}if(t.id==='playit'&&!SH.making){stop();$('shplaybox').hidden=!$('shplaybox').hidden;paintSample()}return}
 if(e.target.closest('.sh-hearb')){if(e.target.closest('#edc,.sh-sl'))return;stop();if(SH.hear&&SH.hear())return;if(PAIR!=null&&players.has(i)){stopAll();return}if(PAIR!=null){playTogether([i,PAIR]);return}toggle(i,null);return}
 const go=e.target.closest('[data-go]');if(go&&go.closest('.sh-prow')){stop();openPartner(+go.dataset.go);return}
 const r=e.target.closest('.sh-prow');if(r&&!e.target.closest('[data-fav],[data-nope],[data-sk],[data-savepair],.sh-alone')){stop();const j=+r.dataset.shj;
  if(PAIR===j&&players.has(j)){stopAll();return}PAIR=j;playTogether([i,j]);paintSample();return}
 const al=e.target.closest('[data-shalone]');if(al){stop();PAIR=null;const j=+al.dataset.shalone;if(players.has(j)&&players.size>1)stopAll();toggle(j,null);paintSample();return}
 if(e.target.closest('[data-shpair=off]')){stop();if(players.has(PAIR))stopAll();PAIR=null;paintSample();return}
 const p=e.target.closest('[data-shpair=save]');if(p){stop();const b=mk(`<button hidden data-savepair="${PAIR}"></button>`);d.append(b);b.click();b.remove();return}
 const v=e.target.closest('.vrow');if(v&&!e.target.closest('button')){stop();v.querySelector('[data-vk]').click()}},true);
// Send's menu shuts on a press anywhere else, and on Escape before anything else hears it
document.addEventListener('pointerdown',e=>{if(SEND&&!e.target.closest('.sh-sendw')){SEND=false;paintSample()}},true);
window.addEventListener('keydown',e=>{if(!SEND||e.key!=='Escape')return;SEND=false;paintSample();const b=document.querySelector('.sh-sendb');b&&b.focus({preventScroll:true});e.preventDefault();e.stopImmediatePropagation()},true);
// the page's own waveform-less row click for variations by keyboard: the list turns to them
{const pv=playVar;playVar=function(k){if(isOpen()&&$('vars')&&GWF!=='vars'){GWF='vars';fillGW()}return pv(k)}}
PANEL.before.push(()=>{st.rel='go';st.gcat='';if(VIEW||st.tab==='M'||st.tab==='Y'){VIEW=null;C.setTab('S')}});
PANEL.after.push(()=>{const was=B.classList.contains('sh-openn');arrange();paintFrame();if(!was)keepRow()});
// a partner opened goes on sounding; what it was heard with stops
function openPartner(j){select(j,'go');if(!players.has(j)){toggle(j,null);return}
 players.forEach((a,k)=>{if(k!==j){a.pause();endListen(k,a);players.delete(k)}});setNP(S[j][F.path],S[j][F.id],lbl(j),j);mark();SH.lit()}
// both, one after the other: they are laid in the order they are heard
async function addBoth(i,j){if(!inSketch(i))await C.skAdd(i);if(!inSketch(j))await C.skAdd(j)}

// ================= the tray =================
// adding to the sketch leaves it closed: the tray shows the lane. It opens for the triangle, and for what opens a sketch
{let v=SK.open,may=0;Object.defineProperty(SK,'open',{configurable:true,get:()=>v,set:x=>{if(x&&!v&&performance.now()>may)return;may=0;v=!!x}});
 window.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('#skbtn,#skshow,#sliceit,#kitaround,#racksk,[data-skopen],[data-skload],[data-kitsk],[data-setsk],[data-colsk]'))may=performance.now()+20000},true);
 SH.letOpen=()=>{may=performance.now()+20000}}
function paintTray(){const n=SK.lanes.length,b=$('skbtn'),x=`${I.tri}Sketch${n?`<em>${n}</em>`:''}`;if(b.shH!==x||!b.querySelector('.sh-tri')){b.shH=x;b.innerHTML=x}
 b.classList.toggle('sh-open',!!SK.open);b.setAttribute('aria-expanded',!!SK.open);b.title=SK.open?'close the sketch':'open the sketch';B.classList.toggle('sh-skopen',!!SK.open);
 const l=tray.querySelector('.sh-lanes'),h=n?SK.lanes.map((a,k)=>a.type==='drums'?`<span class="sh-ln">${dot('Percussion')}Drums · ${a.pads.length} pad${a.pads.length===1?'':'s'}</span>`:S[a.i]?`<button class="sh-ln${a.mute?' sh-mute':''}" data-shlane="${a.i}" title="${esc(from(a.i))}: open it">${dot(S[a.i][F.cat])}${wv(a.i,66,18)}${esc(short(S[a.i][F.cat]))} · ${esc(what(a.i))}</button>`:'').join(''):'<span class="sh-m sh-none">empty</span>';
 if(l.shH!==h){l.shH=h;l.innerHTML=h}l.hidden=!!SK.open;
 const live=tray.querySelector('[data-sh=live]');live.disabled=!n;live.classList.toggle('sh-pri',liveIsNext());
 tray.querySelector('[data-sh=link]').classList.toggle('sh-lit',!!PROJ.link);
 const np=$('np'),mine=NP&&NP.i!=null&&NP.i===st.sel&&isOpen()||PAIR!=null&&isOpen()&&NP&&NP.i===PAIR;np.classList.toggle('sh-quiet',!!mine);
 const snd=players.size||(ED&&ED.P)||SK.playing;$('stop').classList.toggle('sh-quiet',!snd);
 tray.classList.toggle('sh-sounding',!np.hidden&&!mine)}
const _drawNP=drawNP;drawNP=function(...a){const r=_drawNP.apply(this,a),np=$('np');
 if(!np.hidden&&NP){const i=NP.i,b=$('npshow'),l=np.querySelector('.lbl'),t=i!=null&&S[i]&&!NP.edit&&!/variation/.test(NP.label||'')?`${dot(S[i][F.cat])}${esc(short(S[i][F.cat]))} · ${esc(what(i))}<span class="sh-m">${esc(from(i))}</span>`:esc(clean(NP.label||''));
  if(l)l.innerHTML=t+(SK.playing?'<span class="sh-m">with the sketch</span>':'');if(b){b.textContent='Open';b.title='open it'}}
 if(isOpen())paintSample();paintTray();litGo();return r};
tray.addEventListener('click',e=>{const b=e.target.closest('[data-shlane]');if(b){openAt(+b.dataset.shlane,'go');return}});
// Open in Live is the sketchpad's own Live set button: with the sketch closed, it is drawn for the length of the click
function inSketchpad(id){if(!SK.lanes.length)return;const was=SK.open;if(!was){SH.letOpen();SK.open=true;C.drawSK();if(SH.keepBars)SH.keepBars()}const b=$(id);if(b)b.click();if(!was){SK.open=false;C.drawSK()}paintFrame()}
const openLive=()=>inSketchpad('skals');
// ⌘S with the sketch closed saves it too
window.addEventListener('keydown',e=>{if(!(e.metaKey||e.ctrlKey)||e.shiftKey||e.altKey||e.key.toLowerCase()!=='s'||SK.open||!SK.lanes.length||st.tab==='M'||VIEW==='mixtape')return;e.preventDefault();e.stopImmediatePropagation();inSketchpad('sksave')},true);
// Enter on a button reached by keyboard presses it (elsewhere it edits the open sample)
B.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&e.target.matches('button:focus-visible,a:focus-visible,summary:focus-visible'))e.stopPropagation()});
// in Import, Check a mix and Settings the arrows scroll: they do not walk a list that is not there
B.addEventListener('keydown',e=>{if((VIEW||st.tab==='Y')&&['ArrowDown','ArrowUp','j','k'].includes(e.key)&&!e.metaKey&&!e.ctrlKey&&!e.altKey)e.stopPropagation()});

// ================= what is sounding: the played part of each waveform is lit =================
let lit=new Map(),raf=0,gid=0;
function litGo(){if(!raf&&players.size)raf=requestAnimationFrame(litTick)}
function litTick(){raf=0;const seen=new Set();players.forEach((a,i)=>{if(typeof i!=='number'||!a||!(a.duration>0)||!isFinite(a.duration))return;const p=Math.min(1,a.currentTime/a.duration)*100;if(i===st.sel)$('detail').style.setProperty('--shp',p.toFixed(2));  // (how far the open sample has got: Play's ring, and the line on its waveform)
  document.querySelectorAll(`svg[data-shw="${i}"]`).forEach(v=>{let g=lit.get(v);if(!g){const id='shg'+(++gid);v.insertAdjacentHTML('afterbegin',`<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="0" x2="${v.viewBox.baseVal.width}" y1="0" y2="0"><stop class="sh-lit"/><stop class="sh-dim"/></linearGradient>`);g=v.querySelectorAll('stop');v.style.setProperty('--shg',`url(#${id})`);v.classList.add('sh-sound');lit.set(v,g)}
   g[0].setAttribute('offset',p+'%');g[1].setAttribute('offset',p+'%');seen.add(v)})});
 lit.forEach((g,v)=>{if(!seen.has(v)){v.classList.remove('sh-sound');v.querySelector('linearGradient')?.remove();lit.delete(v)}});
 document.querySelectorAll('.sh-row,.sh-hearb').forEach(r=>{const i=+(r.dataset.i??st.sel);r.classList.toggle('sh-playing',players.has(i))});
 document.querySelectorAll('.sh-prow').forEach(r=>r.firstElementChild.classList.toggle('playing',players.has(+r.dataset.shj)));
 if(players.size)raf=requestAnimationFrame(litTick)}
SH.lit=litTick;

// ================= the frame's own clicks =================
document.addEventListener('click',e=>{const b=e.target.closest('[data-sh]');if(b){const k=b.dataset.sh;
  if(['library','sketches','mashup','mixtape','import','check','settings'].includes(k))goTo(k);
  else if(k==='filters')RAIL.on=!RAIL.on;else if(k==='close')deselect();else if(k==='prev')goBack();
  else if(k==='clearall'){filters().forEach(f=>{if(f[0]!=='genre')f[2]();else $('genres').querySelectorAll('.on').forEach(b=>b.click())});  // (what is left out of every visit stays left out)
   $('excl').querySelectorAll('input').forEach(b=>{if(b.checked!==EXS.has(b.dataset.ex))b.click()})}
  else if(k==='view')openMenu(b,VIEWS.map(([v,t])=>({t,on:st.tab===v,note:{A:'by artist, album and song',C:'today’s picks for you',G:'laid out by sound'}[v],act:()=>tabGo(v)})),{cls:'sh-wide'});
  else if(k==='addboth'){if(PAIR!=null)addBoth(st.sel,PAIR)}else if(k==='live')openLive();
  else if(k==='link'){const m=openMenu(b,[linkBox]);if(m)MENU.off=()=>attic.append(linkBox)}
  return}
 const s=e.target.closest('[data-shsub]');if(s){if(st.sel!=null)deselect();const k=s.dataset.shsub;if(k==='Y')tabGo('Y');else SH.show(k)}});
document.addEventListener('click',e=>{if(!VIEW)return;const b=e.target.closest('#'+Object.values(tabs).join(',#')+',#tabC,#tabG,#tabY,#tabM');if(b)VIEW=null},true);
// / finds from anywhere in the list, an open sample included
window.addEventListener('keydown',e=>{if(e.key!=='/'||e.metaKey||e.ctrlKey||e.altKey||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||st.tab==='M')return;if(placeOf()!=='library')goTo('library');else if(st.sel!=null)deselect()},true);
// Enter with a partner sounding opens it; the arrow at its row's end does the same
window.addEventListener('keydown',e=>{if(e.key!=='Enter'||e.metaKey||e.ctrlKey||e.altKey||/^(INPUT|TEXTAREA|SELECT|BUTTON|A)$/.test(e.target.tagName)||PAIR==null||!isOpen()||!players.has(PAIR))return;e.preventDefault();e.stopImmediatePropagation();openPartner(PAIR)},true);

// ================= kept up to date =================
let due=false;const soon=()=>{if(due)return;due=true;queueMicrotask(()=>{due=false;tidy()})};
const ZONES='#detail,#sk,#modalBody,#mcwrap,#list,#shplace,#shtray';
let fresh=new Set();
function tidy(){if(isOpen())arrange();SH.dress.forEach(f=>f());note(seen.takeRecords());if(st.tab!=='M'||VIEW){fresh.forEach(n=>{if(!n.isConnected)return;if(n.nodeType===3){words(n);return}const w=document.createTreeWalker(n,NodeFilter.SHOW_TEXT),l=[];while(w.nextNode())l.push(w.currentNode);l.forEach(words);
   if(n.closest(ZONES))[n,...n.querySelectorAll('select,input[type=range],input[type=number]')].forEach(x=>{if(x.shProxy||x.dataset.slide!=null)return;   // (data-slide: a slider that stays one)
    if(x.matches('select'))pick(x);else if(x.matches('input[type=range],input[type=number]'))num(x)})})}
 fresh=new Set();if(isOpen())paintSample();paintTray();syncAll();seen.takeRecords()}
const note=rs=>rs.forEach(r=>{if(r.target.closest&&r.target.closest('.sh-wv,.mx,#npbar'))return;if(r.type==='characterData')fresh.add(r.target);else r.addedNodes.forEach(n=>{if(n.nodeType===3||n.nodeType===1&&!n.closest('.sh-wv,.mx'))fresh.add(n)})});
// (where the sketch is, written on every frame of its playing, is not news)
const still=r=>{const e=r.target.nodeType===1?r.target:r.target.parentElement;return !!e&&!!e.closest('#skpos,.sh-skpos')};
const seen=new MutationObserver(rs=>{rs=rs.filter(r=>!still(r));if(!rs.length)return;note(rs);soon()});
seen.observe(B,{childList:true,characterData:true,subtree:true,attributes:true,attributeFilter:['hidden']});
document.addEventListener('change',()=>setTimeout(syncAll,0));document.addEventListener('input',()=>setTimeout(syncAll,0));document.addEventListener('click',()=>setTimeout(()=>{syncAll();paintTray()},0));
Object.assign(SH,{named,soon,tidy,paintSample,inSketch,litGo,openAt,pair:()=>PAIR,tab:tabGo,fire,words,place,placeOf,isOpen,listBar,subBar,searchBox,ways,sortP,sortWrap,viewBtn,attic,tray,cols,SHOWN:()=>FN});
Object.defineProperty(SH,'VIEW',{get:()=>VIEW,set:v=>{VIEW=v}});
fresh.add(B);if(st.sel!=null)arrange();if(st.tab==='F'&&favView()!=='list')tabGo('F');render();tidy();
// the tools of an open sample, laid out along its waveform; then the views and places, the Mixtape, and the sketchpad
['shell-tools.js','shell-places.js','shell-playing.js','beat1.js','mixtape-view.js','mixtape-live.js','mixtape-deck.js','mixtape-orders.js','mixtape-offers.js','mixtape-set.js','mixtape-sound.js','mixtape-timeline.js','mixtape.js','shell-sketch.js'].forEach(f=>{const t=document.createElement('script');t.async=false;t.src='studio/'+f;document.head.append(t)});
})();
