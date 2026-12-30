"""The website's pictures of the Library, an open sample and the sketch (tools/site_shots.py runs them). Each function is one page: it leaves
the pictures that page asks for. The samples are named in site/shots.yml."""
import trailer as T

ID = {}      # what a page needs: the sample's number in the library (site/shots.yml, samples)


async def library(t, kind=None):
    """The Library's list, all of it or one kind."""
    await t.open()
    await t.place("library")
    await t.page.wait_for_timeout(900)
    if kind:
        await t.page.click(f'#shlist .sh-cats button:has-text("{kind}")')
        await t.page.wait_for_timeout(700)


async def sample(t, what, tool=None):
    """One sample open, with one of its tools."""
    await library(t)
    await t.page.evaluate("id=>SHELL.open(BYID.get(id),'list')", ID[what])
    await t.page.wait_for_selector(".sh-sv .sh-toolrow")
    await t.until("document.querySelectorAll('.sh-prow').length>2", 60)
    if tool:
        await t.page.click(f"#{tool}")
        await t.page.wait_for_timeout(2500)
    await t.page.wait_for_timeout(700)


async def quiet(t):
    """Nothing plays, and the pointer is out of the way."""
    await t.page.evaluate("stopAll&&stopAll()")
    await t.page.mouse.move(3, 440)
    await t.page.wait_for_timeout(400)


async def box(t, *sels):
    """What a mark goes around, where it is more than one element."""
    x, y, w, h = await t.span(*sels, pad=0)
    return [x, y, w, h]


async def rows(t, n, *more, first=0):
    """The place of n rows of the list, and of what else is named."""
    return await t.span(f"#list .sh-row >> nth={first}", f"#list .sh-row >> nth={first + n - 1}", *more, pad=6)


async def browse(t):
    pg, one = t.page, "#list .sh-row >> nth=1"
    await library(t, "Vocals")
    await t.still("kinds", None, {"The kinds": await box(t, "#cats"), "Kept": "#tabF"}, at=await rows(t, 4, "#shlist"))
    await pg.locator(one).hover()
    await pg.wait_for_timeout(300)
    x, y, w, h = await rows(t, 4)
    await t.still("keep", None, {"Keep": f"{one} >> [data-fav]", "Hide": f"{one} >> [data-nope]"}, at=(T.PW - 900, y, 900, h))
    await pg.click(f"{one} >> .meta")
    await pg.wait_for_selector(".sh-sv .sh-toolrow")
    await pg.wait_for_timeout(1500)
    await t.still("play", None, {"It plays": "#list .sh-row.sel"}, at=await t.span("#shback", "#list .sh-row >> nth=5", pad=6))
    await quiet(t)
    await t.still("open", ".sh-sv .sh-one", {"Its tools": ".sh-toolrow .sh-tabs", "Into the sketch": ".sh-act button:visible"}, pad=8)
    await library(t)
    await pg.click("#shlist [data-sh=filters]")
    await pg.wait_for_timeout(500)
    for group in ("key", "tempo"):
        await pg.click(f"[data-shg={group}] .sh-gh")
        await pg.wait_for_timeout(300)
    await pg.locator('#wheel [data-c="8A"]').first.dispatch_event("click")
    await pg.evaluate("for(const [id,v] of [['bmin',80],['bmax',96]]){$(id).value=v;$(id).dispatchEvent(new Event('input',{bubbles:true}));$(id).dispatchEvent(new Event('change',{bubbles:true}))}")
    await pg.wait_for_timeout(700)
    await t.still("filters", None, {"Filters": "#shlist [data-sh=filters]", "What is set": await box(t, "#shchips > * >> nth=0", "#shchips > * >> nth=1")},
                  at=await t.span("#shlist", "#shrail [data-shg=tempo]", pad=6))
    await library(t)
    await pg.click("#shlist .sh-sort .sh-pick:visible")
    await pg.wait_for_selector(".sh-menu")
    await pg.wait_for_timeout(300)
    menu = await pg.locator(".sh-menu").bounding_box()
    await t.still("sort", None, {"Sort": "#shlist .sh-sort .sh-pick:visible"}, at=await t.span("#shsearch", '.sh-menu >> text="Best quality"', right=menu["x"] + menu["width"], pad=7))


async def search(t):
    pg = t.page
    await library(t)
    await pg.click("#search")
    await pg.wait_for_selector("#shways:visible")
    await t.still("ways", None, {"The four ways": await box(t, "#shways .sh-line >> nth=0 >> button >> nth=0", "#mybtn")}, at=await t.span("#shsearch", "#shways", pad=12))
    await pg.fill("#search", "someone")
    await pg.wait_for_timeout(900)
    await pg.evaluate("document.activeElement.blur()")
    await pg.wait_for_timeout(500)
    await t.still("words", None, {"A word": "#search"}, at=await t.span("#shlist", "#list .sh-row >> nth=0", "#list .sh-row >> nth=-1", pad=6))
    await library(t)
    await pg.click("#search")
    await pg.click("#sndbtn")
    await pg.fill("#search", "slow, sad strings")
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(25000)     # (the first search by sound waits for the listening model)
    await pg.evaluate("document.activeElement.blur()")
    await pg.wait_for_timeout(400)
    await t.still("sound", None, {"The description": "#search"}, at=await rows(t, 5, "#shsearch"))
    await library(t)
    for name, button in (("feels", "refbtn"), ("fits", "mybtn")):
        await pg.click("#search")
        await pg.click(f"#{button}")
        await pg.wait_for_timeout(700)
        await t.still(name, None, {}, at=await t.span("#shsearch", "#shways", pad=12))
        await pg.keyboard.press("Escape")


async def the_map(t):
    pg = t.page
    await library(t)
    await pg.click("#shlist [data-sh=view]")
    await pg.wait_for_selector(".sh-menu")
    await pg.click('.sh-menu >> text="Map"')
    await pg.wait_for_selector("#galc")
    await pg.wait_for_timeout(2500)
    whole = await t.span("#gal", ".sh-mapside", pad=6)
    await t.still("all", None, {}, at=whole)
    at = await pg.evaluate("""id=>{const c=$('galc'),r=c.getBoundingClientRect(),p=CRATE.galNow().pts.find(p=>p[0]===BYID.get(id)),k=Math.min(r.width,r.height)-48;
        return [r.left+(p[1]-.5)*k+r.width/2,r.top+(p[2]-.5)*k+r.height/2]}""", ID["voice"])     # (the whole map, nothing zoomed)
    await pg.mouse.move(*at)
    await pg.wait_for_timeout(900)
    await t.still("hover", None, {}, at=whole)
    for _ in range(7):
        await pg.mouse.wheel(0, -240)
        await pg.wait_for_timeout(120)
    g = await pg.locator("#galc").bounding_box()     # (and into the middle)
    await pg.mouse.down()
    at = (g["x"] + g["width"] * .4, g["y"] + g["height"] * .35)
    await pg.mouse.move(*at, steps=10)
    await pg.mouse.up()
    await pg.mouse.move(at[0] + 1, at[1])
    await pg.wait_for_timeout(900)
    await t.still("closer", None, {}, at=whole)
    await pg.mouse.click(*at)
    await pg.wait_for_selector(".sh-sv .sh-toolrow")
    await pg.wait_for_timeout(1200)
    await quiet(t)
    await t.still("open", None, {}, at=(0, whole[1], T.PW, 560))


async def partners(t):
    pg = t.page
    await sample(t, "partner")
    await quiet(t)
    await t.still("open", None, {"Goes well with": ".sh-gh2 >> b"}, at=await t.span(".sh-sv .sh-hdr", ".sh-prow >> nth=3", pad=8))
    await t.still("kinds", None, {"The kinds": ".sh-gh2 .sh-well"}, at=await t.span(".sh-gh2", ".sh-prow >> nth=3", pad=8))
    await pg.click(".sh-prow >> nth=1 >> .meta")
    await pg.wait_for_timeout(1800)
    await pg.hover(".sh-prow >> nth=1 >> .meta")
    await t.still("pair", None, {"The partner": ".sh-lane"}, at=await t.span(".sh-hear", ".sh-prow >> nth=2", pad=8))
    await quiet(t)
    await t.still("keep", None, {"Add both to sketch": "[data-sh=addboth]", "Save the pair": "[data-shpair=save]"}, at=await t.span(".sh-lane", ".sh-act", pad=10))


async def dial(t, **values):
    """Fields set as by hand."""
    for k, v in values.items():
        await t.page.evaluate("([id,v])=>{const e=$(id);e.value=v;for(const x of ['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))}", [k, v])


async def edit(t):
    pg = t.page
    await sample(t, "voice", "edopen")
    await t.until("$('editor')&&!$('editor').hidden", 30)
    await t.still("open", None, {"Edit": "#edopen"}, at=await t.span(".sh-hear", ".sh-toolrow", "#editor", pad=8))
    b = await pg.locator(".sh-wave").first.bounding_box()
    y = b["y"] + b["height"] / 2
    await pg.mouse.move(b["x"] + b["width"] * .18, y)
    await pg.mouse.down()
    await pg.mouse.move(b["x"] + b["width"] * .62, y, steps=12)
    await pg.mouse.up()
    await pg.wait_for_timeout(900)
    await t.still("select", None, {}, at=await t.span(".sh-hear", ".sh-toolrow", pad=8))
    await dial(t, edpi=-5)
    await pg.locator("#edtape").dispatch_event("click")
    await pg.wait_for_timeout(600)
    line = await t.span('#editor .sh-ln2:has(#edpi)', "#editor .sh-ln2:has([data-shfold])", pad=8)
    await t.still("pitch", None, {}, at=line)
    await dial(t, edtone=45)
    await pg.locator("#edrev").dispatch_event("click")
    await pg.click("[data-shfold=plugin]")
    await pg.wait_for_timeout(900)
    await t.still("color", None, {"Plugin": "[data-shfold=plugin]"}, at=await t.span('#editor .sh-ln2:has(#edpi)', "[data-shf=plugin]", pad=8))
    await pg.click("[data-shfold=plugin]")
    await t.still("save", None, {"Save as new sample": "#edsave", "Preview edit": "#edprev"}, at=await t.span("#editor .sh-tact", pad=12))


async def chop(t):
    pg = t.page
    await sample(t, "voice", "padsopen")
    await t.until("$('pdrec')&&document.querySelectorAll('.sh-cells .pad').length>2", 60)
    await t.still("open", None, {"Chop": "#padsopen"}, at=await t.span(".sh-hear", "#pads", pad=8))
    await pg.keyboard.press("3")
    await pg.wait_for_timeout(120)
    await t.still("play", None, {}, at=await t.span(".sh-hear", ".sh-cells", pad=8))
    await quiet(t)
    # a pattern as if it were played: the same slices on fixed steps, as the page keeps them
    await pg.evaluate("""()=>{const P=CRATE.PADS,b=240/(PROJ.bpm||S[P.i][F.bpm]||120),n=P.sl.length;P.events=[0,.375,.75,1,1.25,1.625].map((x,k)=>[x*b,[0,2,1,0,3,2][k]%n]);$('pdbars').value='2';$('pdbars').dispatchEvent(new Event('change',{bubbles:true}));SHELL.soon&&SHELL.soon()}""")
    await pg.wait_for_timeout(700)
    await t.still("record", None, {"Record more": "#pdrec"}, at=await t.span(".sh-pat", ".sh-tact", pad=10))
    await t.still("save", None, {"Save as new sample": "#pdsave", "Chops to Drum Rack": "#pdrack"}, at=await t.span(".sh-pat", ".sh-tact", "#pdrack", pad=10))


async def chords(t):
    pg = t.page
    await sample(t, "voice", "chordsopen")
    await t.until("document.querySelectorAll('.sh-opts .chopt').length>1", 90)
    await t.still("open", None, {"Chords": "#chordsopen"}, at=await t.span(".sh-toolrow", "#chordbox .chopt >> nth=2", pad=8))
    await pg.locator(".sh-opts .chopt >> nth=1").click(position=dict(x=6, y=6))
    await pg.wait_for_timeout(3500)
    await t.still("play", None, {}, at=await t.span("#chordbox .chopt >> nth=0", "#chkeys", pad=8))
    await quiet(t)
    await t.still("sound", None, {}, at=await t.span("#chordbox .sh-ln2 >> nth=0", "#chordbox .sh-ln2 >> nth=1", pad=8))
    await t.still("keep", None, {"Add to sketch": "[data-sh=chadd]", "MIDI clip": "[data-chmidi] >> nth=-1"}, at=await t.span("#chordbox .chopt >> nth=0", "[data-sh=chadd]", pad=8))


async def playable(t):
    pg = t.page
    await sample(t, "pad", "playit")
    await t.still("open", None, {"Playable": "#playit"}, at=await t.span(".sh-hdr", ".sh-toolrow", pad=16))
    await t.still("make", None, {"Make the instrument": "[data-sh=makeplay]"}, at=await t.span(".sh-toolrow", "#shplaybox", pad=8))
    await pg.click("#midiopen")
    await t.until("$('roll')&&document.querySelector('.sh-mi')", 120)
    await pg.wait_for_timeout(900)
    await t.still("midi", None, {}, at=await t.span(".sh-toolrow", "#midibox", pad=8))


async def takes(t):
    pg = t.page
    await library(t, "Drums")
    row = '#list .sh-row:has([data-takes]:has-text("3 takes")) >> nth=0'
    await pg.locator(row).scroll_into_view_if_needed()
    n = await pg.locator(row).evaluate("e=>[...document.querySelectorAll('#list .sh-row')].indexOf(e)")
    at = await rows(t, 4, first=max(0, n - 1))
    await t.still("mark", None, {"Its takes": f"{row} >> [data-takes]"}, at=at)
    await pg.click(f"{row} >> [data-takes]")
    await pg.wait_for_timeout(700)
    await t.still("hear", None, {}, at=at)
    await pg.click(f"{row} >> .meta")
    await pg.wait_for_selector(".sh-sv .sh-toolrow")
    await pg.click('.sh-gh2 button:has-text("Takes")')
    await pg.wait_for_timeout(700)
    await quiet(t)
    await t.still("list", None, {"Takes": '.sh-gh2 button:has-text("Takes")'}, at=await t.span(".sh-gh2", "#tkbox", pad=8))
    star = "#tkbox [data-fav] >> nth=1"
    await pg.click(star)
    await pg.wait_for_timeout(700)
    await pg.mouse.move(3, 440)
    await t.still("keep", None, {"Kept": star}, at=await t.span(".sh-gh2", "#tkbox", pad=8))
    await pg.click(star)     # (the library as it was)
    await pg.wait_for_timeout(500)


async def in_sketch(t, *what, key="A minor", bpm=90):
    """A new sketch with these samples, in this key and tempo, open."""
    pg = t.page
    await library(t)
    await pg.evaluate("CRATE.skStop&&CRATE.skStop()")
    await pg.evaluate("""([key,bpm])=>{const k=$('pjkey'),o=[...k.options].find(o=>o.textContent.toLowerCase().includes(key.toLowerCase())||o.value.toLowerCase()===key.toLowerCase());
        if(o)k.value=o.value;$('pjbpm').value=bpm;if(!$('pjon').checked)$('pjon').click();for(const e of [k,$('pjbpm')])for(const x of ['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))}""", [key, bpm])
    for w in what:
        await pg.evaluate("id=>CRATE.skAdd(BYID.get(id))", ID[w])
        await pg.wait_for_timeout(700)
    if not await pg.locator("#sk .skhead").is_visible():
        await pg.click("#skbtn")
    await pg.wait_for_timeout(2500)
    await quiet(t)


async def sketches(t):
    pg = t.page
    await in_sketch(t, "strings", "keys", "bass")
    await t.still("add", None, {"Sketch": "#skbtn", "Open in Live": "[data-sh=live]"}, at=await t.span("#sk", "#shtray", pad=0))
    await t.still("key", None, {"Key and Tempo": await box(t, ".sh-proj [data-shv=pjkey]", ".sh-proj [data-shv=pjbpm]")}, at=await t.span("#skbtn", ".sh-proj", "[data-sh=live]", pad=10))
    await t.still("level", None, {"Level": "#sk .lane >> nth=1 >> .sh-lev", "Solo": "#sk .lane >> nth=1 >> [data-sks]"}, at=await t.span("#sk .lane >> nth=0", "#sk .lane >> nth=1", pad=4))
    await pg.click("[data-shskf=arr]")
    await pg.fill("#skarr", "AABA")
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(900)
    await t.still("arrange", None, {"The sections": "#skarr"}, at=await t.span("#sk", pad=0))
    await pg.fill("#skarr", "")
    await pg.keyboard.press("Enter")
    await pg.click("[data-shskf=out]")
    await pg.wait_for_timeout(500)
    await t.still("out", None, {"Bounce": "#skbounce", "Stems": "#skstems", "Open in Live": "[data-sh=live]"}, at=await t.span("#sk", "#shtray", pad=0))


async def drum_lane(t):
    pg = t.page
    await in_sketch(t, "kick", "snare", "hat")
    lane = "#sk .lane:has(.dgrid)"
    await t.still("add", None, {}, at=await t.span("#sk", pad=0))
    await pg.click("#sk [data-dstart]")
    await pg.wait_for_timeout(900)
    await t.still("steps", None, {"Starter pattern": "#sk [data-dstart]"}, at=await t.span(lane, pad=4))
    await pg.evaluate("for(const [q,v] of [['[data-dswing]',.2],['[data-dhuman]',.3]]){const e=document.querySelector('#sk '+q);e.value=v;for(const x of ['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}))}")
    await pg.wait_for_timeout(500)
    await t.still("feel", None, {}, at=await t.span(f"{lane} >> .ctl", pad=3))
    await pg.click("#sk [data-dfind]")
    await pg.wait_for_timeout(6000)
    await t.still("complete", None, {"Complete the kit": "#sk [data-dfind]"}, at=await t.span("#sk", pad=0))


async def collections(t):
    pg = t.page
    await library(t)
    for k in ("voice", "strings", "keys", "kick"):
        await pg.evaluate("async id=>{const s=S[BYID.get(id)];if(!FAV.has(s[F.path])){const h=document.createElement('div');h.innerHTML=star(s[F.path],s[F.id],s[F.artist]+' — '+s[F.title]);document.body.append(h);h.firstElementChild.click();h.remove()}}", ID[k])
        await pg.wait_for_timeout(400)
    await pg.click("#tabF")
    await pg.wait_for_timeout(900)
    await t.still("kept", None, {"Kept": "#tabF"}, at=await rows(t, 4, "#shlist"))
    await sample(t, "strings")
    await pg.click(".sh-sendb")
    await pg.click("[data-shs=send] [data-col]")
    await pg.wait_for_selector("#colpop:visible")
    await pg.fill("#colnew", "The slow one")
    await pg.wait_for_timeout(300)
    await t.still("new", None, {"Collection": "[data-shs=send] [data-col]", "Its name": "#colnew"}, at=await t.span(".sh-sendb", "[data-shs=send]", "#colpop", pad=10))
    await pg.click("#colmk")
    await pg.wait_for_timeout(700)
    await pg.keyboard.press("Escape")
    await sample(t, "keys")
    await quiet(t)
    await pg.click(".sh-sendb")
    await pg.click("[data-shs=send] [data-col]")
    await pg.wait_for_selector("#colpop:visible")
    await pg.wait_for_timeout(400)
    if not await pg.locator("#colpop [data-colname]").first.is_checked():
        await pg.locator("#colpop .colrow").first.click()
    await pg.wait_for_timeout(700)
    await t.still("add", "#colpop", {"The collection": "#colpop .colrow >> nth=0"}, pad=12)
    await pg.keyboard.press("Escape")
    await t.place("sketches")
    await pg.wait_for_timeout(1500)
    await pg.click("[data-shjump=cols]")
    await pg.wait_for_timeout(500)
    await pg.locator("#shsecb-cols [data-colsel]").first.click()
    await pg.wait_for_timeout(1200)
    await t.still("open", None, {}, at=await t.span("#shsec-cols", pad=0))


async def taste(t):
    pg = t.page
    await library(t)
    await pg.evaluate("$('sort').value='you';for(const x of ['input','change'])$('sort').dispatchEvent(new Event(x,{bubbles:true}))")
    await pg.wait_for_timeout(1500)
    await pg.locator("#list .sh-row >> nth=1").hover()
    await t.still("keep", None, {"Keep": "#list .sh-row >> nth=1 >> [data-fav]", "Hide": "#list .sh-row >> nth=1 >> [data-nope]"}, at=await rows(t, 4))
    await t.still("foryou", None, {"Sort": "#shlist .sh-sort .sh-pick:visible"}, at=await rows(t, 5, "#shlist"))
    await pg.click("#shlist [data-sh=view]")
    await pg.click('.sh-menu >> text="Crate"')
    await pg.wait_for_timeout(2500)
    await t.still("crate", None, {}, at=await rows(t, 5, "#shlist"))
    await sample(t, "strings")
    await pg.click("[data-shgr=details]")
    await pg.wait_for_timeout(400)
    await pg.click("#whybtn")
    await pg.wait_for_timeout(5000)
    await t.still("why", None, {"Why this": "#whybtn"}, at=await t.span(".sh-hdr", "[data-shs=details]", pad=8))


async def live_samples(t):
    pg = t.page
    await library(t)
    await pg.locator("#list .sh-row >> nth=1").hover()
    await pg.wait_for_timeout(400)
    x, y, w, h = await rows(t, 4)
    await t.still("grip", None, {"The dots": "#list .sh-row >> nth=1 >> .grip"}, at=(x, y, 760, h))
    await sample(t, "voice")
    await quiet(t)
    await pg.click(".sh-sendb")
    await pg.wait_for_timeout(400)
    await t.still("send", None, {"Send": ".sh-sendb", "Export to Ableton": "[data-shs=send] [data-xp]"}, at=await t.span(".sh-sendb", "[data-shs=send]", pad=14))
    await library(t, "Drums")
    await pg.click("#shlist [data-sh=filters]")
    await pg.wait_for_timeout(500)
    await pg.click("#expbtn")
    await pg.wait_for_timeout(900)
    await t.still("many", "#modalBody", {}, pad=14)


async def fits_my_track(t):
    pg = t.page
    await library(t)
    await pg.click("#search")
    await pg.click("#mybtn")
    await pg.wait_for_timeout(700)
    await t.still("drop", None, {"Fits my track": "#mybtn"}, at=await t.span("#shsearch", "#shways", pad=12))
    await pg.set_input_files("#myfile", str(T.ENV.parent / "my bounce.wav"))     # (a finished mix, put beside the library)
    await t.until("/as the project/i.test(document.body.innerText)", 240)
    await pg.wait_for_timeout(2500)
    await pg.evaluate("document.activeElement.blur()")
    await t.still("found", None, {}, at=await rows(t, 5, "#shlist"))
    await t.still("why", None, {}, at=await rows(t, 5))
    await in_sketch(t, "strings", "keys", "bass", bpm=86)
    await t.still("take", None, {"Open in Live": "[data-sh=live]"}, at=await t.span("#sk", "#shtray", pad=0))


async def start(t):
    pg = t.page
    await sample(t, "voice")
    await quiet(t)
    await t.still("library", None, {}, at=(0, 60, T.PW, 640))
    await sample(t, "partner")
    await pg.click(".sh-prow >> nth=1 >> .meta")
    await pg.wait_for_timeout(1800)
    await t.still("pair", None, {"Add both to sketch": "[data-sh=addboth]"}, at=await t.span(".sh-hear", ".sh-prow >> nth=2", pad=8))
    await in_sketch(t, "strings", "keys", "bass")
    await t.still("sketch", None, {"Sketch": "#skbtn", "Open in Live": "[data-sh=live]"}, at=await t.span("#sk", "#shtray", pad=0))


PAGES = {"browse": browse, "search": search, "map": the_map, "partners": partners, "edit": edit, "chop": chop, "chords": chords, "playable": playable, "takes": takes,
         "sketches": sketches, "drum-lane": drum_lane, "collections": collections, "taste": taste, "live-samples": live_samples, "library": fits_my_track, "start": start}
