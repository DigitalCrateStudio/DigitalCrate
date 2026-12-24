// The other frame's tools: Edit, Chop, Chords, MIDI, Playable and Hold, laid out along the open sample's one waveform.
// shell.js loads this. The page's own code (openEditor, openPads, openChords, openMidi) still draws every control and does
// all the work; here those elements are put on named lines, the selection, the slices and the notes are drawn on the
// waveform they belong to, and the next step is the one filled button.
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH)return;
const {mk,num,pick,I,secs,upper,clean}=SH,P=C.PADS,wave=()=>document.querySelector('.sh-sv .sh-wave'),over=()=>document.querySelector('.sh-sv .sh-over');
const set=(e,t)=>{if(e&&e.textContent!==t)e.textContent=t},css=(e,k,v)=>{if(e.style[k]!==v)e.style[k]=v};
const line=(name,...els)=>{const l=mk(`<div class="sh-ln2"><span class="sh-lb">${name}</span><div class="sh-lnb"></div></div>`);l.lastElementChild.append(...els.filter(Boolean));return l};
const gap=()=>mk('<span class="sh-sp"></span>');
const how=box=>{const h=box.querySelector('.hq');if(h){h.textContent='How it works';h.className='sh-how'}return h};  // (help: the words of the page's own "?")
const label=(l,t)=>{l.childNodes.forEach(n=>{if(n.nodeType===3&&n.nodeValue.trim())n.nodeValue=t});return l};

// ================= the waveform, finer than a row's =================
// a row's envelope has 64 values; over the width of an open sample they are slabs, so its audio is read once:
// the lowest and the highest value of each column, drawn as one shape
const N=492,FINE=new Map();let want=0;
const shape=(pk,w,h)=>{const b=w/N,y=v=>(h/2-v*h/2).toFixed(1),x=k=>((k+.5)*b).toFixed(1);return `M0 ${y(pk[0][1])}`+pk.map((v,k)=>`L${x(k)} ${y(Math.max(v[1],.008))}`).join('')+pk.map((v,k)=>`L${x(k)} ${y(Math.min(v[0],-.008))}`).reverse().join('')+'z'};
async function peaks(i){if(FINE.has(i))return FINE.get(i);const ab=await(await fetch(url(S[i][F.path]))).arrayBuffer(),b=await AC.decodeAudioData(ab),n=b.length/N,out=Array.from({length:N},()=>[0,0]);
 for(let c=0;c<b.numberOfChannels;c++){const d=b.getChannelData(c);for(let k=0;k<N;k++)for(let j=Math.floor(k*n),e=Math.min(d.length,Math.floor((k+1)*n));j<e;j+=2){const v=d[j],o=out[k];if(v<o[0])o[0]=v;else if(v>o[1])o[1]=v}}
 const m=Math.max(...out.map(([a,z])=>Math.max(-a,z)),1e-6),r=out.map(([a,z])=>[a/m,z/m]);if(FINE.size>80)FINE.delete(FINE.keys().next().value);FINE.set(i,r);return r}
function fine(sv){sv.querySelectorAll('.sh-main,.sh-second').forEach(v=>{const i=+v.dataset.shw;if(v.shFine===i||!Number.isFinite(i))return;v.shFine=i;const my=++want;
  const put=pk=>{if(!v.isConnected||+v.dataset.shw!==i)return;const b=v.viewBox.baseVal;v.querySelector('path').setAttribute('d',shape(pk,b.width,b.height));v.parentNode.querySelector('.sh-bright')?.remove()};
  if(FINE.has(i))put(FINE.get(i));else setTimeout(()=>{if(v.isConnected)peaks(i).then(put,()=>{})},my>1?140:0)})}

// ================= what lies on the waveform: slices, or the loop it is held on =================
let OV='';
function overlay(sv,i){const o=over();if(!o)return;let h='';const T=sv.dataset.tool;
 if(T==='padsopen'&&P.i===i&&P.sl.length&&P.buf&&!$('pads').hidden&&$('pdsave')){const d=P.buf.duration;h=P.sl.map(([a,b],k)=>`<i class="sh-sl" data-shsl="${k}" style="left:${(a/d*100).toFixed(2)}%;width:${((b-a)/d*100).toFixed(2)}%"></i>`).join('')}
 else if(players.has('hold')&&C.LOOPS[i]){const [a,b]=C.LOOPS[i],d=S[i][F.dur];h=`<i class="sh-lp" style="left:${(a/d*100).toFixed(2)}%;width:${((b-a)/d*100).toFixed(2)}%"></i>`}
 if(o.shH!==h){o.shH=h;o.innerHTML=h}}
document.addEventListener('mousedown',e=>{const s=e.target.closest&&e.target.closest('.sh-sl');if(!s)return;e.preventDefault();const p=document.querySelector(`#pads [data-pad="${s.dataset.shsl}"]`);if(p)p.dispatchEvent(new MouseEvent('mousedown',{bubbles:true,cancelable:true}))});
// a part of the waveform, bright: a copy of it cut to that part
function bright(a,b){const w=wave();if(!w)return;let v=w.querySelector('.sh-bright');if(a==null){if(v)css(v,'visibility','hidden');return}
 if(!v){v=w.querySelector('.sh-main').cloneNode(true);v.removeAttribute('data-shw');v.removeAttribute('style');v.setAttribute('class','sh-wv sh-main sh-bright');v.querySelector('linearGradient')?.remove();w.append(v)}
 css(v,'visibility','visible');css(v,'clipPath',`inset(0 ${(100-b*100).toFixed(2)}% 0 ${(a*100).toFixed(2)}%)`)}

// ================= the play target: what it plays is what the open tool is about =================
SH.hear=()=>{const T=SH.tool();if(T==='edopen'&&$('edplay')&&ED&&ED.buf){$('edplay').click();return true}
 if(window.CH&&CH.play){stopAll();return true}return false};
function target(sv,i){const b=sv.querySelector('.sh-big');if(!b)return;const T=sv.dataset.tool,ed=T==='edopen'&&ED&&ED.P&&ED.P.mode==='sel',ch=!!CH.play;
 if(ed||ch||b.shAs){b.shAs=ed||ch;b.classList.toggle('playing',ed||ch||players.has(i))}b.title=T==='edopen'?'play the selection, or stop':'play or stop'}

// ================= Edit =================
let FOLD='';  // the open one: fades, tune, plugin, suggest
// a grid of (name, control, its value in words) as things that stay together on a line
function pairs(grid){[...grid.querySelectorAll(':scope>input,:scope>select')].forEach(c=>{const a=c.previousElementSibling,w=mk('<span class="sh-f"></span>'),own=[c];
  for(let x=c.nextElementSibling;x&&(x.shReal===c||x.id===c.id+'v'||x.dataset.fxv!=null);x=x.nextElementSibling)own.push(x);
  c.before(w);if(a&&!a.classList.contains('sh-f')&&a.tagName==='SPAN'){a.classList.add('sh-lb');w.append(a)}w.append(...own)})}
const FOLDS=[['fades','Fades'],['tune','Tune'],['plugin','Plugin'],['suggest','Suggest edits']];
function dressEdit(){const box=$('editor'),w=wave();if(!box||!w)return;
 const old=w.querySelector('#edc'),c=box.querySelector('#edc');  // its waveform takes the place of the sample's while it is open
 if(box.hidden){if(old)c?old.remove():box.append(old);w.classList.remove('sh-ed0');return}  // (back in its box: the page may still be loading its audio)
 if(c){if(old)old.remove();c.removeAttribute('style');w.append(c);w.classList.add('sh-ed0');edDraw()}
 if(!$('edprev'))return;
 if(!box.querySelector('.sh-ed')){FOLD='';
  const id=Object.fromEntries('edsel edplay edall edzoom edsave edname edmsg edprev edreset edfi edxf edxfv eddrum'.split(' ').map(k=>[k,$(k)])),lab=(k,t)=>label($(k).closest('label'),t);
  const L=lab('edloop','Loop'),sn=lab('edsnap','Snap to syllables'),bars=lab('edbars','Stick to bars'),tape=lab('edtape','Tape'),fm=lab('edfm','Keep formants'),rev=lab('edrev','Reverse');
  const act=id.edprev.closest('.edrow'),fades=id.edfi.closest('.edgrid'),shape=$('edst').closest('.edgrid');
  fades.append(id.edxf.previousElementSibling,id.edxf,id.edxfv);[shape,fades,id.eddrum].filter(Boolean).forEach(pairs);
  const ed=mk('<div class="sh-ed"></div>');id.edplay.classList.add('sh-real');
  ed.append(line('Select',id.edsel,id.edplay,L,sn,bars,gap(),id.edall,id.edzoom),line('Shape',...shape.children,...(id.eddrum?[...id.eddrum.children,id.eddrum]:[]),tape,fm,rev),
   line('',...FOLDS.map(([k,t])=>mk(`<button data-shfold="${k}" aria-expanded="false">${I.tri}<span>${t}</span><em></em></button>`))),
   ...FOLDS.map(([k])=>mk(`<div class="sh-fold" data-shf="${k}" hidden></div>`)));
  ed.querySelector('[data-shf=fades]').append(fades,mk('<p>The fade in is heard where playback starts; the fade out at the end of a one-shot, or when you stop; the loop crossfade between passes of the loop.</p>'),mk('<p class="sh-xfn" hidden>Nothing comes before the selection to blend from: start it a little later for a crossfade.</p>'));
  box.replaceChildren(ed);id.edsave.textContent='Save as new sample';id.edname.placeholder='Name (optional)';id.edname.removeAttribute('style');id.edmsg.textContent='The original is never changed';id.edmsg.title='the new sample remembers where it came from';
  id.edall.textContent='Select all';act.className='edrow sh-tact';act.replaceChildren(id.edsave,id.edname,id.edmsg,gap(),id.edprev,id.edreset);ed.append(act)}
 // what the page adds to the editor a moment later: the tuning, the plugins, the suggestions
 const f=k=>box.querySelector(`[data-shf=${k}]`),into=(id,k)=>{const e=$(id);if(e&&!f(k).contains(e)){f(k).append(e);return e}};
 {const t=into('edtune','tune');if(t){const h=how(t);pairs(t);t.append($('tnrep'));if(h)t.append(h)}
  const x=into('edfx','plugin');if(x)pairs(x);if($('fxctl'))pairs($('fxctl'));
  const g=into('edsg','suggest');if(g){how(g);const r=g.querySelector('.edrow');r.prepend($('sgmsg'));$('sgmsg').after(gap())}
  const q=into('edrate','suggest');if(q)q.firstElementChild.textContent='Rate the edit as it is set now'}
 if($('sgbtn')){set($('sgbtn'),'Try others');const m=$('sgmsg');if(m.textContent.includes('★'))m.textContent=m.textContent.replace('★','kept samples').replace("couldn't: t",'T')}}
function paintEdit(sv){const box=$('editor');if(!box||box.hidden||!box.querySelector('.sh-ed'))return;const t=id=>$(id)?$(id).textContent.trim():'',opt=id=>{const s=$(id);return s&&s.value?clean(s.selectedOptions[0].textContent):''},loop=$('edloop').checked;
 const say={fades:`in ${t('edfiv')} · out ${loop?'on stop ':''}${t('edfov')}${loop?` · loop crossfade ${t('edxfv')}`:''}`,tune:opt('tnkey')||'off',plugin:opt('fxp').replace(/ \(\w+\)$/,'')||'none',suggest:$('sglist')&&$('sglist').childElementCount?`${$('sglist').childElementCount} to hear`:'a dozen tried, your taste picks'};
 box.querySelectorAll('[data-shfold]').forEach(b=>{const k=b.dataset.shfold,on=FOLD===k;b.hidden=k==='tune'&&!$('edtune')||k==='plugin'&&!$('edfx')||k==='suggest'&&!$('edsg');b.classList.toggle('sh-open',on);b.setAttribute('aria-expanded',on);set(b.querySelector('em'),on?'':say[k])});
 box.querySelectorAll('.sh-fold').forEach(x=>x.hidden=x.dataset.shf!==FOLD);
 const e=ED&&ED.buf?edEnv():null;box.querySelector('.sh-xfn').hidden=!(e&&e.loop&&e.xf<.001&&ED.sel[0]<.003);
 const big=sv.querySelector('.sh-big');big.shReal=$('edplay')}  // (the play target stands for the editor's own "selection" button)
document.addEventListener('click',e=>{const b=e.target.closest('[data-shfold]');if(!b)return;FOLD=FOLD===b.dataset.shfold?'':b.dataset.shfold;
 if(FOLD==='suggest'&&$('sgbtn')&&!$('sgbtn').disabled&&!$('sglist').childElementCount)$('sgbtn').click();SH.paintSample()});
// the editor's waveform: one shape like the sample's own, what is selected on a plate and bright, its fades as they will sound
const ink=k=>getComputedStyle(document.body).getPropertyValue('--'+k).trim();
const _edDraw=edDraw;edDraw=function(){const c=$('edc');if(c&&!c.clientWidth)return;if(!c||!ED||!ED.buf||!c.closest('.sh-wave'))return _edDraw();
 const dpr=devicePixelRatio||1,W=Math.round(c.clientWidth*dpr),H=Math.round(104*dpr);if(!W)return;if(c.width!==W||c.height!==H){c.width=W;c.height=H;ED.peaks=null}
 const base=ED.base||(ED.base=document.createElement('canvas'));base.width=W;base.height=H;const g=base.getContext('2d'),sr=ED.buf.sampleRate,[v0,v1]=edView(),n=Math.max(40,Math.round(W/dpr/2));
 if(!ED.peaks||ED.peaks.length!==n){const d=[...Array(ED.buf.numberOfChannels)].map((_,k)=>ED.buf.getChannelData(k)),st2=(v1-v0)*sr/n;ED.peaks=[...Array(n)].map((_,k)=>{let m=0;const a=Math.floor(v0*sr+k*st2),b=Math.max(a+1,Math.floor(v0*sr+(k+1)*st2)),j2=Math.max(1,Math.floor((b-a)/4000));d.forEach(x=>{for(let j=a;j<b&&j<x.length;j+=j2){const v=Math.abs(x[j]);if(v>m)m=v}});return m});
  if(!ED.top){let m=1e-6;d.forEach(x=>{for(let j=0;j<x.length;j+=3){const v=Math.abs(x[j]);if(v>m)m=v}});ED.top=m}}
 const [a,b]=ED.sel,X=t=>edX(t,W),e=edEnv(),mid=H/2,amp=H/2-1,gain=t=>{const gi=!e.loop&&e.fin>0?Math.min(1,(t-a)/e.fin):1,tail=e.loop?e.xf:e.fout,go=tail>0?Math.min(1,(b-t)/tail):1;return Math.min(gi,go)};
 const col={sel:ink('line'),ink:ink('ink'),mute:ink('mute'),faint:ink('faint'),on:ink('lit'),off:ink('wave')};
 g.clearRect(0,0,W,H);g.fillStyle=col.sel;g.fillRect(X(a),0,X(b)-X(a),H);if(e.loop&&e.xf>.001){g.globalAlpha=.5;g.fillRect(X(a-e.xf),0,X(a)-X(a-e.xf),H);g.globalAlpha=1}  // the lead-in the loop's end blends into
 const bw=W/n;ED.peaks.forEach((v,k)=>{const t=v0+(k+.5)/n*(v1-v0),x=k*bw,h=Math.max(dpr,v/ED.top*amp*2),inS=t>=a&&t<=b,q=inS?gain(t):1;if(inS&&q<.98){g.fillStyle=col.off;g.fillRect(x,mid-h/2,bw+.5,h)}g.fillStyle=inS?col.on:col.off;const y=Math.max(dpr,h*q);g.fillRect(x,mid-y/2,bw+.5,y)});
 const bar=edBar();if(bar&&$('edbars').checked){const o=ED.anchor!=null?ED.anchor:a,px=bar/(v1-v0)*W;if(px>=5*dpr){const every=Math.max(1,Math.ceil(26*dpr/px));g.font=`${11*dpr}px ${getComputedStyle(document.body).fontFamily}`;g.textBaseline='top';
   for(let m=Math.ceil((v0-o)/bar);o+m*bar<=v1+1e-6;m++){if(!m||m%every)continue;const x=X(o+m*bar);g.fillStyle=col.faint;g.fillRect(x,0,dpr,H);if(x<W-34*dpr){const tx=Math.abs(m)===1?'1 bar':String(Math.abs(m)),tw=g.measureText(tx).width;g.fillStyle=ink('win');g.fillRect(x+dpr,0,tw+7*dpr,15*dpr);g.fillStyle=col.mute;g.fillText(tx,x+5*dpr,2*dpr)}}}}
 g.fillStyle=col.faint;ED.onsets.forEach(t=>g.fillRect(X(t),H-4*dpr,dpr,4*dpr));
 g.fillStyle=ink('ink2');[a,b].forEach(t=>g.fillRect(Math.min(W-dpr,X(t)),0,dpr,H));
 g.fillStyle=col.ink;edKnobs().forEach(k=>{const z=(k.small?5:7)*dpr;g.fillRect(Math.max(0,Math.min(W-z,X(k.t)-z/2)),0,z,z)});
 const nb=bar?(b-a)/bar:0,bars=bar&&Math.abs(nb-Math.round(nb))<.004&&Math.round(nb)>=1?`${Math.round(nb)} bar${Math.round(nb)>1?'s':''}`:a>.005||b<ED.buf.duration-.005?`${(b-a).toFixed(2)} s long`:'all of it',h=`<b>${a.toFixed(2)} – ${b.toFixed(2)} s</b>${bars}`,s=$('edsel');
 $('edbars').closest('label').hidden=!bar;if(s.shH!==h||!s.querySelector('b')){s.shH=h;s.innerHTML=h;s.title='drag on the waveform to select · double-click selects one syllable or note · the wheel zooms'}
 edPaint()};

// ================= Chop =================
let HIT=null,tick=0;
const bpmOf=()=>PROJ.bpm||(P.i!=null&&S[P.i][F.bpm])||120,barsOf=()=>+$('pdbars').value,lenOf=()=>P.loop?P.len:barsOf()*240/bpmOf();
const mono=()=>$('pdmono').checked;
// the hits as they will sound: each to its slice's end, or to the next hit when one voice plays at a time
function hits(){const L=lenOf(),ev=P.events.filter(e=>e[0]<L).slice().sort((a,b)=>a[0]-b[0]);return ev.map(([p,k],j)=>{const len=P.sl[k][1]-P.sl[k][0],nx=ev[j+1];return {p,k,e:Math.min(L,p+len,mono()&&nx?nx[0]:Infinity)}})}
function dressChop(){const box=$('pads');if(!box||box.hidden||!$('pdsave')||box.querySelector('.sh-ch'))return;
 const grid=box.querySelector('.grid16'),d=P.buf.duration,h=how(box),mo=label($('pdmono').closest('label'),'Choke'),ch=mk('<div class="sh-ch"></div>');mo.title='one voice at a time: each slice cuts off the one before';
 grid.className='sh-cells';grid.querySelectorAll('.pad').forEach((p,k)=>{const [a,b]=P.sl[k];p.style.left=(a/d*100).toFixed(2)+'%';p.style.width=((b-a)/d*100).toFixed(2)+'%';p.querySelector('svg')?.remove();const s=p.querySelector('span');s.textContent=(b-a).toFixed(2);p.title=`${a.toFixed(2)} s, ${(b-a).toFixed(2)} s long: click, or press ${p.querySelector('b').textContent}`});
 const id=Object.fromEntries('pdq pdbars pdrack pdsave pdrec pdname pdplay pdclr pdmsg'.split(' ').map(k=>[k,$(k)]));id.pdname.placeholder='Name (optional)';id.pdname.removeAttribute('style');id.pdsave.textContent='Save as new sample';id.pdrack.textContent='Chops to Drum Rack';
 const bpm=mk(`<span class="sh-m">at ${bpmOf()} bpm${PROJ.on&&(PROJ.key||PROJ.bpm)?', in the project’s key and tempo':''}</span>`),act=mk('<div class="edrow sh-tact"></div>');act.append(id.pdsave,id.pdname,id.pdrec,id.pdplay,id.pdclr,id.pdmsg,mk('<span class="sh-m sh-hint"></span>'));
 const set2=line('',mo,id.pdq,id.pdbars,bpm,gap(),...(h?[h]:[]),id.pdrack);ch.append(line('',grid),line('Pattern',mk('<div class="sh-pat"><div class="sh-evs"></div><i class="sh-ph" hidden></i></div>')),set2,act);box.replaceChildren(ch);
 pick(id.pdq,{label:'Quantise'});pick(id.pdbars,{label:'Length'});
 new MutationObserver(rs=>{rs.forEach(r=>{const p=r.target;if(p.classList.contains('hit')&&!/\bhit\b/.test(r.oldValue||'')){const k=+p.dataset.pad;HIT={k,t:performance.now(),d:(P.sl[k][1]-P.sl[k][0])*1000}}});paintChop();chopGo()}).observe(grid,{attributes:true,attributeFilter:['class'],attributeOldValue:true,subtree:true})}
function paintChop(){const box=$('pads');if(!box||box.hidden||!box.querySelector('.sh-ch')||!$('pdsave')){if(HIT||P.loop)bright();HIT=null;return}
 const n=P.events.length,rec=P.rec,made=n>0&&!rec,L=lenOf(),b=barsOf(),pb=(id,t,ic='')=>{const e=$(id);if(e.textContent!==t)e.innerHTML=ic+t};
 pb('pdrec',rec?'Stop recording':n?'Record more':'Record',rec?I.stop:'');pb('pdplay',P.loop?'Stop loop':'Play pattern');pb('pdclr','Clear');
 $('pdrec').classList.toggle('sh-pri',!made);$('pdrec').style.order=made?3:0;$('pdsave').hidden=$('pdname').hidden=!made;$('pdplay').disabled=!n&&!P.loop;$('pdclr').disabled=!n;box.querySelector('.sh-tact').classList.toggle('sh-made',made);
 const m=$('pdmsg'),busy=/render|fail/.test(m.textContent);m.hidden=!busy;const bw=`${b} bar${b>1?'s':''}`;
 set(box.querySelector('.sh-hint'),busy?'':rec?`Recording · ${n} hit${n===1?'':'s'}`:n?`${n} hit${n===1?'':'s'} · it opens as a new ${b} bar loop, kept`:`Loops ${bw} with a click. Play the slices to record them.`);
 const h=[...Array(b*4)].map((_,k)=>k?`<i class="sh-bt${k%4?'':' sh-br'}" style="left:${k/(b*4)*100}%"></i>`:'').join('')+hits().map(e=>`<b data-shev="${e.k}" style="left:${(e.p/L*100).toFixed(2)}%;width:${((e.e-e.p)/L*100).toFixed(2)}%">${PADK[e.k]||''}</b>`).join(''),ev=box.querySelector('.sh-evs');
 if(ev.shH!==h){ev.shH=h;ev.innerHTML=h}chopGo()}
const PADK='1234QWERASDFZXCV';
const chopGo=()=>{if(!tick&&(P.loop||HIT))tick=requestAnimationFrame(chopTick)};
function chopTick(){tick=0;const box=$('pads'),ph=box&&box.querySelector('.sh-ph');if(!ph||box.hidden){HIT=null;return}let k=null;
 if(P.loop){const t=AC.currentTime-P.start,p=t<0?0:t%P.len;ph.hidden=false;ph.style.left=(p/P.len*100)+'%';const e=t<0?null:hits().filter(e=>e.p<=p&&p<e.e).pop();if(e)k=e.k}else ph.hidden=true;
 if(HIT){if(performance.now()-HIT.t<HIT.d)k=HIT.k;else HIT=null}
 box.querySelectorAll('.pad').forEach((x,j)=>{if(x.classList.contains('sh-snd')!==(j===k))x.classList.toggle('sh-snd',j===k)});
 if(k!=null&&P.buf)bright(P.sl[k][0]/P.buf.duration,P.sl[k][1]/P.buf.duration);else bright();chopGo()}

// ================= Chords =================
let LAST=0,FROM=null;  // the option last played; and when the one playing began
const names=k=>CH.res.options[k].chords.map(c=>c.name).join(' ');
function dressChords(){const box=$('chordbox'),r=CH.res;if(!box||box.hidden||!r||!$('chkeys')||box.querySelector('.sh-cd'))return;LAST=0;
 const rows=[...box.querySelectorAll('.chopt')],h=how(box),k=$('chkeys'),lab=(id,t)=>{const l=$(id).closest('label');label(l,t+' ');return l},cd=mk('<div class="sh-cd"></div>'),none=!rows.length;
 const L=[lab('chbpc','Chord every'),lab('chpad','Pad'),lab('chlvl','Pad level'),lab('chbass','Bass'),lab('chblvl','Bass level')],stop=$('chstop');stop.textContent='Stop';L.forEach(l=>{l.classList.add('sh-f');const t=[...l.childNodes].find(n=>n.nodeType===3&&n.nodeValue.trim());if(t){const s=mk('<span class="sh-lb"></span>');s.textContent=t.nodeValue.trim();t.replaceWith(s)}});
 $('chlvl').removeAttribute('style');$('chblvl').removeAttribute('style');
 const about=r.follows?`follows its own changes: ${r.own.join(', ')}`:`${r.steps} chord${r.steps>1?'s':''} × ${r.bars_per_chord} bar${r.bars_per_chord>1?'s':''} at ${r.tempo} bpm${r.loop?'':', the project’s tempo'}`;
 cd.append(line('Chords',mk(`<span><b>${esc(r.key)}</b> <span class="sh-m">${esc(r.style)} flavour (${r.moods.map(esc).join(', ')}) · ${esc(about)}</span></span>`)),line('',...L,gap(),...(h?[h]:[]),stop));
 rows.forEach(x=>{const l=x.querySelector('.chlab');if(l)x.querySelector('.chs').append(l)});const list=mk('<div class="sh-opts"></div>');list.append(...(none?[mk('<div class="sh-m">No confident suggestions for this one.</div>')]:rows));cd.append(list);
 cd.append(line('',k),line('',mk(`<span class="sh-m sh-small">Click a chord’s name to hear it alone. ${r.follows?'“Follows” enriches its own chords; “reharmonized” swaps in chords that still hold what it plays.':'The chords follow the key and what it plays in each bar.'} Voiced ${r.register[0]<55?'below':'above'} the sample so they do not mask it.</span>`)));
 if(!none)cd.append(mk(`<div class="edrow sh-tact"><button class="sh-pri sh-own" data-sh="chadd">${I.plus}Add to sketch</button><span class="sh-in" hidden>${I.check}In the sketch</span><span class="sh-m sh-hint"></span></div>`));
 box.replaceChildren(cd);[['chbpc'],['chpad'],['chbass']].forEach(([id])=>pick($(id),id==='chbass'?{notes:{[($('chbass').querySelector('option[value]')&&[...$('chbass').options].find(o=>/✓/.test(o.textContent))||{}).value]:'suggested'}}:{}));num($('chlvl'));num($('chblvl'))}
function paintChords(){const box=$('chordbox');SH.toolDone=false;if(!box||box.hidden||!box.querySelector('.sh-cd'))return;if(CH.play)LAST=CH.play.k;
 box.querySelectorAll('[data-chsk]').forEach(b=>{const t=b.textContent.trim();if(!t&&b.querySelector('svg'))return;if(/^render/.test(t))return;b.shIn=/in sketch/i.test(t);b.innerHTML=b.shIn?I.check:I.plus;b.classList.add('sh-ic')});
 box.querySelectorAll('[data-chmidi]').forEach(b=>{if(b.textContent.includes('✓'))b.shOk=true;set(b,b.shOk?'MIDI clip saved':'MIDI clip')});
 box.querySelectorAll('.chopt').forEach((r,k)=>{const on=!!CH.play&&CH.play.k===k;r.classList.toggle('sh-playing',on);if(!r.shKeys){r.shKeys=true;r.tabIndex=0;r.setAttribute('role','button');r.querySelector('[data-chplay]').shProxy=r}r.setAttribute('aria-pressed',on)});
 const a=box.querySelector('[data-sh=chadd]');if(!a)return;const sk=box.querySelector(`[data-chsk="${LAST}"]`),busy=/^render/.test(sk.textContent),done=!!sk.shIn,bass=CH.bass&&CH.bass!=='off';
 a.hidden=done;a.disabled=busy;a.nextElementSibling.hidden=!done;SH.toolDone=done;
 set(box.querySelector('.sh-hint'),busy?'rendering…':`${names(LAST)} on the ${CH.pad} pad${bass?' and its bass line '+(done?'are':'become')+' two new samples':done?' is a new sample':' becomes a new sample'}, laid beside this one`)}
document.addEventListener('click',e=>{const a=e.target.closest('[data-sh=chadd]');if(a){const b=document.querySelector(`#chordbox [data-chsk="${LAST}"]`);if(b)b.click();return}
 const r=e.target.closest('.sh-opts .chopt');if(r&&!e.target.closest('button,[data-chone]'))r.querySelector('[data-chplay]').click()});
document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches&&e.target.matches('.sh-opts .chopt')){e.preventDefault();e.stopPropagation();e.target.querySelector('[data-chplay]').click()}},true);
// while a progression plays, the sample under it goes round: light it as far as it is
let chRaf=0;function chLight(){chRaf=0;const r=CH.res;if(!CH.play||!r){FROM=null;if($('pads')?.hidden!==false)bright();return}
 if(!FROM||FROM.p!==CH.play)FROM={p:CH.play,t:AC.currentTime+.1};const o=r.options[CH.play.k],L=r.follows?r.total:o.chords.length*r.step,d=S[CH.i][F.dur],end=Math.min(d,L),t=Math.max(0,AC.currentTime-FROM.t)%end;
 bright(0,t/d);chRaf=requestAnimationFrame(chLight)}

// ================= MIDI =================
const NN=['C','C♯','D','E♭','E','F','F♯','G','A♭','A','B♭','B'],note=n=>NN[n%12]+(Math.floor(n/12)-1);
function dressMidi(){const box=$('midibox'),r=box&&box.midi;if(!box||box.hidden||!r||!$('roll')||box.querySelector('.sh-mi'))return;
 const roll=$('roll'),a=box.querySelector('a[download]'),mi=mk('<div class="sh-mi"></div>'),l=line('',roll),n=r.notes.map(x=>x[2]),lo=Math.min(...n)-2,hi=Math.max(...n)+2;
 if(n.length)[...new Set([Math.max(...n),Math.min(...n)])].forEach(p=>l.firstElementChild.append(mk(`<i style="top:${((hi-p+.5)/(hi-lo+1)*100).toFixed(1)}%">${note(p)}</i>`)));l.classList.add('sh-roll');
 a.firstElementChild.className='sh-pri';a.firstElementChild.textContent='Download .mid';
 const D=r.dur||1,ch=mk(`<div class="sh-chl">${r.chords.filter(c=>c[0]<D).map(c=>`<b style="left:${(c[0]/D*100).toFixed(2)}%;width:${((Math.min(c[1],D)-c[0])/D*100).toFixed(2)}%" title="${c[0].toFixed(1)} – ${c[1].toFixed(1)} s">${esc(c[2])}</b>`).join('')}</div>`);
 mi.append(l);if(r.chords.length)mi.append(line('Chord',ch));mi.append(line('',mk(`<span class="sh-m">${r.notes.length} note${r.notes.length===1?'':'s'} · ${r.chords.length?`${r.chords.length} chord${r.chords.length===1?'':'s'}`:'no clear chords'}</span>`)));
 const act=mk('<div class="edrow sh-tact"></div>');act.append(a,mk('<span class="sh-m">then drag the file onto a MIDI track</span>'));mi.append(act);box.replaceChildren(mi);drawNotes()}
function drawNotes(){const c=$('roll'),box=$('midibox');if(!c||!box||box.hidden||!box.midi||!c.closest('.sh-mi'))return;const r=box.midi,dpr=devicePixelRatio||1,W=c.width=Math.round(c.clientWidth*dpr),H=c.height=Math.round(c.clientHeight*dpr),g=c.getContext('2d');if(!W||!r.notes.length)return;
 const n=r.notes.map(x=>x[2]),lo=Math.min(...n)-2,hi=Math.max(...n)+2,rh=H/(hi-lo+1);g.fillStyle=ink('panel');g.fillRect(0,0,W,H);g.fillStyle=ink('line');for(let p=lo;p<=hi;p++)if([1,3,6,8,10].includes(p%12)){g.globalAlpha=.45;g.fillRect(0,(hi-p)*rh,W,rh)}
 g.fillStyle=ink('acc');r.notes.forEach(([s,e,p,v])=>{g.globalAlpha=.4+v/127*.6;g.fillRect(s/r.dur*W,(hi-p)*rh+rh*.15,Math.max(2,(e-s)/r.dur*W-dpr),Math.min(6*dpr,rh*.7))});g.globalAlpha=1}
addEventListener('resize',drawNotes);

// ================= Playable =================
function dressPlay(){const box=$('shplaybox');if(!box||box.firstChild)return;
 box.append(line('',mk('<span class="sh-m">A Simpler instrument tuned to its chord: each key plays it from that note and holds on its loop. Its chords come with it as a MIDI clip.</span>')),mk('<div class="edrow sh-tact"><button class="sh-pri sh-own" data-sh="makeplay">Make the instrument</button><span class="sh-m sh-hint">saved in your User Library; drop it on a MIDI track</span></div>'))}
document.addEventListener('click',e=>{if(!e.target.closest('[data-sh=makeplay]')||!$('playit'))return;SH.making=true;try{$('playit').click()}finally{SH.making=false}SH.soon()});
function paintPlay(){const b=document.querySelector('[data-sh=makeplay]'),p=$('playit');if(b&&p){b.disabled=p.disabled;set(b,p.disabled?'Making it…':'Make the instrument')}}

// ================= kept up to date =================
SH.dress.push(dressEdit,dressChop,dressChords,dressMidi,dressPlay);
SH.paints.push((sv,i)=>{fine(sv);overlay(sv,i);paintEdit(sv);paintChop();paintChords();paintPlay();target(sv,i);if(CH.play&&!chRaf)chRaf=requestAnimationFrame(chLight)});
document.addEventListener('change',e=>{if(e.target.closest('#editor,#pads,#chordbox'))SH.soon()});
const _drawNP=drawNP;drawNP=function(...a){const r=_drawNP.apply(this,a);SH.soon();return r};
SH.tools=true;SH.soon();
})();
