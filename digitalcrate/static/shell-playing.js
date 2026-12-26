// What sounds, wherever it was started, and its Stop: in the top bar, which every place has, in the same spot in each. It is there while something
// sounds and gone when nothing does. Stop stops all of it. (A Mashup, a sketch or a Mixtape goes on when you go to another place.)
(function(){
const SH=window.SHELL,C=window.CRATE;if(!SH||!SH.mk)return;
const top=document.getElementById('shtop'),pill=SH.mk(`<div id="shplays" class="sh-plays" hidden><i></i><span></span><button type="button" title="stop everything that sounds">Stop</button></div>`);
top.querySelector('.sh-sp').after(pill);
const strip=()=>window.BLEND&&BLEND.pb,mashup=()=>!!(C.MX&&C.MX.on||strip()&&strip().playing),called=(kind,name)=>name?`${kind}: ${name}`:kind;
// what of the page's own players sounds, by name
function sample(){if(!players.size)return ED&&ED.P?'Sample editor':'';const i=NP&&NP.i;if(i!=null&&S[i]&&players.has(i))return `${SH.short(S[i][F.cat])} · ${SH.what(i)}`;return NP&&NP.label?SH.clean(NP.label):'Sample'}
function sounds(){const mix=SH.mixtape&&SH.mixtape.heard,s=sample();
 return [mashup()&&called('Mashup',C.MX.name),mix!=null&&SH.mixtape&&called('Mixtape',mix),SK.playing&&called('Sketch',SK.name),C.PADS&&C.PADS.loop&&'Drum pads',window.CH&&CH.play&&'Chords',s].filter(Boolean)}
function paint(){const l=sounds(),t=l.join(' + ');if(pill.hidden!==!l.length)pill.hidden=!l.length;const e=pill.children[1];if(t&&e.textContent!==t)e.textContent=pill.title=t}
function stopAll(){document.getElementById('stop').click();if(C.MX&&C.MX.on)C.mxPlay(false);const p=strip();if(p&&p.playing)p.play(false);if(SH.mixtape)SH.mixtape.stop();paint()}
pill.lastElementChild.onclick=stopAll;
Object.assign(SH,{sounds,stopAll,mashupPlays:mashup});
paint();setInterval(paint,200);
})();
