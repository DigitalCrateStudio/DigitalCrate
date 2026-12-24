// The other frame's sketchpad: it opens in place, up from the tray. shell.js loads this last. The page's own code
// (drawSKBody, drumLaneHTML) draws every control and answers it; here a lane is put on one line (on, what it is, how it
// plays, its waveform, its level, solo, more), and the head is Play, the name, Save, and two folds: Arrange and Out.
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH)return;
const {mk,I,num,pick,dot,short,what,from,tray,attic}=SH,sk=$('sk'),set=(e,t)=>{if(e&&e.textContent!==t)e.textContent=t};
const once=(e,k)=>{if(!e||e['sh_'+k])return false;e['sh_'+k]=true;return true};
const up1=l=>l.childNodes.forEach(n=>{if(n.nodeType===3&&/^\s*[a-z]/.test(n.nodeValue))n.nodeValue=n.nodeValue.trim().replace(/^[a-z]/,c=>c.toUpperCase())+' '});
let FOLD='';  // the head's open fold: arr, out or none

// ---------- the tray's part: tap beside the tempo while the sketch is open; stop and where it is while it plays closed
const tap=mk('<button class="sh-q" id="shtap" title="tap the beat to set the tempo" hidden>Tap</button>'),mini=mk(`<span class="sh-skmini" hidden><button class="sh-q" title="stop the sketch">${I.stop}<span>Stop</span></button><span class="sh-m sh-skpos"></span></span>`);
tray.querySelector('.sh-proj [data-shv=pjbpm]').after(tap);tray.querySelector('.sh-skh').after(mini);
tap.onclick=()=>{const b=$('sktap');if(b)b.click()};mini.firstElementChild.onclick=()=>C.skStop();
setInterval(()=>{if(!mini.hidden){const p=$('skpos');set(mini.lastElementChild,p?p.textContent:'')}},120);

// ---------- the head
const TILES=[['skbounce','Bounce','the mix as one new sample, kept'],['skstems','Stems','one WAV for each lane, all from bar 1'],['skexp','Export to Ableton','copies in the sketch’s key and tempo, and a Drum Rack']];
function dressHead(){const h=sk.querySelector('.skhead');if(!h||!once(h,'d'))return;const live=tray.querySelector('[data-sh=live]'),tempo=tray.querySelector('[data-shv=pjbpm]');
 const at={};h.querySelectorAll('[id]').forEach(x=>at[x.id]=x);const g=id=>at[id],hq=h.querySelector('.hq'),bars=g('skbars'),arr=g('skarr'),sec=g('sksec');
 const back=mk('<span hidden></span>');back.append(g('skhide'),h.querySelector('.skbpm'),g('skals'));g('skhide').shProxy=$('skbtn');g('skals').shProxy=live;back.querySelectorAll('.skbpm :is(button,input)').forEach(x=>x.shProxy=x.id==='sktap'?tap:tempo);
 const play=g('skplay'),b=(k,t)=>mk(`<button class="sh-q" data-shskf="${k}" aria-expanded="false">${I.tri}${t}<b></b></button>`);
 play.className='sh-q sh-skp';play.innerHTML=SK.playing?`${I.stop}<span>Stop</span>`:`${I.play}<span>Play</span>`;
 const pos=g('skpos');pos.className='sh-m';g('skname').placeholder='Sketch name';g('skname').removeAttribute('style');
 g('skundo').textContent='Undo';g('skredo').textContent='Redo';g('skclear').textContent='Clear';[...'skundo skredo skclear sksave'.split(' ')].forEach(k=>{g(k).className=g(k).className.replace('tbtn','')+' sh-q'});
 h.replaceChildren(play,pos,g('skname'),g('sksave'),b('arr','Arrange'),b('out','Out'),mk('<span class="sh-sp"></span>'),...(hq?[hq]:[]),g('skundo'),g('skredo'),g('skclear'),back);
 const fa=mk('<div class="sh-skf" data-shskb="arr"></div>'),fo=mk('<div class="sh-skf" data-shskb="out"></div>');h.after(fa,fo);
 fa.append(arr,sec,mk('<span class="sh-m sh-arrsay"></span>'));arr.removeAttribute('style');arr.placeholder='AABA';pick(sec,{label:'Section'});
 fo.append(bars);pick(bars,{label:'Length'});TILES.forEach(([id,t,d])=>{const x=g(id);x.className='sh-tile sh-own';x.innerHTML=`<b>${t}</b><em>${d}</em>`;fo.append(x)});fo.append(mk('<span class="sh-m">Open in Live, below, writes a Live set of the same length.</span>'))}
// the length chosen for a bounce, stems or a Live set stays, until the arrangement gives the song another one
let bars={v:'',song:''};const songLen=()=>{const o=$('skbars')&&[...$('skbars').options].find(x=>/song/i.test(x.textContent));return o?o.value:''};
SH.keepBars=()=>{const s=$('skbars');if(!s||s.shKept)return;s.shKept=true;if(bars.v&&bars.song===songLen()&&[...s.options].some(o=>o.value===bars.v))s.value=bars.v};
sk.addEventListener('change',e=>{if(e.target.id==='skbars')bars={v:e.target.value,song:songLen()}},true);
function paintHead(){SH.keepBars();const h=sk.querySelector('.skhead');if(!h)return;
 h.querySelectorAll('[data-shskf]').forEach(b=>{const k=b.dataset.shskf,on=FOLD===k;b.classList.toggle('sh-open',on);b.setAttribute('aria-expanded',on);const s=$('skbars');set(b.querySelector('b'),k==='arr'?(SK.arr||'none'):s&&s.selectedOptions[0]?s.selectedOptions[0].textContent:'')});
 sk.querySelectorAll('[data-shskb]').forEach(f=>f.hidden=f.dataset.shskb!==FOLD);
 const say=sk.querySelector('.sh-arrsay'),n=(SK.arr||'').length;set(say,n?`${n} section${n>1?'s':''} of ${SK.sec} bar${SK.sec>1?'s':''}: ${n*SK.sec} bars. The letters on a lane are the sections it plays in.`:'Type the sections in order, such as AABA. With nothing typed, every lane loops.');
 const sv=$('sksave'),d=sv&&/dirty/.test(sv.className);if(sv&&(sv.shD!==d||sv.textContent!=='Save')){sv.shD=d;sv.innerHTML='Save'+(d?'<i class="sh-amb"></i>':'')}}
sk.addEventListener('click',e=>{const b=e.target.closest('[data-shskf]');if(!b)return;FOLD=FOLD===b.dataset.shskf?'':b.dataset.shskf;paintHead()});

// ---------- the lanes
const SAID=[[/^✂ (\d+%)$/,'$1 of it'],[/^✂ (.*)$/,'trimmed to $1'],[/^orig key$/,'own key'],[/^loop$/,'loop, locked to the bar'],[/^every 1$/,'every bar'],[/^every (\d+)$/,'every $1 bars'],[/^\+0$/,''],[/^\+([\d.]+)$/,'from beat +$1'],[/^∞ held$/,'held']];
function dressLane(d){if(!once(d,'d'))return;const k=+d.dataset.ln,l=SK.lanes[k];if(!l)return;const drums=l.type==='drums',nm=d.querySelector('.lname'),meta=nm.querySelector('.meta'),secs=nm.querySelector('.secs');
 const tags=mk('<div class="sh-tags"></div>'),sc=mk('<div class="sh-secs2"></div>');if(secs){secs.querySelectorAll('.sec').forEach(b=>b.classList.remove('tbtn'));sc.append(secs)}
 if(drums){nm.innerHTML=`${dot('Percussion')}<span class="sh-cat">Drums</span><b>${l.pads.length} pad${l.pads.length===1?'':'s'}</b>`;nm.title=meta.title;d.querySelector('.ctl').before(sc)}
 else{const s=S[l.i]||[],t=esc2(s[F.title]||''),raw=meta.textContent.startsWith(t+' · ')?meta.textContent.slice(t.length+3):meta.textContent;
  tags.append(mk(`<span class="sh-m">${esc(raw.split(' · ').map(x=>{for(const [a,b] of SAID)if(a.test(x))return x.replace(a,b);return x}).filter(Boolean).join(' · '))}</span>`));
  nm.innerHTML=`${dot(s[F.cat])}<span class="sh-cat">${esc(short(s[F.cat]))}</span><b>${esc(what(l.i))}</b><span class="sh-m">${esc(from(l.i))}</span>`;
  const lb=d.querySelector('.lbtns'),al=lb.querySelector('[data-skalign]'),fit=lb.querySelector('[data-skfit]'),un=lb.querySelector('[data-skunfit]'),more=d.querySelector('.lmore');
  if(fit){fit.className='sh-q';fit.textContent='Match tempo';tags.append(fit)}if(un){un.className='sh-q';un.textContent='Undo match';tags.append(un)}
  if(more){dressMore(more,l,k,al)}else if(al)al.shProxy=d.querySelector('[data-skmore]');
  lb.hidden=true;d.querySelector('.lwave').before(tags,sc)}
 const v=d.querySelector('[data-skv]');if(v){num(v,{label:'Level'});v.parentNode.classList.add('sh-lev')}
 const so=d.querySelector('[data-sks]');so.className='sh-dotb'+(l.solo?' on':'');so.textContent='Solo';
 const mo=d.querySelector('[data-skmore]');if(mo){mo.className='sh-q'+(l.more?' sh-open':'');mo.innerHTML=I.tri+'More';mo.setAttribute('aria-expanded',!!l.more)}
 if(drums){const x=d.querySelector(':scope>[data-skx]');x.className='sh-q';x.textContent='Remove';dressDrums(d,l,k)}}
const esc2=t=>t;
function dressMore(m,l,k,al){const q=s=>m.querySelector(s),h=q('[data-skhold]'),n=q('[data-sknat]'),nd=q('[data-sknudge]').parentNode,go=q('[data-go]'),x=q('[data-skx]');
 m.querySelectorAll('label').forEach(up1);m.querySelectorAll('select').forEach(s=>pick(s));
 if(h){h.className='sh-dotb'+(l.hold?' on':'');h.textContent='Hold'}if(n){const c=(n.textContent.match(/\((.*)\)/)||[])[1];n.className='sh-dotb'+(l.nat?' on':'');n.textContent=`Own key ${c||''}`.trim()}
 // the nudge is a number like the others; the page's two arrows moved it by 10 ms
 const i=mk(`<input type="number" min="-2000" max="2000" step="1" value="${Math.round((l.nudge||0)*1000)}">`),box=mk('<span class="sh-f"></span>');box.title=nd.title;box.append(i);const p=num(i,{label:'Nudge',unit:' ms',px:900,key:10});
 i.addEventListener('input',()=>{l.nudge=+i.value/1000});i.addEventListener('change',()=>{l.nudge=+i.value/1000;C.drawSK()});nd.querySelectorAll('[data-sknudge]').forEach(b=>b.shProxy=p);nd.hidden=true;nd.before(box);
 [...m.children].forEach(c=>{if(c.matches('.sub:not(label)')&&/^(loop:|trimmed|drag on)/.test(c.textContent.trim()))c.remove()});
 if(al){al.className='sh-q';al.textContent='Re-align';m.querySelector('span[style*=flex]')?.before(al)}
 go.textContent='Open sample';go.className='sh-q';x.textContent='Remove';x.className='sh-q'}
// the drum lane: its pattern's settings on its line, a pad on each line under it
function dressDrums(d,l,k){const c=d.querySelector('.ctl'),q=s=>c.querySelector(s);pick(q('[data-dbars]'),{label:'Pattern'});c.querySelectorAll('label').forEach(up1);
 [['dmidi','MIDI and rack'],['dstart','Starter pattern'],['dclear','Clear'],['dfind','Complete the kit']].forEach(([a,t])=>{const b=q(`[data-${a}]`);if(b){b.className='sh-q'+(b.classList.contains('on')?' sh-open':'');b.innerHTML=a==='dfind'?I.tri+t:t}});
 d.querySelectorAll('.drow').forEach((r,j)=>{const p=l.pads[j];if(!p)return;const e=r.querySelector('[data-dedit]'),ed=/✎/.test(e.textContent),t=r.querySelector('[data-dtakes]'),n=(p.takes||[]).length;
  const nm=[...e.childNodes].filter(x=>x.nodeType===3).map(x=>x.nodeValue).join('').replace('✎','').trim();e.innerHTML=`${I.tri}${esc(nm)}${ed?'<em>edited</em>':''}`;e.classList.toggle('sh-open',!!p.open);
  t.className='sh-q'+(n&&p.tkopen!==false?' sh-cur2':'');t.textContent=n?`Takes ${n+1}`:'Takes';pick(r.querySelector('[data-dchoke]'),{name:(v)=>v==='0'?'no choke':'choke '+v});num(r.querySelector('[data-dpv]'));
  const s=r.querySelector('[data-dsolo]'),m=r.querySelector('[data-dmute]');s.className='sh-dotb'+(p.solo?' on':'');s.textContent='Solo';m.className='sh-dotb'+(p.mute?' on':'');m.textContent='Mute'});
 d.querySelectorAll('.dped').forEach(e=>{const [t,f]=e.querySelectorAll('[data-dptune]'),o=f.nextElementSibling;t.before(o);o.hidden=true;num(t,{unit:' st'});num(f,{label:'Fine',unit:' ct'});up1(e.querySelector('.sub'));e.querySelectorAll('label').forEach(up1);e.querySelectorAll('button').forEach(b=>b.classList.add('sh-q'))});
 d.querySelectorAll('.dtk').forEach(e=>{e.querySelectorAll('.sub').forEach(x=>set(x,x.textContent.replace(/^takes$/,'Takes').replace('⇧-click','Shift-click')));const s=e.querySelector('[data-dtkseed]');if(s)s.textContent='Shuffle again';e.querySelectorAll('[data-dtkmain]').forEach(b=>b.textContent='Make main');const o=e.querySelector('[data-dtkoff]');if(o)o.textContent='Off'});
 d.querySelectorAll('[data-dfsteer]').forEach(b=>{b.textContent='More like it'});
 const em=d.querySelector('.dgrid>.sub:only-child');if(em)em.textContent='Add drum one-shots with the plus on a row, or send a song’s Drum Rack here.'}

SH.dress.push(()=>{const on=!!SK.open;tap.hidden=!on;mini.hidden=on||!SK.playing;if(!on)return;dressHead();sk.querySelectorAll('.lane').forEach(dressLane);paintHead();
 // a waveform is drawn to its width: again when putting the lane on one line has changed it
 const w=[...sk.querySelectorAll('[data-skw],[data-dpc]')].filter(c=>c.clientWidth&&Math.abs(c.width-Math.floor(c.clientWidth*(devicePixelRatio||1)))>1);
 if(w.length)requestAnimationFrame(()=>{if(SK.open){C.skWaves();C.padWaves()}});
 const h=sk.querySelector(':scope>.hint'),e=sk.querySelector(':scope>.sub');if(h)set(h,'Drag on a waveform to use part of it; the length sticks at whole bars. Option-drag slides it in time. Double-click brings back the whole clip. The amber lines are the sketch’s bars and beats.');
 if(e&&/^Empty/.test(e.textContent))set(e,'Empty. Add to sketch on an open sample, or the plus on a row, puts it here.')});
C.skBars='#aab1bc';C.mapBg='#232833';SH.ready=true;SH.soon();
})();
