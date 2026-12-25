"""The Mashup one-shot clock counts silent pattern passes, including on held pads."""
import os
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "digitalcrate/static"
pytestmark = pytest.mark.ui


@pytest.fixture(scope="module")
def play():
    from playwright.sync_api import sync_playwright

    studio = (STATIC / "studio.js").read_text()
    start = studio.index(" const osTrim=")
    player = studio[start:studio.index(" function play(on)", start)]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        page = browser.new_page()
        page.add_script_tag(path=str(STATIC / "mx-voice.js"))
        page.add_script_tag(path=str(STATIC / "mx-explore.js"))
        page.evaluate("""() => {
          window.CRATE={holdLoop:buf=>({buf,a:0,b:buf.duration})};
          window.render=async ({part,bars,profile,trace})=>{
            const rate=44100,AC=new OfflineAudioContext(1,rate*((bars||1)*2+.5),rate);
            const buf=AC.createBuffer(1,4410,rate);
            buf.getChannelData(0).fill(1);
            const p={buf,_c:{in:AC.destination},...part};
            const MX={order:['a'],slots:{a:p},on:true,t0:0,grooveHits:true,
                      info:{groove:{prof:profile||[.2,...Array(15).fill(0)]}}};
            const voices=MASHUP.voice(new Set()),barLenM=()=>2,isOS=()=>true;
            const TR={prAt:()=>0,semis:x=>x},rackTick=()=>{},skipTick=()=>{};
            const hits=[];
            if(trace){
              MX.t0=.05-Math.min(0,voices.grooveShift(MX,0,1/8));
              const start=voices.start;
              voices.start=(ctx,dest,b,t,o)=>{
                hits.push([t-MX.t0,o.duration,o.gain]);
                return start(ctx,dest,b,t,o);
              };
            }
            // Explore with one idea, the part `idea`: chosen before the clock starts to move, so heard from bar 2 on
            const none=()=>{},now=(id,p)=>{const {buf,_c,idea,_next,...rest}=p;return rest};
            const explore=MASHUP.explore({MX,AC,role:()=>'oneshot',isRk:()=>false,isSk:()=>false,has:p=>!!p,barLen:barLenM,slotNow:now,hpush:none,save:none,
              markSave:none,draw:none,refits:none,play:none,apply:none,skSel:()=>[],perPass:()=>false,checkpoint:none,shut:none,cuts:{known:()=>null},behind:{now:()=>[],ask:()=>null,sound:()=>({})},label:x=>x,
              ideas:b=>({ideas:[{name:'Idea',say:'',part:{...b,...part.idea}}],why:null})});
            // PLAYER
            if(part.idea){p.sample=p.sample||'s';explore.open('a');explore.choose(1)}
            if(!bars)return osPeriod(p);
            let clock=0;
            Object.defineProperty(AC,'currentTime',{get:()=>clock,configurable:true});
            for(;clock<bars*2-.2;clock+=.05)osTick();
            delete AC.currentTime;
            const samples=(await AC.startRendering()).getChannelData(0);
            if(trace)return hits.map(([t,d,v])=>[t,d,v,samples[Math.round((t+MX.t0+.01)*rate)]]);
            return Array.from({length:bars*16},(_,s)=>samples[Math.round((s/8+.06)*rate)]);
          };
        }""".replace("// PLAYER", player))
        def render(bars, *, trace=False, profile=None, **part):
            return page.evaluate("args=>render(args)", dict(bars=bars, part=part, trace=trace, profile=profile))
        yield render
        browser.close()


def test_absolute_step_condition_and_two_bar_loop(play):
    # Every second pattern plays. Step 4 also needs pass 4 of 4, counting silent patterns.
    cond = [None] * 32
    cond[4] = {"ab": [4, 4]}
    audio = play(8, n=2, steps=[0, 4, 16], every=2, loopA=2, shotCond=cond)
    assert [i for i, level in enumerate(audio) if level] == [32, 48, 96, 100, 112]


def test_held_pad_skips_retrigger_and_stops_at_silent_pass(play):
    cond = [None] * 16
    cond[0], cond[8] = {"ab": [1, 3]}, {"ab": [2, 3]}
    audio = play(3, hold=True, steps=[0, 8], shotCond=cond, vel={"8": .5})
    assert audio == pytest.approx([1] * 24 + [.5] * 8 + [0] * 16)


def test_default_and_malformed_rules_keep_the_first_turn(play):
    for fields in ({}, {"loopA": 3, "shotCond": [{"ab": [2, 5]}]}):
        audio = play(4, every=2, steps=[0], **fields)
        assert [i for i, level in enumerate(audio) if level] == [0, 32]


def test_fourth_loop_answer_across_wrap(play):
    for fields, expected in (({}, [0, 64]), ({"loopA": 4}, [48, 112])):
        audio = play(8, every=4, steps=[0], **fields)
        assert [i for i, level in enumerate(audio) if level] == expected


def test_fill_and_nofill_count_silent_turns(play):
    cond = [None] * 16
    cond[0], cond[4] = {"ab": "fill"}, {"ab": "nofill"}
    p = dict(steps=[0, 4], shotCond=cond, every=2, loopA=2)
    assert play(0, **p) == 2
    assert play(0, **p, shotFill=4) == 4
    for fill, expected in [(None, [20, 52]), (4, [20, 48]), (2, [16, 48])]:
        audio = play(4, **p, shotFill=fill)
        assert [i for i, v in enumerate(audio) if v] == expected


def test_chance_is_seeded_by_absolute_pass_and_step(play):
    cond = [None] * 16
    cond[0], cond[4], cond[11] = {"w": .5}, {"w": .5}, {"w": .5}
    p = dict(steps=[0, 4, 11], shotCond=cond, shotSeed=12345)
    assert play(0, **p) == 8
    audio = play(16, **p)
    for step, passes in [(0, [0, 1, 3, 4, 6]), (4, [0, 2]), (11, [1, 3, 4, 6, 7])]:
        assert [k for k, v in enumerate(audio[step::16]) if v] == passes + [k + 8 for k in passes]
    cond[0]["ab"] = [1, 3]
    cond[4]["ab"] = "fill"
    assert play(0, **p, shotFill=2) == 24
    audio = play(8, **p, shotFill=2)
    assert [k for k, v in enumerate(audio[::16]) if v] == [0, 3, 6]
    assert not any(audio[4::16])


def test_zero_chance_and_invalid_chance(play):
    p = dict(steps=list(range(6)), shotCond=[{"w": w} for w in [0, 1, -1, 2, "0", None]])
    assert play(0, **p) == 1
    assert play(1, **p)[:6] == [0, 1, 1, 1, 1, 1]


def test_held_chance_retrigger_uses_the_same_draw(play):
    cond = [None] * 16
    cond[4] = {"w": .5}
    p = dict(steps=[0, 4], shotCond=cond, shotSeed=12345, hold=True, vel={"4": .5})
    audio = play(4, **p)
    assert audio == pytest.approx(([1] * 4 + [.5] * 12 + [1] * 16) * 2)


def test_feel_repeats_with_master_groove_and_starts_early(play):
    # Seed 1 pushes step 0 early and step 1 late. Its strength draw is independent.
    hits = play(2, trace=True, profile=[-.2, .1] + [0] * 14, steps=[0, 1],
                shotTime=1, shotSwing=.2, shotDynamics=1, vel={"0": .5})
    assert len(hits) == 4
    for bar in range(2):
        t, _, gain, level = hits[2 * bar]
        assert t == pytest.approx(2 * bar - .025 - .01057604357)
        assert [gain, level] == pytest.approx([.5 * .8872404033] * 2)
        t, _, gain, level = hits[2 * bar + 1]
        assert t == pytest.approx(2 * bar + .125 + .0125 + .025 + .00236522479)
        assert [gain, level] == pytest.approx([1, 1])


def test_feel_bounds_holds_and_silent_boundaries(play):
    hits = play(2, trace=True, profile=[-.4, .2] + [0] * 14, steps=[0, 1], every=2,
                shotTime=1, shotSwing=.4, shotDynamics=.5, feelSeed=100, hold=True)
    (t0, d0, _, _), (t1, d1, gain, level) = hits
    assert [t0, t1] == pytest.approx([-.45 * .125, 1.45 * .125])
    assert t0 + d0 == pytest.approx(t1)
    assert t1 + d1 == pytest.approx(2)
    assert [gain, level] == pytest.approx([(1 + .9243457929) / 2] * 2)


def test_explore_switches_at_a_bar_with_lookahead(play):
    audio = play(3, n=1, steps=[0, 14], idea={"steps": [0, 7, 14], "vel": {"7": .62}})
    assert [s for s, value in enumerate(audio) if value] == [0, 14, 16, 23, 30, 32, 39, 46]
    assert audio[23] == pytest.approx(.62)


def test_an_idea_of_another_length_comes_in_at_its_own_bar(play):
    """Four bars in place of one: from bar 2 it is in its own second bar, as if it had played from the start."""
    audio = play(6, n=1, steps=[0, 14], idea={"n": 4, "steps": [0, 20, 40, 60]})
    assert [s for s, value in enumerate(audio) if value] == [0, 14, 20, 40, 60, 64, 84]
    audio = play(5, n=4, steps=[0, 20, 40, 60], idea={"n": 1, "steps": [3]})
    assert [s for s, value in enumerate(audio) if value] == [0, 19, 35, 51, 67]


def test_an_idea_that_waits_its_turn(play):
    audio = play(6, n=1, steps=[0, 4], idea={"every": 2})
    assert [s for s, value in enumerate(audio) if value] == [0, 4, 32, 36, 64, 68]


def test_a_held_sound_is_handed_over_on_the_bar_line(play):
    """The old one is let go there, and the note of the idea that would be sounding by then comes in at its own strength."""
    audio = play(5, n=2, hold=True, steps=[0], idea={"steps": [0, 8], "vel": {"8": .5}})
    assert audio == pytest.approx([1] * 16 + [.5] * 16 + [1] * 8 + [.5] * 24 + [1] * 8 + [.5] * 8, abs=.02)
    audio = play(3, n=1, hold=True, steps=[0], idea={"every": 2})          # (its turn to be silent: the old sound stops)
    assert audio == pytest.approx([1] * 16 + [0] * 16 + [1] * 16, abs=.02)
    audio = play(3, n=2, hold=True, steps=[0], idea={"steps": [4, 24]})     # (its note from bar 1 goes on)
    assert audio == pytest.approx([1] * 16 + [1] * 32, abs=.02)
