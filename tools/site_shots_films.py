"""The website's clips and sounds (tools/site_shots.py runs them, muted: the sound is taken inside the page). Each function is one page; what is not the
app's, a song as it is on the record, comes from its file. A clip has its own sound."""
import numpy as np
import site_shots_instruments as I
import trailer as T
from site_sound import gain_to, leveled, library_db, read, record, save_sound, song

PLAN = {}      # site/shots.yml
MEDIA = T.ROOT / "site" / "media"


async def mix(t, snap="all", kind=None):
    """The mix at one of its snapshots, from its top, stopped."""
    await t.open()
    await T.open_mix(t, PLAN["mixes"][kind] if kind else PLAN["mix"], PLAN["snapshots"][snap])
    await top(t)
    await t.page.add_style_tag(content="#toast{display:none!important}")      # (a message of the video's library, about its samples)


async def top(t):
    await t.page.evaluate("document.querySelectorAll('main,html').forEach(e=>{e.style.scrollBehavior='auto';e.scrollTop=0})")
    await t.page.wait_for_timeout(300)


async def play(t, on=True):
    if await t.page.evaluate("CRATE.MX.on") != on:
        await t.page.click("#mxplay")
    await t.page.wait_for_timeout(300)


async def solo(t, *ids):
    """Only these are heard (none: all)."""
    await t.page.evaluate("""ids=>{const M=CRATE.MX,on=()=>M.order.filter(i=>M.slots[i]&&M.slots[i].solo),b=i=>document.querySelector(`[data-mxsolo="${i}"]`);
        for(const i of on())b(i).dispatchEvent(new MouseEvent('click',{bubbles:true,metaKey:true}));
        for(const i of ids)b(i).dispatchEvent(new MouseEvent('click',{bubbles:true,metaKey:true}))}""", list(ids))
    await t.page.wait_for_timeout(200)


async def to(t, snap, dur=.5):
    """A snapshot pressed, by the hand that is seen; it comes in on its line."""
    k = PLAN["snapshots"][snap]
    await t.click(f'[data-sn="{k}"]', dur)
    await t.until(f"CRATE.MX.snapSel==={k}", 20)


async def sound(t, name, group, bars=4, wait=2):
    """So many bars of what plays, from a bar line on."""
    await t.bar(f"{name}0", n=wait)
    await t.bars_from(f"{name}0", f"{name}1", bars)
    t.cut(name, f"{name}0", f"{name}1", group)


def as_recorded(t, group, together=False):
    """{name: sound}, written as they are on the record; together: they keep their levels beside each other."""
    x = {n: v for n, v in group.items() if t.wants(n)}
    if not x:
        return
    (MEDIA / t.tag).mkdir(parents=True, exist_ok=True)
    db = min(gain_to(v, T.SR) for v in x.values())
    for n, v in x.items():
        save_sound(MEDIA / t.tag / n, leveled(v, T.SR, db if together else gain_to(v, T.SR)), T.SR)


async def slot(t, k):
    return await t.page.evaluate("k=>{const p=CRATE.MX.slots[k];return JSON.parse(JSON.stringify(p,(n,v)=>n[0]==='_'||n==='buf'||n==='wbuf'?undefined:v))}", k)


async def studio(t):
    tr = PLAN["tracks"]
    as_recorded(t, {n: record(*PLAN["record"][n]) for n in ("horns", "voice", "drums") if t.wants(n)})
    if not t.wants("mix", "a", "b", "c", "clip"):
        return
    await mix(t, "all")
    await t.begin()
    await play(t)
    if t.wants("mix"):
        await solo(t, tr["horns"], tr["voice"], tr["drums"])
        await sound(t, "mix", "mix")
        await solo(t)
    for name, snap in (("a", "opening"), ("b", "voice"), ("c", "all")):
        if t.wants(name):
            await to(t, snap, .1)
            await sound(t, name, "snaps", wait=1)
    if t.wants("clip"):      # (drums alone, then the other parts, each from another song)
        await to(t, "all", .1)
        rest = [tr[x] for x in ("bass", "keys", "voice", "horns")]
        for k in rest:
            await t.page.click(f'[data-mxmute="{k}"]')
        await t.bar("k0", n=2)
        for k in rest:
            await t.bar(n=1, lead=.75)
            await t.click(f'[data-mxmute="{k}"]', .55)
        await t.bar("poster", n=1)
        await t.bar("k1", n=2)
        t.cut("clip", "k0", "k1", None)
    await t.end()


async def song_tracks(t):
    k, bar, n = PLAN["record"]["parts"]
    as_recorded(t, {name: record(k, bar, n, None if name == "whole" else name) for name in ("whole", "drums", "bass", "vocals", "other") if t.wants(name)}, together=True)


async def snapshots(t):
    """From the first snapshot to the second: at once, and in the play strip, over so many bars."""
    pg = t.page
    await mix(t, "opening")
    await t.begin()
    await play(t)
    if t.wants("cut"):
        await t.bar("cut0", n=1)
        await t.bar(n=2, lead=.9)
        await to(t, "beat", .3)
        await t.bars_from("cut0", "cut1", 10)
        t.cut("cut", "cut0", "cut1", "over")
    await play(t, False)
    for name, bars, group in (("blend", 8, "over"), ("clip", 4, None)):
        if not t.wants(name):
            continue
        await pg.click("#snplay")
        await pg.wait_for_selector("#pbm")
        await pg.select_option("#pbbars", str(bars))
        await pg.select_option("#pbhold", index=0)
        await pg.wait_for_timeout(1500)
        if not await pg.evaluate("CRATE.PB.playing"):
            await pg.click("#pbplay")
        await pg.wait_for_timeout(1200)
        await t.click("#pbauto", .5)
        await away(t)
        await t.until("CRATE.PB.ph&&CRATE.PB.ph.kind==='move'", 60)
        from_, to_ = (-1, bars + 1) if name == "blend" else (-1.0, bars + 1)
        for label, n in ((f"{name}0", from_), (f"{name}1", to_), *((("poster", bars * .6),) if name == "clip" else ())):
            await t.mark(label, await pg.evaluate("""n=>{const o=AC.getOutputTimestamp();return (performance.timeOrigin+o.performanceTime)/1000+(CRATE.PB.ph.from+n*240/CRATE.MX.bpm)-o.contextTime}""", n))
        await t.wait(max(0, t.marks[f"{name}1"] - await pg.evaluate("(performance.timeOrigin+performance.now())/1000")) + .3)
        t.cut(name, f"{name}0", f"{name}1", group)
        await pg.click("#pbback")
        await pg.wait_for_timeout(800)
        await play(t, False)
    await t.end()


async def away(t):
    """The hand out of the way, in the corner."""
    await t.move(T.PW - 1, T.PH - 1, .4)


async def knob(t, sel, share, dur=1.2):
    """A field drawn to a share of its width."""
    b = await t.page.locator(sel).first.bounding_box()
    await t.move(b["x"] + b["width"] * .1, b["y"] + b["height"] / 2, .4)
    await t.drag(b["x"] + b["width"] * share, b["y"] + b["height"] / 2, dur)


async def field(t, sel, value, name="value"):
    """A field typed: its new value."""
    for _ in range(60):
        now = await t.page.locator(sel).first.evaluate("e=>+(e.querySelector('b')||e).textContent.replace(/[^0-9.−-]/g,'').replace('−','-')")
        if abs(now - value) < 1e-6:
            return
        await t.page.press(sel, "ArrowUp" if now < value else "ArrowDown")
        after = await t.page.locator(sel).first.evaluate("e=>+(e.querySelector('b')||e).textContent.replace(/[^0-9.−-]/g,'').replace('−','-')")
        if (now - value) * (after - value) < 0 or after == now:
            return


async def sound_page(t):
    pg, v = t.page, PLAN["tracks"]["voice"]
    hall, dist = (f'[data-v="{v}:br{x}"]' for x in ("hall", "dist"))
    await mix(t, "all")
    await t.begin()
    await play(t)
    if t.wants("raw", "placed"):
        await sound(t, "placed", "placed")
    if t.wants("near", "far", "clip"):
        await I.opened(t, v, "fx")
        await pg.wait_for_timeout(500)
    if t.wants("near", "far"):
        await solo(t, v)
        await sound(t, "near", "near")
        await field(t, hall, 60)
        await field(t, dist, 60)
        await sound(t, "far", "far", wait=3)
        await field(t, hall, 0)
        await field(t, dist, 0)
        await solo(t)
    if t.wants("clip"):
        await t.bar("k0", n=2)
        await t.wait(1.2)
        await knob(t, hall, .62, 1.6)
        await t.bar("poster", n=2)
        await knob(t, dist, .6, 1.4)
        await t.bar(n=2)
        await t.move(*(await t.at(hall)))
        await field(t, hall, 0)
        await field(t, dist, 0)
        await t.bar("k1", n=2)
        t.cut("clip", "k0", "k1", None)
        await pg.keyboard.press("Escape")
    if t.wants("raw"):
        await pg.evaluate("""()=>{for(const id of CRATE.MX.order){const e=document.querySelector(`[data-mxdb="${id}"]`);if(!e)continue;e.value=0;for(const x of ['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))}}""")
        await top(t)
        await pg.click("#mxfx")
        await sound(t, "raw", "raw", wait=3)
    await t.end()


async def dice(t):
    """The bass of the mix, and two others from the list of what fits it best, each of another song."""
    pg, tr = t.page, PLAN["tracks"]
    await mix(t, "all")
    await t.begin()
    await play(t)
    await solo(t, tr["bass"], tr["drums"], tr["keys"])
    await sound(t, "first", "offers")
    had = [(await slot(t, tr["bass"]))["track"]]
    for name in ("second", "third"):
        await pg.evaluate("k=>document.querySelector(`[data-mxrow=\"${k}\"] [data-trmore]`).click()", tr["bass"])
        await pg.click(f'[data-mxbest="{tr["bass"]}"]')
        await pg.wait_for_selector("[data-mxbestpick]", timeout=60000)
        tracks = await pg.evaluate("CRATE.MX.best.parts.map(p=>p.track)")
        k = next(i for i, x in enumerate(tracks) if x not in had)
        had.append(tracks[k])
        await pg.click(f"[data-mxbestpick] >> nth={k}")
        await t.until(f"(p=>p&&p.track==={tracks[k]}&&p.buf&&!p._loading)(CRATE.MX.slots['{tr['bass']}'])", 90)
        await pg.keyboard.press("Escape")
        await sound(t, name, "offers", wait=2)
    print("    basses of", had)
    await t.end()


async def beat_1(t):
    """A song's drums with clicks: the high one a beat late, and where it belongs."""
    k, bar, n = PLAN["record"]["drums"]
    n = 3
    x, bars = record(k, bar, n, "drums"), song(k)[1]
    beats = [bars[b] + i * (bars[b + 1] - bars[b]) / 4 - bars[bar] for b in range(bar, bar + n) for i in range(4)]

    def clicks(high):
        y = np.zeros(len(x), np.float32)
        for i, s in enumerate(beats):
            t_ = np.arange(int(.05 * T.SR)) / T.SR
            c = np.sin(2 * np.pi * (2600 if i % 4 == high else 1500) * t_) * np.exp(-t_ * 130) * (.5 if i % 4 == high else .22)
            a = int(s * T.SR)
            y[a:a + len(c)] += c[:len(y) - a]
        return y[:, None]
    loud = 10 ** ((-20 - T.loudness(x)) / 20)
    as_recorded(t, {"wrong": x * loud + clicks(1) * .5, "right": x * loud + clicks(0) * .5}, together=True)


async def edit(t):
    """A voice as it was cut, and lower, like a slow tape: slower by as much as it is lower, as the editor does it."""
    from scipy.signal import resample_poly
    con, _ = library_db()
    f = con.execute("SELECT path FROM samples WHERE id=?", (PLAN["samples"]["voice"],)).fetchone()[0]
    x = read(library_db()[1].parent / f, 0, 7)
    y = resample_poly(x, 4, 3, axis=0)      # (five semitones down)
    as_recorded(t, {"original": x, "tape": y[:int(9.3 * T.SR)] * np.minimum(1, np.linspace(9.3, 0, int(9.3 * T.SR)) / 1.2)[:len(y), None] if len(y) >= int(9.3 * T.SR) else y})


async def groove(t):
    """Three bars of the mix, each part with its own feel, then all with that of the drums."""
    await mix(t, "all")
    pg = t.page
    await t.begin()
    await play(t)
    for name, value in (("none", "none"), ("one", PLAN["tracks"]["drums"])):
        await pg.select_option("#mxgroove", value)
        await pg.wait_for_timeout(3500)
        await sound(t, name, "groove", bars=3, wait=2)
    await t.end()


async def explore(t):
    """A slicer's pattern, and an idea for it, alone."""
    k, row = await instrument(t, "slicer")
    pg = t.page
    await t.begin()
    await play(t)
    await solo(t, k)
    await sound(t, "yours", "ideas", bars=3)
    await I.idea(t, k, 0)
    names = await pg.evaluate("k=>[...document.querySelectorAll(`[data-mxx=\"${k}\"] .mxx-name`)].map(e=>e.textContent.trim())", k)
    await pg.click(f'[data-mxx="{k}"] .mxx-name >> nth={names.index("Longer pieces")}')
    await pg.wait_for_timeout(6500)
    await sound(t, "longer", "ideas", bars=3)
    await t.end()


async def sampling(t):
    """What somebody new hears first: a song and its parts; two samples apart, and in one key and tempo."""
    k, bar, n = PLAN["record"]["voice"]
    as_recorded(t, {"song": record(k, bar, n), "voice": record(k, bar, n, "vocals"), "drums": record(k, bar, n, "drums"), "music": record(k, bar, n, "other")})
    if t.wants("apart"):
        a, b = record(*PLAN["record"]["horns"]), record(*PLAN["record"]["drums"])
        m = min(len(a), len(b))
        as_recorded(t, {"apart": sum(x[:m] * 10 ** ((-20 - T.loudness(x[:m])) / 20) for x in (a, b))})
    if t.wants("together"):
        await mix(t, "all")
        await t.begin()
        await play(t)
        await solo(t, PLAN["tracks"]["horns"], PLAN["tracks"]["drums"])
        await sound(t, "together", "together")
        await t.end()


async def instrument(t, kind, snap="all"):
    """The mix with an instrument, its track open: its id and row."""
    await mix(t, snap, kind)
    k = await t.page.evaluate("k=>CRATE.MX.order.find(id=>CRATE.MX.slots[id].stem===k)", {"one-shot": "oneshot", "rack": "rack", "chops": "schop"}.get(kind, "skip"))
    await I.opened(t, k)
    return k, f'[data-mxrow="{k}"]'


async def vocal_chopper(t):
    vc, row = await instrument(t, "chopper", "beat")
    pg = t.page
    await t.begin()
    await play(t)
    if t.wants("clip"):      # the line in the mix, a few words played by hand, a new line
        await t.bar("c0", n=2)
        await t.bar("poster", n=2)
        await t.bar(n=1, lead=.4)
        for k, sec in (("a", .75), ("s", .4), ("w", .8), ("d", .5)):
            await pg.keyboard.down(k)
            await t.wait(sec)
            await pg.keyboard.up(k)
            await t.wait(.08)
        await t.bar("c1", n=2)
        t.cut("clip", "c0", "c1", None)
    if t.wants("inmix"):
        await sound(t, "inmix", "inmix")
    await solo(t, vc)
    if t.wants("tuned", "line"):
        await sound(t, "line", "voice")
        t.cut("tuned", "line0", "line1", "voice")
    if t.wants("sung"):
        await I.opened(t, vc, "pitch")
        await pg.click(".trdock [data-mxtune]")
        await sound(t, "sung", "voice", wait=3)
        await pg.click(".trdock [data-mxtune]")
    if t.wants("phrase"):
        await pg.click(f'[data-vvhear="{vc}:0"]')
        await sound(t, "phrase", "voice", wait=1)
    await t.end()


async def step_slicer(t):
    drums = lambda k, bar: record(k, bar, 4, "drums")      # noqa: E731
    k, row = await instrument(t, "slicer")
    loops = (await slot(t, k))["loops"]
    as_recorded(t, {n: drums(x["track"], x["bar0"]) for n, x in zip(("one", "two", "three"), loops)})
    if not t.wants("sliced", "sparse", "dense", "clip"):
        return
    pg = t.page
    await t.begin()
    await play(t)
    if t.wants("clip"):      # (a step to another song's row, and to a third's)
        await solo(t, k)
        on = await I.cells(t, k)
        first = [c for c in on if c[0] == 0 and c[1] >= 4][:9:4]
        await t.bar("k0", n=2)
        await t.bar(n=1)
        for i, (j, s) in enumerate(first):
            x, y = await t.at(I.CELL(k, j, s))
            await t.move(x, y, .5)
            x, y = await t.at(I.CELL(k, 1 + i % 2, s))
            await t.drag(x, y, .5)
            await t.wait(.7)
        await t.bar("poster", n=1)
        await solo(t)
        await t.bar("k1", n=3)
        t.cut("clip", "k0", "k1", None)
        await T.open_mix(t, PLAN["mixes"]["slicer"], PLAN["snapshots"]["all"])      # (the steps as they were; no new page, the film goes on)
        await I.opened(t, k)
        await play(t)
    await solo(t, k)
    await sound(t, "sliced", "sliced")
    if t.wants("sparse", "dense"):
        await sound(t, "dense", "steps", wait=1)
        await field(t, f'[data-v="{k}:skdens"]', 45)
        await pg.wait_for_timeout(1500)
        await sound(t, "sparse", "steps", wait=3)
    await t.end()


async def sample_chops(t):
    k, row = await instrument(t, "chops")
    pg, x = t.page, (await slot(t, k))["song"]
    as_recorded(t, {"song": record(x["track"], x["bar0"], 4)} if t.wants("song") else {})
    if not t.wants("chops", "mix", "spread", "tape", "clip"):
        return
    await t.begin()
    await play(t)
    if t.wants("mix"):
        await sound(t, "mix", "mix")
    await solo(t, k)
    if t.wants("clip"):
        await away(t)
        await t.bar("k0", n=2)
        await t.bar("poster", n=2)
        await t.bar(n=2, lead=.2)
        await solo(t)
        await t.bar("k1", n=4)
        t.cut("clip", "k0", "k1", None)
        await solo(t, k)
    if t.wants("chops"):
        await sound(t, "chops", "chops")
    if t.wants("spread", "tape"):
        await I.opened(t, k, "pitch")
        await pg.click(f'[data-scpspread="{k}"]')
        await pg.wait_for_timeout(1500)
        await sound(t, "spread", "moved", wait=3)
        await pg.click(f'[data-scpm="{k}:tape"]')
        await pg.wait_for_timeout(1500)
        await sound(t, "tape", "moved", wait=3)
    await t.end()


async def drum_rack(t):
    k, row = await instrument(t, "rack")
    pg = t.page
    await pg.click(f'[data-rkedit="{k}"]')
    await pg.wait_for_selector(I.HIT(k, 0, 0))
    await I.up(t, row)
    await t.begin()
    await play(t)
    await solo(t, k)
    if t.wants("kit_a", "loose"):
        await sound(t, "loose", "beat")
        t.cut("kit_a", "loose0", "loose1", "kits")
    swing, human = (f'[data-v="{k}:rk{x}"]' for x in ("swing", "human"))
    if t.wants("straight", "clip"):
        vel = await pg.evaluate("k=>{const v=CRATE.MX.slots[k].pads.map(p=>p.vel);CRATE.MX.slots[k].pads.forEach(p=>p.vel={});return v}", k)
        await field(t, swing, 0)
        await field(t, human, 0)
        await sound(t, "straight", "beat", wait=3)
        if t.wants("clip"):
            await t.bar("k0", n=1)
            await t.bar(n=2)
            await t.move(*(await t.at(swing)))
            await field(t, swing, 14)
            await t.move(*(await t.at(human)))
            await field(t, human, 35)
            await pg.evaluate("([k,v])=>CRATE.MX.slots[k].pads.forEach((p,i)=>p.vel=v[i]||{})", [k, vel])
            await t.bar("poster", n=2)
            await solo(t)
            await t.bar("k1", n=4)
            t.cut("clip", "k0", "k1", None)
            await solo(t, k)
        await field(t, swing, 14)
        await field(t, human, 35)
        await pg.evaluate("([k,v])=>CRATE.MX.slots[k].pads.forEach((p,i)=>p.vel=v[i]||{})", [k, vel])
    if t.wants("kit_b"):      # (the same hits on a kit of another song)
        n = await pg.evaluate("CRATE.MX.order.length")
        await pg.click("#mxadd")
        await pg.click('#mxaddmodal [data-mxaddpick="rack"]')
        await t.until(f"CRATE.MX.order.length>{n}&&(p=>p&&p.pads&&p.pads.length>3)(CRATE.MX.slots[CRATE.MX.order.at(-1)])", 90)
        b = await pg.evaluate("CRATE.MX.order.at(-1)")
        for _ in range(20):
            if "Cosmic" not in (await slot(t, b)).get("artist", "Cosmic"):
                break
            await pg.click(f'[data-mxroll="{b}"]')
            await pg.wait_for_timeout(2500)
        await pg.evaluate("""([a,b])=>{const M=CRATE.MX,A=M.slots[a],B=M.slots[b],near={rim:['rim','clap','snare'],clap:['clap','rim','snare'],shaker:['shaker','hat','tamb'],cymbal:['cymbal','crash','hat'],kick:['kick'],snare:['snare','clap']};
            B.n=A.n;B.swing=A.swing;B.human=A.human;B.pads.forEach(p=>{p.steps=[];p.vel={}});
            for(const q of A.pads){const p=(near[q.kind]||[q.kind]).map(k=>B.pads.find(x=>x.kind===k&&!x.steps.length)).find(Boolean);if(p){p.steps=q.steps.slice();p.vel={...q.vel}}}}""", [k, b])
        await pg.wait_for_timeout(1500)
        print("    the other kit:", (await slot(t, b)).get("artist"), [(p["kind"], len(p["steps"])) for p in (await slot(t, b))["pads"]])
        await solo(t, b)
        await sound(t, "kit_b", "kits", wait=3)
    await t.end()


async def one_shots(t):
    k, row = await instrument(t, "one-shot")
    await I.up(t, row)
    await t.begin()
    await play(t)
    if t.wants("shot"):
        await sound(t, "shot", "shot")
    if t.wants("without"):
        await t.page.click(f'[data-mxmute="{k}"]')
        await sound(t, "without", "shot", wait=3)
        await t.page.click(f'[data-mxmute="{k}"]')
    if t.wants("clip"):
        await away(t)
        await t.bar("k0", n=3)
        await t.bar("poster", n=3)
        await t.bar("k1", n=4)      # (all four bars of the pattern, with both of its hits)
        t.cut("clip", "k0", "k1", None)
    await t.end()


async def transitions(t):
    """One join, its parts changing close together and one at a time: at the same place, as the app plays it."""
    await t.open()
    env = dict(x.removeprefix("export ").split("=", 1) for x in T.ENV.read_text().splitlines() if x.startswith("export "))
    old, new = PLAN["join"]["songs"]
    got = {}
    for name, who in (("close", None), ("spread", "one")):
        join = dict(a=old, b=new, blend="stems", **{k: PLAN["join"][k] for k in ("out", "into", "bars")}, **({"who": who} if who else {}))
        r = await t.page.evaluate("async b=>{const r=await fetch('api/mixtape/preview',{method:'POST',body:JSON.stringify(b)});return await r.json()}",
                                  dict(a=old, b=new, state=dict(v=1, name="", songs=[old, new], aside=[], joins=[join], semis=PLAN["join"]["semis"], limits=dict(tempo=6, key=2), apart=[], pins={})))
        if r.get("error"):
            raise SystemExit(r["error"])
        a, b = r["over"]
        got[name] = read(T.Path(env["DIGITALCRATE_LIBRARY"]) / r["url"], max(0, a - 3), min(r["secs"], b + 5))
        print("   ", name, r["secs"], r["over"])
    as_recorded(t, got)


FILMS = {"beat-1": (beat_1, {"wrong", "right"}), "edit": (edit, {"original", "tape"}), "groove": (groove, {"none", "one"}), "explore": (explore, {"yours", "longer"}),
         "sampling": (sampling, {"song", "voice", "drums", "music", "apart", "together"}), "transitions": (transitions, {"close", "spread"}), "studio": (studio, {"horns", "voice", "drums", "mix", "a", "b", "c", "clip"}), "song-tracks": (song_tracks, {"whole", "drums", "bass", "vocals", "other"}),
         "snapshots": (snapshots, {"cut", "blend", "clip"}), "sound": (sound_page, {"raw", "placed", "near", "far", "clip"}),
         "dice": (dice, {"first", "second", "third"}), "vocal-chopper": (vocal_chopper, {"sung", "tuned", "phrase", "line", "inmix", "clip"}),
         "step-slicer": (step_slicer, {"one", "two", "three", "sliced", "sparse", "dense", "clip"}), "sample-chops": (sample_chops, {"song", "chops", "mix", "spread", "tape", "clip"}),
         "drum-rack": (drum_rack, {"kit_a", "kit_b", "straight", "loose", "clip"}), "one-shots": (one_shots, {"without", "shot", "clip"})}
