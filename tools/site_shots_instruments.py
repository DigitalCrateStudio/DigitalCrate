"""The website's pictures of the instruments in Studio, their patterns, Variations and Explore (tools/site_shots.py runs them). Each function is one page.
The mixes are named in site/shots.yml: the same mix, with one of its tracks played by an instrument."""
import trailer as T

MIX = {}      # which mix has which instrument, by its name (site/shots.yml, mixes); snap: its snapshots
SNAP = {}


async def start(t, kind, snap="all"):
    """The mix with this instrument, at rest. -> its track's id and row"""
    await t.open()
    await T.open_mix(t, MIX[kind], SNAP[snap])
    await quiet(t)
    k = await t.page.evaluate("k=>CRATE.MX.order.find(id=>CRATE.MX.slots[id].stem===k)", {"one-shot": "oneshot", "rack": "rack", "chops": "schop"}.get(kind, "skip"))
    await opened(t, k)
    return k, f'[data-mxrow="{k}"]'


async def quiet(t):
    """No message lies over the page, and the pointer is out of the way."""
    await t.page.mouse.move(3, 440)
    await t.until("!document.querySelector('#toast')||document.querySelector('#toast').hidden", 40)


async def opened(t, k, mode=None):
    """The track open, from the top of the window; with one of its tabs."""
    pg, row = t.page, f'[data-mxrow="{k}"]'
    if not await pg.locator(f'{row} [data-mxfav="{k}"]:visible').count():      # (the heart: only on the track that is selected)
        await pg.click(f"{row} .trname")
        await pg.wait_for_timeout(700)
    if mode:
        b = pg.locator(f'{row} [data-tredit="{k}:{mode}"]')
        if await b.get_attribute("aria-expanded") != "true":
            await b.click()
        await pg.wait_for_selector(f"{row} .trdock")
        await pg.wait_for_timeout(700)
    await up(t, row)


async def up(t, row):
    """That part of the page brought to the middle of the window."""
    await t.page.evaluate("document.querySelectorAll('main,html').forEach(e=>{e.style.scrollBehavior='auto'})")
    await t.page.locator(row).first.evaluate("e=>e.scrollIntoView({block:e.getBoundingClientRect().height>780?'start':'center'})")
    await t.page.wait_for_timeout(500)


async def stop(t):
    if await t.page.evaluate("CRATE.MX.on"):
        await t.page.click("#shplays button")
        await t.page.wait_for_timeout(500)


async def add(t, kind, ready):
    """A new track of this kind. -> its id and row"""
    pg, n = t.page, await t.page.evaluate("CRATE.MX.order.length")
    await pg.click("#mxadd")
    await pg.click(f'#mxaddmodal [data-mxaddpick="{kind}"]')
    await t.until(f"CRATE.MX.order.length>{n}&&(p=>{ready})(CRATE.MX.slots[CRATE.MX.order.at(-1)])", 90)
    await pg.wait_for_timeout(2500)
    await stop(t)
    k = await pg.evaluate("CRATE.MX.order.at(-1)")
    await quiet(t)
    return k, f'[data-mxrow="{k}"]'


async def number(t, name, k, *vals, more=(), marks):
    """A part of a track's first line, large: from its first to its last of these."""
    x, y, w, h = await t.span(*(f'[data-v="{k}:{v}"]' for v in vals), *more, pad=5)
    await t.still(name, None, marks, at=(x - 12, y, w + 24, h))


async def steps_of(t, k, on):
    """A one-shot's steps: these and no others."""
    for s in await t.page.evaluate("([k,on])=>[...document.querySelectorAll(`[data-mxstep^='${k}:']`)].map((e,s)=>[s,e.classList.contains('on')]).filter(([s,x])=>x!==on.includes(s)).map(x=>x[0])", [k, on]):
        await t.page.click(f'[data-mxstep="{k}:{s}"]')
        await t.page.wait_for_timeout(120)
    await t.page.wait_for_timeout(900)
    await quiet(t)


async def hits(t, k):
    """The steps on which a one-shot plays."""
    return await t.page.evaluate("k=>[...document.querySelectorAll(`[data-mxstep^='${k}:'].on`)].map(e=>+e.dataset.mxstep.split(':')[1])", k)


async def one_shots(t):
    k, row = await start(t, "one-shot")
    pg = t.page
    await t.still("start", row, {"The die": f'[data-mxroll="{k}"]'}, pad=0)
    await pg.click(f"{row} [data-trmore]")
    await pg.click(f"{row} [data-mxfind]")
    await pg.wait_for_timeout(1500)
    await t.still("choose", None, {"Search": "#mxq"}, at=await t.span(row, ".mxfind", pad=2))
    await pg.keyboard.press("Escape")
    await t.still("steps", row, {}, pad=0)
    await opened(t, k, "shape")
    wave = await pg.locator(f"{row} .trdock canvas").first.bounding_box()
    await pg.mouse.move(wave["x"] + wave["width"] * .27, wave["y"] + 40)
    await pg.mouse.down()
    await pg.mouse.move(wave["x"] + wave["width"] * .7, wave["y"] + 40, steps=10)
    await pg.mouse.up()
    await pg.wait_for_timeout(900)
    await quiet(t)
    x, y, w, h = await t.span(f"{row} .trdock", pad=0)
    edge = lambda v: [wave["x"] + wave["width"] * v - 5, wave["y"], 10, wave["height"]]
    await t.still("trim", None, {"Where it starts": edge(.27), "Where it ends": edge(.7)}, at=(x, y, w, h))
    await opened(t, k, "pitch")
    await pg.click("[data-mxprsuggest]")
    await pg.wait_for_timeout(2500)
    await t.still("pitch", f"{row} .trdock", {"Suggested shifts": "[data-mxprsuggest]"}, pad=0)
    await pg.keyboard.press("Escape")
    p, prow = await add(t, "pad", "p&&p.sample&&p.buf")
    for _ in range(25):      # (one that lies still, by the die)
        if await pg.evaluate("([p,a])=>{const s=byPath.get(CRATE.MX.slots[p].sample);return s!=null&&S[s][F.artist]===a}", [p, "Josef Suk"]):
            break
        await pg.click(f'[data-mxroll="{p}"]')
        await pg.wait_for_timeout(1500)
    await stop(t)
    await opened(t, p, "shape")
    await t.still("hold", prow, {"hold": f'{prow} .trdock button:has-text("hold")'}, pad=0)


HIT = lambda k, j, s: f'[data-rkstep="{k}:{j}:{s}"]'


async def drum_rack(t):
    pg = t.page
    if t.wants("start", "grid"):
        await start(t, "rack")
        k, row = await add(t, "rack", "p&&p.pads&&p.pads.length>3")
        await opened(t, k)
        await up(t, row)
        await t.still("start", row, {"Edit": f'[data-rkedit="{k}"]'}, pad=0)
        await pg.click(f'[data-rkedit="{k}"]')
        await pg.wait_for_selector(HIT(k, 0, 0))
        for j, at in ((0, (0, 8, 16, 24)), (1, (4, 12, 20, 28))):
            for s in at:
                if await pg.locator(HIT(k, j, s)).count():
                    await pg.click(HIT(k, j, s))
                    await pg.wait_for_timeout(200)
        await quiet(t)
        box = f'[data-rkbox="{k}"]'
        await up(t, box)
        await t.still("grid", box, {"The first kick": HIT(k, 0, 0), "Generate": f'[data-rkstarter="{k}"]'}, pad=0)
    k, row = await start(t, "rack")
    await pg.click(f'[data-rkedit="{k}"]')
    await pg.wait_for_selector(HIT(k, 0, 0))
    box = f'[data-rkbox="{k}"]'
    await up(t, box)
    pads = await t.span(f'[data-rkplay="{k}:0"]', f'[data-rkrm="{k}:4"]', pad=6)
    await t.still("soft", None, {}, at=pads)      # (no room between the pads for a number)
    await t.still("swap", None, {}, at=(pads[0], pads[1], 620, pads[3]))
    await number(t, "swing", k, "rkswing", "rkhuman", "rkdens", more=(f'[data-rkstarter="{k}"]',), marks={"swing": f'[data-v="{k}:rkswing"]', "humanize": f'[data-v="{k}:rkhuman"]'})
    if t.wants("beats"):
        name = f'[data-rkbname="{k}"]'
        if not await pg.locator(name).is_visible():
            await pg.click(f"{box} summary:has-text('Beats')")
        await pg.wait_for_timeout(500)
        for beat in ("Slow two-step", "With the crash"):
            if not await pg.locator(f'[data-rkbrow="{beat}"]').count():
                await pg.fill(name, beat)
                await pg.click(f'[data-rkbsave="{k}"]')
                await pg.wait_for_selector(f'[data-rkbrow="{beat}"]')
                await pg.wait_for_timeout(500)
        await quiet(t)
        await up(t, box)
        await t.still("beats", None, {"Its name": name, "save beat": f'[data-rkbsave="{k}"]'}, at=await t.span(f"{box} summary:has-text('Beats')", '[data-rkbrow="Slow two-step"]', '[data-rkbrow="With the crash"]', name, pad=8))


async def cells(t, k):
    """A slicer's steps that play: [[layer, step]], one after the other."""
    return await t.page.evaluate("k=>[...document.querySelectorAll(`[data-skcell^='${k}:']`)].filter(e=>e.classList.contains('on')).map(e=>e.dataset.skcell.split(':').slice(1).map(Number)).sort((a,b)=>a[1]-b[1])", k)


CELL = lambda k, j, s: f'[data-skcell="{k}:{j}:{s}"]'


async def drag(t, a, b):
    """From the middle of one thing to that of another."""
    p, q = [await t.page.locator(s).first.bounding_box() for s in (a, b)]
    await t.page.mouse.move(p["x"] + p["width"] / 2, p["y"] + p["height"] / 2)
    await t.page.mouse.down()
    await t.page.mouse.move(q["x"] + q["width"] / 2, q["y"] + q["height"] / 2, steps=12)
    await t.page.mouse.up()
    await t.page.wait_for_timeout(1200)
    await quiet(t)


async def step_slicer(t):
    k, row = await start(t, "slicer")
    pg = t.page
    await t.still("start", row, {}, pad=0)
    await t.still("die", None, {"The die of a row": f'[data-skdie="{k}:1"]', "The die of the track": f'[data-mxroll="{k}"]'}, at=await t.span(row, pad=0, right=640))
    await number(t, "generate", k, "skdens", "skrun1", "vcacc", more=(f'[data-skrand="{k}"]',),
                 marks={"density": f'[data-v="{k}:skdens"]', "run": f'[data-v="{k}:skrun1"]', "Generate": f'[data-skrand="{k}"]'})
    if t.wants("vary"):
        j, s = (await cells(t, k))[-2]
        await opened(t, k, "vary")
        await pg.click(CELL(k, j, s))
        await pg.wait_for_timeout(700)
        for fx, v in (("repeat", 6), ("stutter", 4)):
            for _ in range(v):
                await pg.press(f'[data-v="{k}:skvc_{fx}"]', "ArrowUp")
            await pg.wait_for_timeout(400)
        await quiet(t)
        await t.still("vary", row, {"The step": CELL(k, j, s), "Its effects": f'[data-v="{k}:skvc_repeat"]', "Fill": f'[data-v="{k}:skfill"]'}, pad=0)
        await pg.keyboard.press("Escape")
    if t.wants("steps"):
        k, row = await start(t, "slicer")
        on = await cells(t, k)
        j, s = next(c for c in on if c[0] == 0 and c[1] >= 16)
        await drag(t, CELL(k, j, s), CELL(k, 2, s))
        await t.still("steps", None, {"The step, on another row": CELL(k, 2, s)}, at=await t.span(f"{row} .trname", f"{row} [data-mxshut]", f'[data-skwave="{k}:2"]', pad=16))


async def sample_chops(t):
    k, row = await start(t, "chops")
    pg = t.page
    await pg.wait_for_selector("[data-scwbox]")
    await pg.wait_for_timeout(2000)
    await up(t, row)
    await t.still("start", None, {"The die": f'[data-mxroll="{k}"]'}, at=await t.span(f"{row} .trname", f"{row} [data-mxshut]", "[data-scwbox]", '[data-scpad="0"]', pad=8))
    await t.still("pads", None, {"The 1 key": '.scpads [data-scpad="0"]', "The Q key": '.scpads [data-scpad="4"]'}, at=await t.span(".scpads", "[data-scwbox]", pad=6, right=760))
    await t.still("lane", None, {"A note": "[data-sclane] .scnt >> nth=1", "Record": f'[data-screc="{k}"]'}, at=await t.span(f"{row} .trname", f"{row} [data-mxshut]", "[data-sclane]", pad=8))
    if t.wants("cuts"):
        await pg.click('.scpads [data-scpad="6"]')
        await pg.wait_for_timeout(500)
        await pg.click("[data-sczchop]")
        await pg.wait_for_timeout(1200)
        await stop(t)
        await t.still("cuts", None, {"Its start": '[data-scwbox] [data-scst="6"] >> nth=1', "Zoom to chop": "[data-sczchop]"}, at=await t.span(".scpads", "[data-scwbox]", "[data-scnums]", "[data-sczall]", pad=6))
        await pg.click("[data-sczall]")
    if t.wants("pitch"):
        await pg.click('.scpads [data-scpad="0"]')      # (one whose notes are clear: steps with a ring)
        await stop(t)
        await opened(t, k, "pitch")
        dock = f"{row} .trdock"
        await up(t, dock)
        await t.still("pitch", None, {"Spread over the key": f'{dock} button:has-text("Spread over the key")', "A ringed step": f"{dock} [data-scpst] .in >> nth=-1"}, at=await t.span(f"{dock} [data-scpall]", f"{dock} [data-scpkey]", f"{dock} .trdev >> nth=0", pad=10))


async def idea(t, k, n):
    """Explore open, and that many names clicked: 0, yours."""
    pg = t.page
    if not await pg.locator(f'[data-mxx="{k}"]').count():
        await pg.click(f'[data-xopen="{k}"]')
        await pg.wait_for_selector(f'[data-mxx="{k}"] .mxx-name >> nth=1', timeout=60000)
    if n:
        await pg.click(f'[data-mxx="{k}"] .mxx-name >> nth={n}')
    await pg.wait_for_timeout(1200)
    await up(t, f'[data-mxrow="{k}"]')


async def explore(t):
    k, row = await start(t, "slicer")
    pg, x = t.page, f'[data-mxx="{k}"]'
    await pg.click("#mxplay")
    await idea(t, k, 0)
    await t.still("open", row, {"Explore": f'[data-xopen="{k}"]', "Yours": f"{x} .mxx-name >> nth=0"}, pad=0)
    await idea(t, k, 1)
    await pg.wait_for_timeout(6500)      # (it comes in on the next bar line, with its loop)
    await quiet(t)
    await t.still("listen", x, {"An idea": f"{x} .mxx-name >> nth=1", "What is new or gone": f"{x} .mxx-grid"}, pad=2)
    at = await pg.evaluate("x=>{const r=[...document.querySelectorAll(x+' .mxx-row')][0],c=[...r.querySelectorAll('[data-xs]')].slice(4,5)[0];return c&&c.dataset.xs}", x)
    pin = f'{x} [data-xs="{at}"]'
    await pg.click(pin)
    await pg.wait_for_timeout(1500)
    await quiet(t)
    await t.still("pin", x, {"The pin": pin, "Which bars may change": f"{x} [data-x=bar]"}, pad=2)
    await t.still("keep", x, {"More ideas": f"{x} [data-x=more]", "Keep this": f"{x} .mxx-keep"}, pad=2)
    await pg.keyboard.press("Escape")


async def patterns(t):
    k, row = await start(t, "one-shot")
    pg = t.page
    await pg.evaluate("k=>{CRATE.MX.slots[k].pr=null}", k)      # (without its pitch areas: only steps)
    await steps_of(t, k, [14, 30, 58])
    await t.still("steps", row, {}, pad=0)
    for _ in range(12):      # (one with loud and soft hits in each bar)
        await pg.click(f'[data-osgen="{k}"]')
        await pg.wait_for_timeout(700)
        on = await hits(t, k)
        vel = await pg.evaluate("k=>CRATE.MX.slots[k].vel||{}", k)
        loud, soft = [s for s in on if vel.get(str(s), 1) > .95], [s for s in on if vel.get(str(s), 1) < .75]
        if 9 <= len(on) <= 16 and len({s // 16 for s in on}) == 4 and len(loud) > 2 and len(soft) > 2:
            break
    await quiet(t)
    await t.still("generate", row, {"Generate": f'[data-osgen="{k}"]'}, pad=0)
    await number(t, "density", k, "osdens", "osrun1", "osacc", more=(f'[data-osgen="{k}"]',), marks={"density": f'[data-v="{k}:osdens"]'})
    await number(t, "run", k, "osdens", "osrun1", "osacc", more=(f'[data-osgen="{k}"]',), marks={"The smallest": f'[data-v="{k}:osrun0"]', "The largest": f'[data-v="{k}:osrun1"]'})
    apart = next(((a, b) for a in loud for b in soft if abs(a - b) > 3), (loud[0], soft[-1]))
    await t.still("accent", row, {"Loud": f'[data-mxstep="{k}:{apart[0]}"]', "Soft": f'[data-mxstep="{k}:{apart[1]}"]', "Accent": f'[data-v="{k}:osacc"]'}, pad=0)
    if t.wants("select"):
        a, b = [await pg.locator(f'[data-mxstep="{k}:{s}"]').bounding_box() for s in (32, 47)]
        await pg.mouse.move(a["x"] + 8, a["y"] + 8)
        await pg.mouse.down()
        await pg.mouse.move(b["x"] + 8, b["y"] + 8, steps=12)
        await pg.mouse.up()
        await pg.wait_for_timeout(500)
        await quiet(t)
        await t.still("select", row, {}, pad=0)


async def variations(t):
    k, row = await start(t, "slicer")
    pg, dock = t.page, f"{row} .trdock"
    on = await cells(t, k)
    await opened(t, k, "vary")
    await t.still("open", row, {"Variations": f'[data-tredit="{k}:vary"]'}, pad=0)
    for i, (j, s) in enumerate(on[-3:-1]):
        await pg.click(CELL(k, j, s), modifiers=["Shift"] if i else [])
        await pg.wait_for_timeout(400)
    a, b = CELL(k, *on[-3]), CELL(k, *on[-2])
    card = f'[data-v="{k}:skvw"]'
    await quiet(t)
    await t.still("hits", row, {"A step": a, "Their card": f'[data-skvtgt="{k}"]'}, pad=0)
    await pg.select_option(f'[data-skvab="{k}"]', label="Loop 4 of 4")
    await pg.wait_for_timeout(700)
    await quiet(t)
    first = await t.span(f'[data-skvtgt="{k}"]', f'[data-v="{k}:skvn"]', card, pad=16)
    await t.still("when", None, {"Plays on": f'[data-skvab="{k}"]', "Chance": card}, at=first)
    for fx, v in (("repeat", 4), ("reverse", 4)):
        for _ in range(v):
            await pg.press(f'[data-v="{k}:skvc_{fx}"]', "ArrowUp")
        await pg.wait_for_timeout(400)
    await quiet(t)
    await t.still("effects", None, {"Repeat": f'[data-v="{k}:skvc_repeat"]', "Reverse": f'[data-v="{k}:skvc_reverse"]'}, at=first)
    for _ in range(3):
        await pg.press(f'[data-v="{k}:skvary"]', "ArrowDown")
    await pg.wait_for_timeout(700)
    await quiet(t)
    move = f'{dock} [data-dev=move]'
    await t.still("movement", move, {"Change chops": f'[data-v="{k}:skvary"]'}, pad=6)
    await t.still("loops", dock, {"Loops": f"{dock} >> text=/^loops$/i", "The die": f'[data-skvdie="{k}"]'}, pad=0)


PAGES = {"one-shots": one_shots, "drum-rack": drum_rack, "step-slicer": step_slicer, "sample-chops": sample_chops, "explore": explore, "patterns": patterns, "variations": variations}
