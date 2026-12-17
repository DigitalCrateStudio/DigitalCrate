"""One Generate for every pattern kind (static/mx-generate.js, docs/plans/component-library.md phase 4 step 3).

Pins: what Generate, a density change and a run change write today on the drum rack, the Step Slicer and the Vocal
Chopper, for several seeds and settings. FROZEN holds the three kinds' wrappers as they stood before they were folded
into one (the rack's rkPattern, rkSeq, rkSetSeq, rkGenerate and rkDensity; the slicer's and chopper's skPattern,
vcPattern, skNest, skGen, vcGen and skDensPut). Feel now receives the generated run starts. Each step of a
case is done twice from the same state with Math.random giving the same numbers: once through FROZEN, once through the
page as a hand does it (the Generate button, the density and run controls); what the part holds after must be the same.

    pytest --ui tests/test_generate.py
"""
import json

import pytest

from test_kind_roundtrip import rt_site, rt_browser, settle  # noqa: F401  (the fixtures)
from test_pattern_model import grid_page, gp, _set, _box  # noqa: F401  (a page with a slicer, a chopper, a rack and a one-shot)

pytestmark = pytest.mark.ui

# a seeded stand-in for Math.random (mulberry32), the same numbers for FROZEN and for the page
RNG = """s=>{let a=s>>>0||1;return ()=>{a=(a+0x6D2B79F5)>>>0;let t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296}}"""

# the wrappers as they were (mx-rack.js and studio.js before phase 4 step 3), on the page's helpers. The rack's run on a
# model of the rack (its pads' kinds, mutes and pattern); the slicer's and chopper's read the live part and give back
# what they would write
FROZEN = r"""(()=>{const C=CRATE,G=window.STEPGEN,{skRun,skDens,skOk,skDensify,skIsVC,vcChops,vcOwnStep,rkStarter}=C;
 const RK_KINDS=['kick','snare','clap','hat','shaker','cymbal','tom','perc'];
 function rkPattern(p,seed){const G=window.STEPGEN,P=p.pads||[];if(!G||!P.length)return null;const n=p.n||1,cyc=16*n;
  return G.pattern({voices:P.length,steps:cyc,res:16,run:skRun(p.run),seed,ok:j=>!P[j].mute,
   onsets:P.map(x=>{if(!RK_KINDS.includes(x.kind)||x.kind==='perc')return null;const o=new Array(cyc).fill(false);rkStarter(x.kind,n).steps.forEach(s=>{if(s<cyc)o[s]=true});return o})})}
 function rkSeq(p){const cyc=16*(p.n||1),seq=new Array(cyc).fill(-1);(p.pads||[]).forEach((x,j)=>(x.steps||[]).forEach(s=>{if(s>=0&&s<cyc&&seq[s]<0)seq[s]=j}));return seq}
 function rkSetSeq(p,seq){const first=rkSeq(p);(p.pads||[]).forEach((x,j)=>{const keep=new Set((x.steps||[]).filter(s=>first[s]!==j));seq.forEach((v,s)=>{if(v===j)keep.add(s)});
  x.steps=[...keep].sort((u,v)=>u-v);const on=new Set(x.steps);if(x.vel)Object.keys(x.vel).forEach(k=>{if(!on.has(+k))delete x.vel[k]});if(x.flam){x.flam=x.flam.filter(s=>on.has(s));if(!x.flam.length)delete x.flam}
  if(x.pins)Object.keys(x.pins).forEach(k=>{if(!on.has(+k))delete x.pins[k]})})}
 function rkGenerate(p){if(!p?.pads?.length)return;const seed=1+Math.floor(Math.random()*2147483646),pat=rkPattern(p,seed);
  if(!pat){const seen=new Set();p.pads.forEach(x=>{Object.assign(x,seen.has(x.kind)?{steps:[],vel:{}}:rkStarter(x.kind,p.n||1));delete x.flam;delete x.pins;seen.add(x.kind)});return}
  const seq=window.STEPGEN.nest(new Array(16*(p.n||1)).fill(-1),pat,skDens(p.density),j=>!p.pads[j].mute,p.pads.length);
  p.pads.forEach((x,j)=>{x.steps=seq.map((v,s)=>v===j?s:-1).filter(s=>s>=0);x.vel={};delete x.flam;delete x.pins});p.rseed=seed}
 function rkDensity(p,v){p.density=skDens(v);const pat=p.rseed?rkPattern(p,p.rseed):null;
  if(pat)rkSetSeq(p,window.STEPGEN.nest(rkSeq(p),pat,p.density,j=>!p.pads[j].mute,p.pads.length))}
 function rkRun(p,i,val){const r=skRun(p.run),v=Math.max(1,Math.min(64,Math.round(+val)||1));r[+i]=v;if(+i===1&&v<r[0])r[0]=v;if(+i===0&&v>r[1])r[1]=v;p.run=skRun(r)}
 function skPattern(id,p,seed){if(skIsVC(p))return vcPattern(p,seed);const G=window.STEPGEN,L=p.loops||[];if(!G)return null;const R=p.res||16;
  return G.pattern({voices:L.length,steps:(p.n||1)*R,res:R,run:skRun(p.run),seed,ok:skOk(p),onsets:L.map((l,j)=>C.skOnChops(id,j))})}
 function skNest(p,seq,pat,dens){if(skIsVC(p)){const n=vcChops(p).length;return pat&&window.STEPGEN?window.STEPGEN.nest(seq,pat,skDens(dens),()=>true,n):skDensify(seq,n,skDens(dens),()=>true)}const L=p.loops||[];return pat&&window.STEPGEN?window.STEPGEN.nest(seq,pat,skDens(dens),skOk(p),L.length):skDensify(seq,L.length,skDens(dens),skOk(p))}
 function skGen(id,p,seed){if(skIsVC(p))return vcGen(p,seed);const pat=skPattern(id,p,seed),cyc=(p.n||1)*(p.res||16);return pat?skNest(p,new Array(cyc).fill(-1),pat,p.density):null}
 function vcPattern(p,seed){const G=window.STEPGEN,C=vcChops(p);if(!G||!C.length)return null;const R=p.res||16,cyc=(p.n||1)*R;
  return G.pattern({voices:C.length,steps:cyc,res:R,run:skRun(p.run),seed,ok:()=>true,onsets:C.map((c,j)=>{const o=new Array(cyc).fill(false),s=vcOwnStep(p,j);if(s!=null)o[s]=true;return o})})}
 function vcGen(p,seed){const cyc=(p.n||1)*(p.res||16),n=vcChops(p).length,pat=vcPattern(p,seed);if(!n)return new Array(cyc).fill(-1);
  const out=pat?window.STEPGEN.nest(new Array(cyc).fill(-1),pat,skDens(p.density),()=>true,n):skDensify(new Array(cyc).fill(-1),n,skDens(p.density),()=>true);
  if(skDens(p.density)>0&&!out.some(j=>j>=0)){const s=vcOwnStep(p,0);out[s!=null?s:0]=0}return out}
 // (a press: skGenerate; its feel: vcFeel) -> what it writes
 function skPress(id,p){const rseed=1+Math.floor(Math.random()*2147483646),seq=skGen(id,p,rseed),attacks=seq.flatMap((v,s)=>v>=0&&v!==seq[s-1]?[s]:[]),f=G.feel({attacks,steps:(p.n||1)*(p.res||16),res:p.res||16,density:skDens(p.density),seed:rseed});return {rseed,seq,acc:f.acc}}
 // (the density's drag number: skDensPut, v in percent) -> what it writes
 function skDensPut(id,p,v){const density=skDens(v/100);return {density,seq:p.rseed?skNest(p,p.seq,skPattern(id,p,p.rseed),density):skDensify(p.seq,skIsVC(p)?vcChops(p).length:p.loops.length,density,skIsVC(p)?()=>true:skOk(p))}}
 function skRunPut(p,i,v){const r=skRun(p.run);r[i]=Math.max(1,Math.min(64,Math.round(v)||1));if(i&&r[1]<r[0])r[0]=r[1];if(!i&&r[0]>r[1])r[1]=r[0];return skRun(r)}
 return {rkGenerate,rkDensity,rkRun,skPress,skDensPut,skRunPut}})()"""

# one case: the part set as given, then each step done through FROZEN and through the page from the same state, with
# Math.random seeded alike for both. -> [{step, want, got}]
RUN = """a=>{const C=CRATE,M=C.MX,id=a.id,F=""" + FROZEN + """,rng=""" + RNG + """,R=Math.random,J=x=>JSON.parse(JSON.stringify(x??null));
  const seeded=(s,f)=>{Math.random=rng(s);try{return f()}finally{Math.random=R}};
  const p=()=>M.slots[id],rk=a.kind==='rack',out=[];
  const rackOf=q=>({n:q.n,run:q.run,density:q.density,rseed:q.rseed,pads:q.pads.map(x=>({kind:x.kind,mute:!!x.mute,steps:J(x.steps),vel:J(x.vel)??undefined,flam:J(x.flam)??undefined,pins:J(x.pins)??undefined}))});
  const rackForm=q=>J({rseed:q.rseed??null,density:q.density??null,run:q.run??null,pads:q.pads.map(x=>({steps:x.steps,vel:x.vel??null,flam:x.flam??null,pins:x.pins??null}))});
  const skForm=q=>J({rseed:q.rseed??null,density:q.density??null,run:q.run??null,seq:q.seq,acc:q.acc??null});
  const page=(st)=>{if(rk){M.rkOpen=id;C.setTab('M')}
   if(st[0]==='gen')document.querySelector(rk?`[data-rkstarter="${id}"]`:`[data-skrand="${id}"]`).click();
   else if(rk){const el=document.querySelector(st[0]==='dens'?`[data-rkdens="${id}"]`:`[data-rkrun="${id}:${st[1]}"]`);el.value=String(st[0]==='dens'?st[1]:st[2]);el.dispatchEvent(new Event('change',{bubbles:true}))}
   else C.TR.set(id,st[0]==='dens'?(a.kind==='vchop'?'vcdens':'skdens'):'skrun'+st[1],st[0]==='dens'?st[1]:st[2])};
  const frozen=(st)=>{const q=p();
   if(rk){const m=rackOf(q);if(st[0]==='gen')F.rkGenerate(m);else if(st[0]==='dens')F.rkDensity(m,st[1]);else F.rkRun(m,st[1],st[2]);return rackForm(m)}
   const o=Object.assign(J({rseed:q.rseed,density:q.density,run:q.run,seq:q.seq,acc:q.acc,nst:q.nst}),{});
   if(st[0]==='gen'){const r=F.skPress(id,q);Object.assign(o,J(r));o.nst=null}
   else if(st[0]==='dens'){if(C.skDens(st[1]/100)!==C.skDens(q.density))Object.assign(o,J(F.skDensPut(id,q,st[1])))}
   else o.run=F.skRunPut(q,st[1],st[2]);
   return skForm(o)};
  for(const [k,st] of a.steps.entries()){const s=a.seed*100+k,want=seeded(s,()=>frozen(st));seeded(s,()=>page(st));const got=rk?rackForm(p()):skForm(p());out.push({step:st.join(' '),want,got})}
  return out}"""

# each kind's cases: how the part is set, and the seed of its numbers; then STEPS
STEPS = {
    "rack": [["dens", 0.6], ["gen"], ["dens", 0.4], ["run", 1, 5], ["dens", 0.9], ["run", 0, 3], ["gen"], ["dens", 0.25],
             ["run", 0, 7], ["dens", 0.7], ["gen"]],
    "skip": [["dens", 40], ["gen"], ["dens", 72.5], ["run", 1, 5], ["dens", 15], ["run", 0, 3], ["gen"], ["dens", 92.5],
             ["run", 0, 6], ["dens", 50], ["gen"]],
    "vchop": [["dens", 31.25], ["gen"], ["dens", 62.5], ["run", 1, 4], ["dens", 18.75], ["run", 0, 2], ["gen"], ["dens", 93.75],
              ["run", 0, 5], ["dens", 50], ["gen"]],
}
SET = {
    "rack": "(p,o)=>{p.n=o.n;delete p.rseed;delete p.density;delete p.run;p.pads.forEach((x,j)=>{x.kind=o.kinds[j]||x.kind;x.mute=(o.mute||[]).includes(j);x.steps=[];x.vel={};delete x.flam;delete x.pins})}",
    "skip": "(p,o)=>{p.res=o.res;p.seq=Array.from({length:(p.n||1)*o.res},(_,s)=>s%3?s%p.loops.length:-1);delete p.rseed;delete p.density;delete p.run;delete p.acc;p.loops.forEach(l=>delete l.order)}",
    "vchop": "(p,o)=>{p.seq=p.seq.map((_,s)=>s%4?-1:s%8);delete p.nst;delete p.rseed;delete p.density;delete p.run;delete p.acc}",
}
CASES = {
    "rack": [dict(seed=1, n=1, kinds=["kick", "snare", "hat"]), dict(seed=2, n=2, kinds=["kick", "snare", "hat"]),
             dict(seed=3, n=1, kinds=["kick", "clap", "perc"], mute=[1]), dict(seed=4, n=2, kinds=["perc", "perc", "hat"]),
             dict(seed=5, n=1, kinds=["tom", "shaker", "cymbal"])],
    "skip": [dict(seed=11, res=16), dict(seed=12, res=8), dict(seed=13, res=16), dict(seed=14, res=32)],
    "vchop": [dict(seed=21), dict(seed=22), dict(seed=23), dict(seed=24)],
}


def _case(gp, kind, case):
    page, sid = gp["page"], gp["ids"][kind]
    if kind == "rack":
        _set(page, gp["ids"], "rack")
    page.evaluate(f"o=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];({SET[kind]})(p,o);CRATE.MX.skSel=null;CRATE.mxSave();CRATE.setTab('M')}}", case)
    page.wait_for_timeout(100)
    return page.evaluate(RUN, dict(id=sid, kind=kind, seed=case["seed"], steps=STEPS[kind]))


@pytest.mark.parametrize("kind", ["rack", "skip", "vchop"])
def test_generate_density_and_run_write_what_they_did_before(gp, kind):
    """For each case: a density change before any Generate, Generate, density and run changes between, and Generate
    again. The frozen rhythm wrappers now pass run starts to Feel for these plain patterns."""
    n = 0
    for case in CASES[kind]:
        for r in _case(gp, kind, case):
            assert r["want"] == r["got"], f"{kind} {case} {r['step']}: {json.dumps(r['want'])[:400]} -> {json.dumps(r['got'])[:400]}"
            n += 1
        assert any(x != -1 for x in (r["got"].get("seq") or [])) or kind == "rack"
    assert n == len(CASES[kind]) * len(STEPS[kind])


# ---------------------------------------------------------------- a one-shot's Generate (new in phase 4 step 3)

# the one-shot as save() wrote it: its pattern and Generate's fields
SHOT_STATE = """id=>{const s=JSON.parse(localStorage.getItem('dcStems')).slots[id]||{},o={};
  ['steps','gate','vel','density','run','rseed','accAmt','n'].forEach(k=>{o[k]=s[k]===undefined?null:s[k]});return o}"""


def _shot_state(page, sid):
    return page.evaluate(SHOT_STATE, sid)


@pytest.fixture
def shot(gp):
    """The one-shot, a bar, no steps, Generate's fields cleared; its own undo step."""
    page, sid = gp["page"], gp["ids"]["oneshot"]
    page.evaluate(f"""(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];p.n=1;p.steps=[];['gate','vel','handVel','shotCond','density','run','rseed','accAmt'].forEach(k=>delete p[k]);
        CRATE.MX.skSel=null;CRATE.mxSave();CRATE.setTab('M')}})()""")
    page.wait_for_selector(f'[data-osgen="{sid}"]')
    page.wait_for_timeout(700)   # (what follows is its own undo step)
    return page, sid


def _press(page, sid, seed):
    """Generate pressed, Math.random seeded (the press's seed is its first draw)."""
    page.evaluate(f"""s=>{{const R=Math.random,rng=({RNG})(s);Math.random=rng;try{{document.querySelector('[data-osgen="{sid}"]').click()}}finally{{Math.random=R}}}}""", seed)


def _gaps(steps):
    return [b - a for a, b in zip(steps, steps[1:])]


def _feel(page, seed, attacks, cyc=16):
    return page.evaluate(f"STEPGEN.feel({{steps:{cyc},res:16,seed:{seed},attacks:{attacks}}}).acc")


def test_a_one_shot_generates_with_density_run_and_accent(shot):
    """Generate on a one-shot: hits a run apart at least (2 steps by default), a quarter of the cycle at most, about
    one in three accented and the rest at 0.62 (Accent 50, the slicer's ratio); the same seed gives the same pattern
    (GEN.fresh); the press's seed is kept."""
    page, sid = shot
    _press(page, sid, 7)
    st = _shot_state(page, sid)
    steps, seed = st["steps"], st["rseed"]
    assert seed and 1 <= len(steps) <= 4 and all(g >= 2 for g in _gaps(steps)), st
    acc = _feel(page, seed, steps)
    assert sum(acc) == max(1, round(len(steps) / 3))
    assert {int(k): v for k, v in (st["vel"] or {}).items()} == {s: 0.62 for s in steps if not acc[s]}
    fresh = page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];return CRATE.GEN.fresh(p,{seed})}})()")
    assert [s for s, x in enumerate(fresh) if x >= 0] == steps
    assert st["density"] is None and st["run"] is None and st["accAmt"] is None   # (the defaults: not written)
    # another seed, a run of 4 to 6: hits 4 steps apart at least
    page.evaluate(f"(()=>{{const T=CRATE.TR;T.set({json.dumps(sid)},'osrun1',6);T.set({json.dumps(sid)},'osrun0',4)}})()")
    assert _shot_state(page, sid)["run"] == [4, 6] and _shot_state(page, sid)["steps"] == steps   # (a run waits for the next press)
    for k in range(5):
        _press(page, sid, 100 + k)
        got = _shot_state(page, sid)["steps"]
        assert got and all(g >= 4 for g in _gaps(got)), got


def test_a_one_shots_density_nests_and_accent_sets_the_strengths(shot):
    """The density thins or fills along the last press's pattern (down and back up gives the same hits, at the same
    strengths); never more hits than the pattern has. Accent sets every hit's strength again from the press's accents:
    100 puts the others at 0.31, 0 leaves every hit full (no strengths written)."""
    page, sid = shot
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osrun0',1);CRATE.TR.set({json.dumps(sid)},'osrun1',2)")
    _press(page, sid, 11)
    a = _shot_state(page, sid)
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osdens',75)")
    b = _shot_state(page, sid)
    assert b["density"] == 0.75 and set(a["steps"]) < set(b["steps"]), (a, b)
    acc = _feel(page, a["rseed"], b["steps"])
    assert {int(k): v for k, v in (b["vel"] or {}).items()} == {s: 0.62 for s in b["steps"] if not acc[s]}
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osdens',100)")
    full = _shot_state(page, sid)["steps"]
    pat = page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];return CRATE.GEN.pattern(p,{a['rseed']}).order.length}})()")
    assert len(full) == pat < 16                                     # (the pattern's hits, no more)
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osdens',25)")
    c = _shot_state(page, sid)
    assert c["steps"] == a["steps"] and c["vel"] == a["vel"]
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osacc',100)")
    d = _shot_state(page, sid)
    acc = _feel(page, a["rseed"], d["steps"])
    assert d["accAmt"] == 100 and {int(k): v for k, v in (d["vel"] or {}).items()} == {s: 0.31 for s in d["steps"] if not acc[s]}
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osacc',0)")
    assert _shot_state(page, sid)["vel"] is None
    page.evaluate(f"CRATE.TR.set({json.dumps(sid)},'osacc',50)")
    assert _shot_state(page, sid)["accAmt"] is None and _shot_state(page, sid)["vel"] == a["vel"]


def test_a_press_is_one_undo_step_and_drops_the_selection(shot):
    """Two presses in quick succession are two undo steps; a press drops the one-shot's selection (⌘A made it)."""
    page, sid = shot
    _press(page, sid, 21)
    first = _shot_state(page, sid)
    page.click(f'[data-mxstep="{sid}:{first["steps"][0]}"]', modifiers=["Shift"])   # (focus the grid: a gate, its own step)
    page.wait_for_timeout(700)
    ref = _shot_state(page, sid)
    page.focus(f'[data-pgrid="{sid}"]')
    page.keyboard.press("Meta+a")
    assert page.evaluate(f"(S=>!!S&&S.id==={json.dumps(sid)}&&S.steps.size>0)(CRATE.MX.skSel)")
    _press(page, sid, 22)
    assert page.evaluate("CRATE.MX.skSel") is None
    second = _shot_state(page, sid)
    _press(page, sid, 23)
    assert _shot_state(page, sid)["rseed"] != second["rseed"]
    page.keyboard.press("Meta+z")
    settle(page)
    assert _shot_state(page, sid) == second
    page.keyboard.press("Meta+z")
    settle(page)
    assert _shot_state(page, sid) == ref
    assert ref["gate"] and not second["gate"]                         # (a press writes every hit new: no gates)


def test_the_wheel_sets_a_one_shots_strength_by_hand(shot):
    """Scrolling over a step sets its strength a tenth at a time (up from an empty step: a soft hit; down to nothing:
    the hit is off), as on the rack; ⇧-click is still its gate. Each strength is saved, sent and played."""
    page, sid = shot
    page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];p.steps=[0,6];CRATE.mxSave();CRATE.setTab('M')}})()")
    cell = f'[data-mxstep="{sid}:6"]'
    assert page.evaluate(f"document.querySelector('{cell}').classList.contains('on')")
    page.locator(cell).scroll_into_view_if_needed()
    box = _box(page, cell)
    page.mouse.move(box["x"] + box["w"] / 2, box["y"] + box["h"] / 2)
    page.mouse.wheel(0, 100)
    page.wait_for_function(f"(JSON.parse(localStorage.getItem('dcStems')).slots[{json.dumps(sid)}].vel||{{}})[6]===0.9")
    page.mouse.wheel(0, 100)
    page.wait_for_function(f"(JSON.parse(localStorage.getItem('dcStems')).slots[{json.dumps(sid)}].vel||{{}})[6]===0.8")
    st = _shot_state(page, sid)
    assert st["steps"] == [0, 6] and st["vel"] == {"6": 0.8}
    assert page.evaluate(f"getComputedStyle(document.querySelector('{cell}')).opacity") == "0.8"
    req = page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];return [BLEND.shotVel(p),BLEND.partSig(p).includes('\"vel\"')]}})()")
    assert req == [{"6": 0.8}, True]
    page.mouse.wheel(0, -100)
    page.wait_for_function(f"(JSON.parse(localStorage.getItem('dcStems')).slots[{json.dumps(sid)}].vel||{{}})[6]===0.9")
    page.mouse.wheel(0, -100)
    page.wait_for_function(f"!(6 in (JSON.parse(localStorage.getItem('dcStems')).slots[{json.dumps(sid)}].vel||{{}}))")
    assert _shot_state(page, sid)["steps"] == [0, 6]
    empty = f'[data-mxstep="{sid}:3"]'
    assert not page.evaluate(f"document.querySelector('{empty}').classList.contains('on')")
    b = _box(page, empty)
    page.mouse.move(b["x"] + b["w"] / 2, b["y"] + b["h"] / 2)
    page.mouse.wheel(0, -100)
    page.wait_for_function(f"JSON.parse(localStorage.getItem('dcStems')).slots[{json.dumps(sid)}].steps.includes(3)")
    assert _shot_state(page, sid)["vel"] == {"3": 0.1}
    page.mouse.wheel(0, 100)
    page.wait_for_function(f"!JSON.parse(localStorage.getItem('dcStems')).slots[{json.dumps(sid)}].steps.includes(3)")
    st = _shot_state(page, sid)
    assert st["steps"] == [0, 6] and not st["vel"]
    page.click(cell, modifiers=["Shift"])
    assert _shot_state(page, sid)["gate"] == {"6": 0.5}


def test_a_hit_moved_takes_its_strength(shot):
    """The grid's edits carry a hit's strength (PAT: a one-shot hit's v), as they carry its gate."""
    page, sid = shot
    page.evaluate(f"""(()=>{{const P=CRATE.PAT,p=CRATE.MX.slots[{json.dumps(sid)}];p.steps=[0,6];p.vel={{6:0.4}};p.gate={{6:0.5}};
        const r=P.move(P.of(p),[6],0,2,false);P.set(p,r.pat);CRATE.mxSave()}})()""")
    st = _shot_state(page, sid)
    assert st["steps"] == [0, 8] and st["vel"] == {"8": 0.4} and st["gate"] == {"8": 0.5}
    page.evaluate(f"""(()=>{{const P=CRATE.PAT,p=CRATE.MX.slots[{json.dumps(sid)}];P.set(p,P.remove(P.of(p),[8]).pat);CRATE.mxSave()}})()""")
    st = _shot_state(page, sid)
    assert st["steps"] == [0] and not st["vel"]


def test_a_one_shot_without_strengths_signs_and_sends_as_before(shot):
    """None of Generate's fields set: the mix's dirty check, the strip's signatures and the render request are as they
    were (nothing added); set, each carries them."""
    page, sid = shot
    page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];p.steps=[0,6];p.vel={{}};CRATE.mxSave()}})()")
    plain = page.evaluate(f"""(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];return {{sig:CRATE.mxSig(),part:BLEND.partSig(p),vel:BLEND.shotVel(p)??null}}}})()""")
    assert '"gen"' not in plain["sig"] and '"vel"' not in plain["part"] and plain["vel"] is None
    page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];p.vel={{6:0.5}};CRATE.mxSave()}})()")
    assert '"gen",{"vel":{"6":0.5}}' in page.evaluate("CRATE.mxSig()")
    page.evaluate(f"(()=>{{const p=CRATE.MX.slots[{json.dumps(sid)}];p.vel={{3:0.5}};CRATE.mxSave()}})()")   # (a strength on a step that does not play: none)
    assert '"gen"' not in page.evaluate("CRATE.mxSig()") and _shot_state(page, sid)["vel"] is None


def test_hand_velocity_survives_accent_thinning_and_regeneration(shot):
    page, sid = shot
    _press(page, sid, 11)
    step = _shot_state(page, sid)["steps"][0]
    cell = page.locator(f'[data-mxstep="{sid}:{step}"]')
    cell.dispatch_event("wheel", {"deltaY": 100})
    level = _shot_state(page, sid)["vel"][str(step)]
    for name, value in [("osacc", 0), ("osdens", 0), ("osdens", 25), ("osacc", 100)]:
        page.evaluate("([id,k,v])=>CRATE.TR.set(id,k,v)", [sid, name, value])
        if name == "osdens" and value == 0:
            assert step not in _shot_state(page, sid)["steps"]
        else:
            assert _shot_state(page, sid)["vel"][str(step)] == level
    _press(page, sid, 11)
    assert _shot_state(page, sid)["vel"][str(step)] == level
    for _ in range(10):
        cell.dispatch_event("wheel", {"deltaY": -100})
    page.evaluate("id=>CRATE.TR.set(id,'osacc',75)", sid)
    saved = page.evaluate("id=>JSON.parse(localStorage.dcStems).slots[id]", sid)
    assert saved["handVel"] == {str(step): 1}
    assert str(step) not in saved.get("vel", {})
    assert page.evaluate("""([id,step])=>{
      const P=CRATE.PAT,p=JSON.parse(localStorage.dcStems).slots[id];
      P.set(p,P.move(P.of(p),[step],0,1,false).pat);
      const moved=p.handVel[step+1];
      P.set(p,P.remove(P.of(p),[step+1]).pat);
      return [moved,p.handVel??null];
    }""", [sid, step]) == [1, None]


def test_accent_ignores_hits_that_cannot_sound(shot):
    page, sid = shot
    page.evaluate("""id=>{
      const p=CRATE.MX.slots[id];
      Object.assign(p,{rseed:11,steps:[0,4,8,12],shotCond:[{w:0},null,null,null,{ab:'fill'}],
                       every:2,loopA:1,shotFill:2});
      CRATE.TR.set(id,'osacc',100);
    }""", sid)
    vel = _shot_state(page, sid)["vel"]
    assert vel["0"] == vel["4"] == .31
    assert sum(str(s) not in vel for s in [8, 12]) == 1
