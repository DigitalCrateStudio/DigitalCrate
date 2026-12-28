"""The delay's echoes in the page (studio.js: BLEND.echoQ, applyChain): the same sum as the server's, they always die away, and nothing jumps while they ring."""
import numpy as np
import pytest

from digitalcrate import mixfx
from test_mashup_beat1_ui import opened, site  # noqa: F401
from test_sliders_ui import box, fx, value  # noqa: F401

pytestmark = pytest.mark.ui
SR = 44100

RING = """async({secs,moves,hz,old})=>{const sr=44100,n=Math.round(sr*secs),ctx=new OfflineAudioContext(1,n,sr),BL=BLEND,b=ctx.createBuffer(1,sr,sr),d=b.getChannelData(0);
 let q=1;for(let i=0;i<8820;i++){q=(q*16807)%2147483647;d[i]=(hz?Math.sin(2*Math.PI*hz*i/sr):q/1073741823-1)*.5*Math.sin(Math.PI*i/8820)}
 const s=ctx.createBufferSource();s.buffer=b;const c=BL.mkChain(ctx,ctx.destination,BL.duckBus(ctx));s.connect(c.in);s.start(.1);
 const was=BL.echoQ;if(old)BL.echoQ=()=>1;
 const base={gain:1,eq:[0,0,0],send:.5,harm:0,hk:'drive',rev:0,key:false,duck:0};
 for(const [t,fb,delay] of moves)BL.applyChain(c,{...base,fb,delay},t);
 BL.echoQ=was;
 const y=(await ctx.startRendering()).getChannelData(0),w=sr/2,rms=[],jump=[];
 for(let i=0;i+w<=n;i+=w){let a=0,m=0;for(let k=i;k<i+w;k++){a+=y[k]*y[k];if(k>1)m=Math.max(m,Math.abs(y[k]-2*y[k-1]+y[k-2]))}rms.push(Math.sqrt(a/w));jump.push(m)}
 return {rms,jump}}"""


def test_the_page_and_the_server_have_one_sum(fx):
    at = [round(v, 3) for v in np.arange(0, 0.951, 0.005)]
    got = fx("other").evaluate("v=>v.map(BLEND.echoQ)", at)
    assert got == pytest.approx([mixfx.echo_q(v) for v in at], abs=1e-9)
    assert all(q == 1 for q, v in zip(got, at) if v <= 0.77)


def test_a_long_echo_fades_in_the_page_too(fx):
    page = fx("other")
    for fb, delay in ((0.8, 0.25), (0.85, 0.375), (0.9, 0.0862), (0.9, 0.5)):
        r = np.array(page.evaluate(RING, dict(secs=60, moves=[[0, fb, delay]], hz=0))["rms"])
        k = r[2:].reshape(2, -1).mean(1) if len(r) % 2 == 0 else r[2:-1].reshape(2, -1).mean(1)
        assert r.max() < 1 and k[1] < k[0] / 2 and r[-4:].max() < r[4:12].max() / 4, (fb, delay)
    grown = page.evaluate(RING, dict(secs=60, moves=[[0, 0.9, 0.25]], hz=0, old=True))["rms"]
    assert grown[-1] > 100 * max(grown[:4])                              # (as it was)


def test_nothing_jumps_while_it_rings(fx):
    """The feedback dragged up to 90% and back, and up again, sixty times a second: a low tone's echoes go on without a click. The time changed as well: no
    louder than the glide of the same time change was before."""
    page = fx("other")
    drag = [[0, 0.35, 0.25]] + [[1 + i / 60, 0.35 + 0.55 * abs(np.sin(i / 40)), 0.25] for i in range(300)]
    r = page.evaluate(RING, dict(secs=10, moves=drag, hz=300))
    calm = max(r["jump"][:2])
    assert max(r["jump"][2:]) <= calm * 1.05 and max(r["rms"][2:]) <= max(r["rms"][:2]) * 1.05
    time = [[0, 0.9, 0.25], [2, 0.9, 0.375], [4, 0.6, 0.25]]
    now, was = (page.evaluate(RING, dict(secs=10, moves=time, hz=300, old=v))["jump"] for v in (False, True))
    assert max(now) <= max(was) * 1.02


def test_the_slider_up_to_90_and_back_while_it_plays(fx):
    page = fx("other", dly=0.4)
    page.evaluate("CRATE.mxPlay(true)")
    at = "(()=>{const c=CRATE.MX.slots.other._c;return [c.fb.gain.value,c.lp.Q.value]})()"
    assert page.evaluate(at)[1] == 1
    peak = lambda q: (lambda s: s / np.sqrt(s - 0.25) if s > 0.5 else 1.0)(10 ** (q / 10))  # noqa: E731
    x, y, w = box(page, "other:fb")
    page.mouse.move(x + w * .4, y)
    page.mouse.down()
    seen = []
    for f in (*np.linspace(.4, 1.1, 15), *np.linspace(1.1, .3, 15), 1.1):
        page.mouse.move(x + w * f, y)
        page.wait_for_timeout(30)
        if f > .85:                                                    # (at rest: on the way the page reads the two a few ms apart; test_echo_loop has the way)
            page.wait_for_timeout(200)
            seen.append(page.evaluate(at))
    page.wait_for_timeout(300)
    fb, q = page.evaluate(at)
    assert value(page, "other:fb") == 90 and fb == pytest.approx(0.9, abs=0.002) and q == pytest.approx(mixfx.echo_q(0.9), abs=0.01)
    assert len(seen) > 10 and max(a * peak(b) for a, b in seen) < 0.971
    page.mouse.move(x + w * .4, y)
    page.mouse.up()
    page.wait_for_timeout(500)
    assert page.evaluate(at)[1] == pytest.approx(1, abs=1e-3)
    page.evaluate("CRATE.mxPlay(false)")
