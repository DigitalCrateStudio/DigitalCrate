// What sounds, wherever it was started, and its Stop: in the top bar, which every place has, in the same spot in each. It is there while something
// sounds and gone when nothing does. Stop stops all of it. (A Mashup, a sketch or a Mixtape goes on when you go to another place.)
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH||!SH.mk)return;
const top=document.getElementById('shtop'),pill=SH.mk(`<div id="shplays" class="sh-plays" hidden><i></i><span></span><button type="button" title="stop everything that sounds">Stop</button></div>`);
top.querySelector('.sh-sp').after(pill);
// Keep the last bars (static/mx-keep.js), after it so that it stays in one spot whatever plays: there from the first two bars of a Mashup on, and
// still there when it has stopped
const kept=SH.mk('<button type="button" id="shkeep" class="sh-keepb" aria-haspopup="dialog" aria-expanded="false" hidden>Keep the last bars</button>');pill.after(kept);kept.onclick=()=>C.keep.panel(kept);
const strip=()=>window.BLEND&&BLEND.pb,mashup=()=>!!(C.MX&&C.MX.on||strip()&&strip().playing),called=(kind,name)=>name?`${kind}: ${name}`:kind;
// what of the page's own players sounds, by name
function sample(){if(!players.size)return ED&&ED.P?'Sample editor':'';const i=NP&&NP.i;if(i!=null&&S[i]&&players.has(i))return `${SH.short(S[i][F.cat])} · ${SH.what(i)}`;return NP&&NP.label?SH.clean(NP.label):'Sample'}
function sounds(){const mix=SH.mixtape&&SH.mixtape.heard,s=sample();
 return [mashup()&&called('Studio',C.MX.name),mix!=null&&SH.mixtape&&called('Mixtape',mix),SK.playing&&called('Sketch',SK.name),C.PADS&&C.PADS.loop&&'Drum pads',window.CH&&CH.play&&'Chords',s].filter(Boolean)}
function paint(){const l=sounds(),t=l.join(' + ');if(pill.hidden!==!l.length)pill.hidden=!l.length;const e=pill.children[1];if(t&&e.textContent!==t)e.textContent=pill.title=t;
 const n=C.keep?C.keep.ready():0,on=!!n||!!C.keep&&C.keep.live();if(kept.hidden===on)kept.hidden=!on;if(kept.disabled!==!n)kept.disabled=!n;const s=n?`hear and keep the last ${n>=16?'2, 4, 8 or 16':n>=8?'2, 4 or 8':n>=4?'2 or 4':'2'} bars of the mix`:'once two bars have played';if(kept.title!==s)kept.title=s}
function stopAll(){document.getElementById('stop').click();if(C.MX&&C.MX.on)C.mxPlay(false);const p=strip();if(p&&p.playing)p.play(false);if(SH.mixtape)SH.mixtape.stop();paint()}
pill.lastElementChild.onclick=stopAll;
Object.assign(SH,{sounds,stopAll,mashupPlays:mashup});
paint();setInterval(paint,200);
})();
