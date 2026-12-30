"""The website's pictures of Mixtape (tools/site_shots.py runs them). Each function is one page. They show the Mixtape that is named in site/shots.yml."""
import site_shots_instruments as I

NAME = {}      # tape: the saved Mixtape that is shown (site/shots.yml)
PANE, SIDE, LINE = ".mt-pane", ".mt-side", ".mt-line2"


async def place(t):
    await t.open()
    await t.place("mixtape")
    await t.page.wait_for_selector(".mt-side")
    await t.page.wait_for_timeout(1500)


async def tape(t, join=0, name=None):
    """The Mixtape open, one of its transitions beside the list."""
    pg = t.page
    await place(t)
    await pg.click("[data-mt=menu]")
    await pg.click(f".sh-menu >> text={name or NAME['tape']}")
    await t.until(f"document.querySelectorAll('.mt-side .mt-edit').length>{0 if name else 4}", 60)
    await pg.wait_for_timeout(3000)
    if join:
        await pg.click(f"[data-mt=edit] >> nth={join}")
    await pg.wait_for_timeout(4000)
    await I.quiet(t)


async def rows(t, a, b, *more, pad=6):
    """The place of the songs a to b in the list."""
    return await t.span(f".mt-song >> nth={a}", f".mt-song >> nth={b}", *more, pad=pad)


async def shorter(t, sel, h):
    """A long list as it is in a lower window."""
    await t.page.locator(sel).first.evaluate("(e,h)=>{e.style.height=e.style.maxHeight=h+'px';e.style.minHeight=0}", h)
    await t.page.wait_for_timeout(400)


async def drag(t, sel, dx, dy=0, up=True):
    b = await t.page.locator(sel).first.bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + min(b["height"] / 2, 9)
    await t.page.mouse.move(x, y)
    await t.page.mouse.down()
    await t.page.mouse.move(x + dx, y + dy, steps=14)
    if up:
        await t.page.mouse.up()
        await t.page.wait_for_timeout(2500)
        await I.quiet(t)


async def mixtape(t):
    pg = t.page
    if t.wants("add"):
        await place(t)
        await pg.click("[data-mt=add] >> nth=0")
        await pg.wait_for_selector(".mt-add .mt-pick, .mt-add [role=option]")
        for song in ("Hope is a Dangerous Thing", "Aluminium Cedar", "Melting Angles"):
            await pg.click(f'.mt-add [role=option]:has-text("{song}")')
        await shorter(t, ".mt-add", 470)
        await I.quiet(t)
        await t.still("add", ".mt-add", {"Search": "#mtq", "Add": "[data-mt=put]"}, pad=0)
    await tape(t)
    await t.still("order", None, {"Suggest an order": "[data-mt=suggest]", "Other orders": "[data-mt=orders]"}, at=await rows(t, 0, 5, "[data-mt=add]", "[data-mt=weave]"))
    await t.still("listen", None, {"Hear the transition": "[data-mt=play] >> nth=2"}, at=await rows(t, 1, 3, pad=1))
    await t.still("edit", None, {"The bar": ".mt-pic .mt-hmove", "Its end": ".mt-pic .mt-hend", "The bass line": ".mt-pic .mt-hswap"}, at=await t.span(".mt-pic", pad=6))
    await t.still("kinds", None, {"The suggested one": ".mt-kinds .sh-on", "Another take": "[data-mt=taken]"}, at=await t.span(PANE + " .mt-hd", PANE + " .mt-pic", ".mt-kinds", pad=6))
    await pg.click("[data-mt=vline]")
    await line_there(t)
    await t.still("timeline", None, {"Timeline": "[data-mt=vline]", "Play all": "[data-mt=all]"}, at=await t.span(".mt-top", LINE, pad=0))


async def orders(t):
    pg = t.page
    await tape(t)
    await t.still("suggest", None, {"Suggest an order": "[data-mt=suggest]"}, at=await rows(t, 0, 2, "[data-mt=add]", "[data-mt=weave]"))
    await t.still("words", None, {"A word": ".mt-side .mt-line >> nth=2"}, at=await rows(t, 0, 5))
    await pg.click("[data-mt=facts][data-song] >> nth=5")
    await pg.wait_for_selector(".sh-menu:visible")
    await pg.wait_for_timeout(500)
    await pg.evaluate("document.querySelector('.mt-pane').style.visibility='hidden';[...document.querySelectorAll('.mt-song')].slice(0,4).concat([...document.querySelectorAll('.mt-line')].slice(0,4).map(e=>e.parentElement)).forEach(e=>e.style.visibility='hidden')")
    x, y, w, h = await t.span(".mt-song >> nth=5", ".sh-menu >> text=Keep it first", ".sh-menu >> text=Keep it here", ".sh-menu:visible >> text=In the order", pad=8, right=868)
    await t.still("pin", None, {"The dots": "[data-mt=facts][data-song] >> nth=5", "Keep it last": ".sh-menu >> text=Keep it last"}, at=(x, y, w, h))
    await pg.evaluate("document.querySelectorAll('.mt-pane,.mt-side *').forEach(e=>e.style.visibility='')")
    await pg.keyboard.press("Escape")
    await pg.click("[data-mt=orders]")
    await t.until("document.querySelectorAll('.mt-ord').length>3", 90)
    await pg.wait_for_timeout(2500)
    await I.quiet(t)
    await t.still("others", None, {"Its fit": ".mt-ord >> nth=1 >> .mt-ofit", "Hear its weakest": ".mt-ord >> nth=1 >> .mt-ohear"}, at=await t.span(".mt-ords .mt-ah", ".mt-ord >> nth=3", pad=0))
    await pg.click(".mt-ords [data-mt=orders]")
    await pg.wait_for_timeout(500)
    if t.wants("drag"):
        await pg.locator(".mt-song >> nth=4").hover()
        await drag(t, ".mt-song >> nth=4 >> .mt-grip", 12, -118, up=False)
        await pg.wait_for_timeout(700)
        await t.still("drag", None, {}, at=await rows(t, 0, 5))
        await pg.keyboard.press("Escape")
        await pg.mouse.up()


async def transitions(t):
    await tape(t)
    names = f"{PANE} .mt-pic"
    x, y, w, h = await t.span(names, pad=0)
    whole = (x - 8, y - 32, w + 16, h + 66)      # (the picture, with the name of each song)
    await t.still("open", None, {"The old song": f'{PANE} b:text-is("Hope is a Dangerous Thing"):visible', "The new song": f'{PANE} b:text-is("Melting Angles"):visible'}, at=whole)
    await t.still("length", None, {"One end": ".mt-pic .mt-hstart", "The other end": ".mt-pic .mt-hend"}, at=whole)
    await t.still("bass", None, {"Where the bass changes": ".mt-pic .mt-hswap"}, at=whole)
    await t.still("kinds", None, {"The kinds": ".mt-kinds", "Another take": "[data-mt=taken]"}, at=await t.span(PANE + " .mt-hd", PANE + " .mt-pic", ".mt-kinds", pad=6))
    await t.still("controls", ".mt-deck", {"Record": "[data-mt=rec]", "The crossfader": ".mt-deck [data-dk=x]"}, pad=0)
    if t.wants("move"):
        await drag(t, ".mt-pic .mt-hmove", -70)
        await t.still("move", None, {"The bar": ".mt-pic .mt-hmove"}, at=whole)
    if t.wants("apart"):
        await tape(t, name=NAME["apart"])
        await t.page.click("[data-mt=blend][data-b=one]")
        await t.page.wait_for_timeout(5000)
        await I.quiet(t)
        await t.still("apart", None, {"One part at a time": "[data-mt=blend][data-b=one]", "The bar of each part": await parts(t), "A line to drag": ".mt-pic [data-h=drums], .mt-pic .mt-hdrums"},
                      at=await t.span(PANE + " .mt-hd", PANE + " .mt-pic", pad=6))


async def weave(t):
    pg, box = t.page, "dialog[open] .mt-din"
    if t.wants("who"):
        await tape(t, join=1)
        await t.still("who", None, {"Whose part it is": await parts(t), "Other ways": "[data-mt=taken]"}, at=await t.span(PANE + " .mt-hd", PANE + " .mt-pic", pad=6))
    await place(t)
    await pg.click("[data-mt=menu]")
    await pg.click(".sh-menu >> text=New Mixtape")
    await pg.wait_for_timeout(1500)
    await pg.click("[data-mt=weave]")
    await pg.wait_for_selector(box)
    await pg.wait_for_timeout(1200)
    if await pg.locator("[data-mt=anybpm]").is_visible():      # (songs of every tempo, to begin with)
        await pg.click("[data-mt=anybpm]")
        await pg.wait_for_timeout(1000)
    if await pg.locator("[data-mt=wnone]").is_visible():
        await pg.click("[data-mt=wnone]")
    for song in ("Hope is a Dangerous Thing", "Melting Angles", "Kick Back"):
        o = pg.locator(f'{box} [role=option]:has-text("{song}")')
        if "mt-sel" not in (await o.get_attribute("class")):
            await o.click()
    await pg.locator(box + " .mt-al").evaluate("e=>e.scrollTop=0")
    await I.quiet(t)
    await t.still("choose", None, {"A ticked song": f'{box} [role=option]:has-text("Hope is a Dangerous Thing") .mt-tick'}, at=await t.span(box, pad=0))
    if t.wants("tempo"):
        await pg.evaluate("v=>{const e=document.getElementById('mtbpm');e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))}", 84)
        await pg.wait_for_timeout(1500)
        await I.quiet(t)
        await t.still("tempo", None, {"BPM": "#mtbpm", "How far": "#mtfar"}, at=await t.span(box + " .mt-ah", box + " [role=option] >> nth=4", pad=0))
    if t.wants("play"):
        await pg.click("[data-mt=wgo]")
        await t.until("document.querySelectorAll('.mt-side .mt-edit').length>1&&!document.querySelector('dialog[open] .mt-din')", 240)
        await pg.wait_for_timeout(12000)
        await I.quiet(t)
        await t.still("play", None, {"Play all": "[data-mt=all]"}, at=await t.span(".mt-top", PANE, pad=0))


async def parts(t):
    """The four buttons together."""
    x, y, w, h = await t.span("[data-mt=part] >> nth=0", "[data-mt=part] >> nth=3", pad=0)
    return [x, y, w, h]


async def line_there(t):
    await t.until("SHELL.mixtape.line.data&&SHELL.mixtape.line.data.joins.length>1", 60)
    await t.page.wait_for_timeout(3000)
    await I.quiet(t)


async def timeline(t):
    pg, pic = t.page, ".mt-lpic"
    await tape(t)
    await pg.click("[data-mt=vline]")
    await line_there(t)
    await t.still("open", None, {"Timeline": "[data-mt=vline]"}, at=await t.span(".mt-top", LINE, pad=0))
    b = await pg.locator(pic).bounding_box()
    at = await pg.evaluate("(()=>{const l=SHELL.mixtape.line,s=l.data.songs[2];return l.spot(s.from+45)})()")
    await t.still("change", None, {"The bar": f"{pic} .mt-lh-move", "An end": list(await bar_end(t))}, at=(b["x"], b["y"], 760, b["height"] - 4))
    if t.wants("click"):
        await pg.mouse.click(b["x"] + at, b["y"] + 150)
        await pg.wait_for_timeout(3500)
        await pg.mouse.move(3, 440)
        if await pg.evaluate("!!(SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play')"):
            await pg.click("[data-l=play]")
        await pg.wait_for_timeout(700)
        now = await pg.locator(f"{pic} .mt-now").bounding_box()
        await t.still("click", None, {"The line": [now["x"] - 4, now["y"] + 40, 10, 260]}, at=(max(b["x"], now["x"] - 420), b["y"] - 98, 860, b["height"] + 92))
    if t.wants("loop"):
        await ruler(t, b, at + 10, at + 130)
        await t.still("loop", None, {}, at=(max(b["x"], b["x"] + at - 420), b["y"] - 98, 860, b["height"] + 92))
        await pg.keyboard.press("Escape")
    if t.wants("zoom"):
        for _ in range(5):
            await pg.click("[data-l=in]")
            await pg.wait_for_timeout(300)
        await pg.wait_for_timeout(2500)
        await t.still("zoom", None, {"Whole mix": "[data-l=fit]"}, at=await t.span(".mt-lbar", pic, pad=0))


async def bar_end(t):
    b = await t.page.locator(".mt-lpic .mt-lh-move").bounding_box()
    return b["x"] + b["width"] - 3, b["y"] - 2, 8, b["height"] + 4


async def ruler(t, b, a, z):
    """Along the ruler, from one place to another."""
    m = t.page.mouse
    await m.move(b["x"] + a, b["y"] + 12)
    await m.down()
    await m.move(b["x"] + z, b["y"] + 12, steps=12)
    await m.up()
    await t.page.wait_for_timeout(1500)
    await m.move(3, 440)


async def mixtape_live(t):
    pg = t.page
    await tape(t)
    await pg.click("[data-mt=als]")
    await pg.wait_for_selector('button:has-text("Write the Live set")')
    await pg.wait_for_timeout(2500)
    # (the folder as it is where nothing else was set: not the one these pictures are made in)
    await pg.evaluate("""()=>{const d=document.querySelector('dialog[open]'),w=document.createTreeWalker(d,4);while(w.nextNode()){const n=w.currentNode;if(/Mixtapes/.test(n.data))n.data=n.data.replace(/\\/\\S.*Mixtapes/,'Music/Ableton/User Library/Samples/DigitalCrate/Mixtapes')}}""")
    await t.still("ask", None, {"The size": "dialog[open] >> text=/^About/", "Write the Live set": 'button:has-text("Write the Live set")'}, at=await t.span("dialog[open]", pad=0))


PAGES = {"mixtape": mixtape, "orders": orders, "transitions": transitions, "weave": weave, "timeline": timeline, "mixtape-live": mixtape_live}
