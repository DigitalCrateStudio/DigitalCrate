"""Film and cut the README's video (about 3 minutes) from the running app, with ffmpeg for the encodes.

    python tools/trailer.py OUT check  [shot ...]    go through the shots without filming, a still at each step: what is missing or moved
    python tools/trailer.py OUT record [shot ...]    film them (all, or the ones named: opening find mashup mixtape)
    python tools/trailer.py OUT edit                 cut: only the pieces that changed are drawn again
    python tools/trailer.py OUT sync                 film the check of sound against picture

What is shown and said is in tools/trailer/plan.json: the samples, the saved mix, the songs, and the cut with its captions, piece by
piece. To change a caption or a length, change it there and run edit.

The library must be one of freely licensed songs only, made for this (TRAILER_ENV, the file that sets its folders; TRAILER_URL, its
server, started here when it isn't running). It needs a CREDITS.md beside it, a table with the credit line of each song last: all of
them go on the end card. Your own library is refused. Use a copy: what the shots add is kept there.

How a shot is filmed: Chromium headless, a page of 1440x810 at a device scale of 4/3, which films as 1920x1080. Frames come from the
DevTools screencast with their own timestamps; the page's sound is tapped inside the page (every AudioContext's destination is a gain
that feeds a recorder, and <audio> previews are routed through it), so nothing plays aloud. Each take starts with a click sent through
the tap at a known context time, which measures the recorder's delay; samples are then placed on the wall clock through the context's
own output timestamps, so sound and picture line up. A take whose sound had a gap says so: film that one again, with less running on
the Mac.

A clip that isn't the app's (Live, filmed by you) goes into OUT/work/clips as NAME.mp4 and is named in the plan with "start", where it
begins; its piece takes its sound from another clip ("sound"). edit leaves out a piece whose clip isn't there, and says so.
"""
import asyncio
import base64
import hashlib
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).resolve().parent / "trailer"
ARGS = sys.argv[1:] if __name__ == "__main__" else []
OUT = Path(ARGS.pop(0) if ARGS else os.environ.get("TRAILER_OUT", ROOT / "trailer_out")).resolve()
os.environ["TRAILER_OUT"] = str(OUT)  # (the pieces are drawn side by side, each in a process of its own)
STAGE = ARGS.pop(0) if ARGS else ""
WORK = OUT / "work"
CLIPS, PIECES, CHECK = WORK / "clips", WORK / "pieces", OUT / "check"
URL = os.environ.get("TRAILER_URL", "http://localhost:8766/")
ENV = Path(os.environ.get("TRAILER_ENV", "/Volumes/X9/DigitalCrateDemo/demo.env"))
PLAN = json.loads(Path(os.environ.get("TRAILER_PLAN", ASSETS / "plan.json")).read_text())
W, H, FPS, SR = 1920, 1080, 30, 48000
PW, PH = 1440, 810  # the page, in its own pixels
# measured with `sync` (two runs of 12 clicks, a third to check): how much later than its picture a sound arrives, seconds; it is moved that much earlier
AV_SHIFT = 0.05
CEIL = -2.6  # the mix's true-peak ceiling: AAC adds up to about 1.5 dB, so the encoded files stay at or under -1 dBTP

# ---------------------------------------------------------------------------------------------- in the page

# a dot where the mouse is (a headless browser shows none), and a shot's own styles
LOOK = r"""
document.addEventListener('DOMContentLoaded',()=>{const css=__CSS__;if(css){const s=document.createElement('style');s.textContent=css;document.head.append(s)}
 const d=document.createElement('div');d.style.cssText='position:fixed;left:-40px;top:-40px;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;'
  +'background:rgba(255,255,255,.9);border:2px solid #000;box-shadow:0 1px 6px rgba(0,0,0,.5);z-index:2147483647;pointer-events:none;transition:transform .08s';
 document.documentElement.append(d);
 addEventListener('mousemove',e=>{d.style.left=e.clientX+'px';d.style.top=e.clientY+'px'},true);
 addEventListener('mousedown',()=>d.style.transform='scale(.68)',true);addEventListener('mouseup',()=>d.style.transform='',true)});
"""

# every AudioContext's destination is a gain feeding a recorder (ScriptProcessor: AudioWorklet modules never load in
# headless Chromium); <audio> elements go through the first context. Nothing reaches the real output.
TAP = r"""
(()=>{const NA=window.AudioContext;if(!NA||window.__tapOn)return;window.__tapOn=true;
 const destGet=Object.getOwnPropertyDescriptor(BaseAudioContext.prototype,'destination').get;window.__taps=[];
 class TapAC extends NA{constructor(...a){super(...a);const ctx=this,real=destGet.call(this),tap=NA.prototype.createGain.call(this);
   Object.defineProperty(this,'destination',{get:()=>tap,configurable:true});
   const T={ctx,tap,chunks:[],pairs:[],marks:[],sr:this.sampleRate,id:window.__taps.length};window.__taps.push(T);
   const sp=NA.prototype.createScriptProcessor.call(this,16384,2,2),z=NA.prototype.createGain.call(this);z.gain.value=0;
   tap.connect(sp);sp.connect(z);z.connect(real);T.sp=sp;
   sp.onaudioprocess=e=>{const i=e.inputBuffer;T.chunks.push({f:Math.round(e.playbackTime*T.sr),L:i.getChannelData(0).slice(0),R:i.getChannelData(1).slice(0)})};
   setInterval(()=>{try{const o=ctx.getOutputTimestamp();if(o.performanceTime>0)T.pairs.push([o.contextTime,performance.timeOrigin+o.performanceTime])}catch(e){}},200);
   T.calib=()=>{const t=ctx.currentTime+0.25,o=NA.prototype.createOscillator.call(ctx),g=NA.prototype.createGain.call(ctx);o.frequency.value=3000;
     g.gain.value=0;g.gain.setValueAtTime(0.95,t);g.gain.setValueAtTime(0,t+0.004);o.connect(g);g.connect(tap);o.start(t);o.stop(t+0.01);T.marks.push(t);return t}}}
 window.AudioContext=TapAC;window.webkitAudioContext=TapAC;
 const routed=new WeakSet(),play=HTMLMediaElement.prototype.play;
 HTMLMediaElement.prototype.play=function(...a){try{if(!routed.has(this)){routed.add(this);if(!window.__taps[0])new TapAC();
   const T=window.__taps[0];T.ctx.createMediaElementSource(this).connect(T.tap)}}catch(e){console.warn('tap',e)}return play.apply(this,a)};
 const enc=a=>{const u=new Uint8Array(a.buffer);let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)};
 window.__drain=()=>window.__taps.map(T=>({id:T.id,sr:T.sr,marks:T.marks,pairs:T.pairs.splice(0),
   chunks:T.chunks.splice(0).map(c=>({f:c.f,L:enc(c.L),R:enc(c.R)}))}));
})();
"""

# ---------------------------------------------------------------------------------------------- a take

NEVER = re.compile(r"/api/(quit|setup/(save|start|choose))\b")


class Take:
    """One shot: a browser page on the video's library, its frames and its sound. film=False goes through the same steps
    without filming, waits cut short, and keeps a still at each mark."""

    def __init__(self, browser, name, film=True, css=""):
        self.b, self.name, self.film, self.css = browser, name, film, css
        self.dir = WORK / "frames" / name
        self.frames, self.audio, self.marks, self.boxes, self.handlers = [], {}, {}, {}, []
        self.mx, self.my = PW / 2, PH / 2

    async def __aenter__(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        self.dir.mkdir(parents=True)
        self.ctx = await self.b.new_context(no_viewport=True)  # (the window's size and scale: see film)
        self.ctx.set_default_timeout(20000)
        await self.ctx.add_init_script(LOOK.replace("__CSS__", json.dumps(self.css)))
        await self.ctx.add_init_script(TAP)
        await self.ctx.route(re.compile(r"/api/"), self._route)
        self.page = await self.ctx.new_page()
        self.page.on("pageerror", lambda e: print(f"    [{self.name}] {str(e)[:160]}"))
        return self

    async def __aexit__(self, *a):
        await self.ctx.close()
        shutil.rmtree(self.dir, ignore_errors=True)

    async def _route(self, route):
        r = route.request
        path = urlparse(r.url).path
        if NEVER.search(path):
            return await route.fulfill(status=200, content_type="application/json", body="{}")
        if r.method == "POST" and self.handlers:
            try:
                body = json.loads(r.post_data or "{}")
            except ValueError:
                body = {}
            for pat, fn in self.handlers:
                if re.search(pat, path) and await fn(route, body):
                    return
        await route.continue_()

    def on(self, pattern, fn):
        """fn(route, body) -> True when it answered the request itself."""
        self.handlers.append((pattern, fn))

    async def open(self):
        await self.page.goto(URL + "?shell=2")
        await self.page.wait_for_function("typeof S!=='undefined'&&(S.length<4||st.tab==='M'||document.querySelectorAll('#list .row').length>3)&&window.SHELL&&SHELL.ready",
                                          timeout=180000)
        await self.page.mouse.move(self.mx, self.my)

    # --- filming
    async def begin(self):
        if self.film:
            self.cdp = await self.ctx.new_cdp_session(self.page)
            self.cdp.on("Page.screencastFrame", self._frame)
            await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 93, "everyNthFrame": 1})
            await self.page.evaluate("window.__taps.forEach(T=>T.calib())")
            await asyncio.sleep(1.1)
            self._pump = asyncio.ensure_future(self._drainer())
        await self.mark("begin")

    def _frame(self, ev):
        ts = ev["metadata"].get("timestamp") or time.time()
        p = self.dir / f"f{len(self.frames):06d}.jpg"
        p.write_bytes(base64.b64decode(ev["data"]))
        self.frames.append((ts, p.name))
        asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

    async def _drainer(self):
        while True:
            await asyncio.sleep(2)
            await self.drain()

    async def drain(self):
        for t in await self.page.evaluate("window.__drain()"):
            a = self.audio.setdefault(t["id"], dict(sr=t["sr"], pairs=[], chunks=[]))
            a["pairs"] += t["pairs"]
            a["marks"] = t["marks"]
            for c in t["chunks"]:
                a["chunks"].append((c["f"], *(np.frombuffer(base64.b64decode(c[k]), np.float32) for k in "LR")))

    async def mark(self, label, at=None):
        """A moment the cut can start from: now, or `at` (epoch seconds: a bar line)."""
        self.marks[label] = at or await self.page.evaluate("(performance.timeOrigin+performance.now())/1000")
        if not self.film:
            CHECK.mkdir(parents=True, exist_ok=True)
            await self.page.wait_for_timeout(500)
            await self.page.screenshot(path=str(CHECK / f"{self.name}-{len(self.marks):02d}-{label}.png"))

    async def box(self, label, sel, pad=10):
        """A part of the page the cut can move in on, in the film's pixels."""
        bb = await self.page.locator(sel).first.bounding_box()
        self.boxes[label] = [v * W / PW for v in (bb["x"] - pad, bb["y"] - pad, bb["width"] + 2 * pad, bb["height"] + 2 * pad)]

    async def end(self):
        await self.mark("end")
        if not self.film:
            return
        await asyncio.sleep(0.4)
        self._pump.cancel()
        await self.drain()
        await self.cdp.send("Page.stopScreencast")
        await asyncio.sleep(0.3)
        t0, t1 = self.marks["begin"], self.marks["end"]
        audio, info = self.mixdown(t0, t1)
        sf.write(CLIPS / f"{self.name}.wav", audio, SR, subtype="FLOAT")
        n = self.video(t0, t1, CLIPS / f"{self.name}.mp4")
        meta = dict(dur=n / FPS, marks={k: v - t0 for k, v in self.marks.items()}, boxes=self.boxes, audio=info)
        (CLIPS / f"{self.name}.json").write_text(json.dumps(meta, indent=1))
        gaps = sum(len(i["drops"]) for i in info)
        print(f"  {self.name}: {n / FPS:.1f} s, {len(self.frames)} frames" + (f". THE SOUND HAS {gaps} GAPS: film it again" if gaps else ""))

    def mixdown(self, t0, t1):
        """Every tap as one stereo track from t0 to t1 (epoch seconds), placed by its context's output clock."""
        n = int(round((t1 - t0) * SR))
        out, info, lost = np.zeros((n, 2), np.float32), [], []
        for tid, a in self.audio.items():
            if not a["chunks"] or len(a["pairs"]) < 2 or not a.get("marks"):
                lost.append(f"tap {tid}: {len(a['chunks'])} pieces, {len(a['pairs'])} clock readings, {len(a.get('marks') or [])} clicks")
                continue
            P = np.array(a["pairs"])
            k, b = np.polyfit(P[:, 0], P[:, 1] / 1000, 1)  # epoch seconds = k * contextTime + b
            asr, N = a["sr"], len(a["chunks"][0][1])
            parts, prev, drops = [], None, []
            for f, L, R in a["chunks"]:  # one stream; a real dropout (a jump in playbackTime) is kept as silence
                if prev is not None and f - prev - N > N // 2:
                    parts.append(np.zeros((f - prev - N, 2), np.float32)); drops.append(f - prev - N)
                parts.append(np.stack([L, R], 1)); prev = f
            x = np.concatenate(parts)
            # the calibration click, 4 ms at 3 kHz: looked for only around where the recorder's delay (two of its blocks) puts it, since music may be playing by then
            tm, h = a["marks"][0], int(asr * .05)
            want = int(round((tm - a["chunks"][0][0] / asr) * asr)) + 2 * N
            w, e = x[max(0, want - h):want + h, 0], np.arange(int(.004 * asr)) / asr * 2 * np.pi * 3000
            at = np.abs(np.correlate(w, np.exp(1j * e), "valid")) if len(w) > len(e) else np.zeros(1)
            if at.max() < .2 * len(e):
                raise RuntimeError(f"{self.name}: calibration click not found in tap {tid}")
            s_m = max(0, want - h) + int(at.argmax())
            t_first = k * (tm - s_m / asr) + b - AV_SHIFT
            if asr != SR:
                from scipy.signal import resample_poly
                x = resample_poly(x, SR, asr, axis=0).astype(np.float32)
            i0 = int(round((t_first - t0) * SR))
            j0, j1 = max(0, i0), min(n, i0 + len(x))
            if j1 > j0:
                out[j0:j1] += x[j0 - i0:j1 - i0]
            info.append(dict(tap=tid, clock=round(float(k), 7), delay_ms=round(1000 * (s_m / asr - (tm - a["chunks"][0][0] / asr)), 1), drops=drops))
        if not info:
            raise RuntimeError(f"{self.name}: no sound was recorded ({'; '.join(lost) or 'the page made none before the film began'})")
        return out, info

    def video(self, t0, t1, path):
        """30 fps from the screencast (each frame held until the next), near-lossless."""
        ts = np.array([t for t, _ in self.frames])
        names = [nm for _, nm in self.frames]
        nfr = int(round((t1 - t0) * FPS))
        seq = [names[max(0, int(np.searchsorted(ts, t0 + i / FPS, side="right") - 1))] for i in range(nfr)]
        lines, k = [], 0
        while k < len(seq):
            m = k
            while m + 1 < len(seq) and seq[m + 1] == seq[k]:
                m += 1
            lines.append(f"file '{seq[k]}'\nduration {(m - k + 1) / FPS:.6f}")
            k = m + 1
        lines.append(f"file '{seq[-1]}'")
        (self.dir / "list.txt").write_text("\n".join(lines) + "\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(self.dir / "list.txt"),
                        "-vf", f"scale={W}:{H}:flags=lanczos,fps={FPS},format=yuv420p", "-frames:v", str(nfr),
                        "-c:v", "libx264", "-crf", "10", "-preset", "fast", "-r", str(FPS), str(path)], check=True)
        return nfr

    # --- acting (smooth, visible)
    async def move(self, x, y, dur=0.55):
        x0, y0 = self.mx, self.my
        n = max(6, int(dur * 60)) if self.film else 4
        for i in range(1, n + 1):
            e = ease(i / n)
            await self.page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e)
            await asyncio.sleep(dur / n if self.film else 0)
        self.mx, self.my = x, y

    async def at(self, sel, dx=0.5, dy=0.5, nth=0):
        loc = self.page.locator(sel).nth(nth)
        await loc.scroll_into_view_if_needed()
        bb = await loc.bounding_box()
        x, y = bb["x"] + bb["width"] * dx, bb["y"] + bb["height"] * dy
        # (a mouse press goes to whatever is on top there: something over the control is found here, not on the film)
        hit = await loc.evaluate("(e,[x,y])=>{const t=document.elementFromPoint(x,y);return !!t&&(e.contains(t)||t.contains(e))}", [x, y])
        if not hit:
            raise RuntimeError(f"{sel} can't be pressed: something is over it, or it is outside the window")
        return x, y

    async def click(self, sel, dur=0.55, dx=0.5, dy=0.5, nth=0):
        await self.move(*(await self.at(sel, dx, dy, nth)), dur)
        await asyncio.sleep(0.12)
        await self.page.mouse.down(); await asyncio.sleep(0.06); await self.page.mouse.up()

    async def drag(self, x1, y1, dur=0.8):
        await self.page.mouse.down()
        await self.move(x1, y1, dur)
        await self.page.mouse.up()

    async def wait(self, s):
        await asyncio.sleep(s if self.film else min(s, 0.4))

    async def until(self, js, timeout=60):
        await self.page.wait_for_function(js, timeout=timeout * 1000)

    async def bar(self, label=None, n=1, lead=0.0):
        """Wait for the mashup's n-th bar line from now (less `lead` seconds); label marks the line itself, for the cut."""
        left, at = await self.page.evaluate("""n=>{const M=CRATE.MX,c=M.master.context,b=240/M.bpm,o=c.getOutputTimestamp(),
            T=M.t0+(Math.ceil((c.currentTime-M.t0)/b)+n-1)*b;
            return [T-c.currentTime,(performance.timeOrigin+o.performanceTime)/1000+T-o.contextTime]}""", n)
        await self.wait(max(0, left - lead))
        if label:
            await self.mark(label, at)

    async def place(self, name):
        await self.page.click(f"#shtop [data-sh={name}]")


# ---------------------------------------------------------------------------------------------- the shots

# every track you hear has its audio (a mix shows its tracks before that)
READY = """CRATE.MX.order.every(id=>{const p=CRATE.MX.slots[id];return !p||p.mute||p.err||!p._loading&&!!(p.buf||p.pads||p.song||
    p._vm&&p._vm.buf||p.loops&&p.loops.length&&p.loops.every(l=>l._buf||l._err))})"""


async def open_mix(t, name, snap=0):
    """A saved mix, at one of its snapshots, stopped, with all of its sound there."""
    await t.place("mashup")
    await t.page.click("#mxfile")
    await t.page.click("#mxload")
    await t.page.click(f"#mxopen [data-mxo={json.dumps(name)}]")     # (by its whole name: "Horns", not "Horns, slicer")
    await t.until(f"CRATE.MX.name==={json.dumps(name)}&&document.querySelectorAll('[data-sn]').length>0&&CRATE.MX.snapSel!=null&&CRATE.MX.on&&{READY}", 120)   # (it plays once it is there)
    await t.page.click(f"[data-sn='{snap}']")
    await t.page.wait_for_timeout(1500)
    await t.until(READY, 120)
    await t.page.wait_for_timeout(1000)
    if await t.page.evaluate("CRATE.MX.on"):
        await t.page.click("#mxplay")
    await t.page.wait_for_timeout(800)


async def shot_opening(t):
    """The finished mashup, moving from one snapshot to the next."""
    await t.open()
    await open_mix(t, PLAN["mix"])
    await t.begin()
    await t.click("#mxplay", dur=0.3)
    await t.bar("start")
    await t.bar(n=1, lead=1.6)
    await t.click("[data-sn='1']")
    await t.bar("second")
    await t.bar(n=9)  # (long enough for the end card too, which goes on from here)
    await t.end()


async def shot_find(t):
    """Rows of the library, the one that is used, what goes well with it, and into a sketch with drums."""
    await t.open()
    pg = t.page
    await t.place("sketches")
    await pg.locator("#list").get_by_text(PLAN["sketch"]).first.click()  # (saved with its drum pads, no steps set)
    await t.until("SK.lanes.length&&SK.lanes.every(l=>l.state==='ok')", 120)
    await pg.evaluate("CRATE.skStop()")
    if await pg.evaluate("!!SK.open"):
        await pg.click("#skbtn")
    await t.place("library")
    await t.begin()
    await t.click(f'#cats [data-v="{PLAN["category"]}"]')
    for k, sid in enumerate(PLAN["rows"]):  # (the last one is the video's thread)
        i = await pg.evaluate("id=>S.findIndex(s=>s[F.id]===id)", sid)
        if i < 0:
            raise RuntimeError(f"no sample {sid} in this library")
        await t.click(f"#list .row[data-i='{i}'] .name", dx=0.3)
        await t.mark(f"row{k + 1}")
        await t.wait(3.2)
    await t.box("sample", "#detail")
    for k, cat in enumerate(PLAN["with"]):
        await t.click(f'#detail [data-gcat="{cat}"]')
        await t.wait(0.6)
        await t.click("#gowith .sh-prow .name")
        await t.mark(f"with{k + 1}")
        await t.wait(6)
    await t.click("#detail .sh-act button:has-text('to sketch') >> visible=true")
    await t.mark("added")
    await t.click("#skbtn")
    await t.until("SK.lanes.every(l=>l.state==='ok')", 120)
    if not await pg.evaluate("SK.playing"):
        await t.click("#skplay")
    await t.mark("sketch")
    await t.wait(2.5)
    await t.box("sketch", "#sk")
    lane = await pg.evaluate("SK.lanes.findIndex(l=>l.type==='drums')")
    for pad, step in PLAN["hits"]:
        await t.click(f'[data-dstep="{lane}:{pad}:{step}"]', dur=0.35)
        await t.wait(0.25)
    await t.mark("drums")
    await t.wait(4)
    await t.end()


async def shot_mashup(t):
    """One take, so the mix never starts again: the parts, a Vocal Chopper, Sample Chops, Explore, Human touch."""
    pg = t.page
    req = urllib.request.Request(URL + "api/stems/saved", data=json.dumps({"name": PLAN["mix"]}).encode(), headers={"Content-Type": "application/json"})
    snaps = json.loads(urllib.request.urlopen(req).read())["mixes"][0]["state"]["snaps"]
    parts = {}
    for sn in snaps:
        parts.update({k: v for k, v in sn["slots"].items() if v})

    voices = list(PLAN["voices"])

    async def deal(route, body):  # nothing by chance: a track gets its own part of the finished mix, a chopper its songs in turn
        song = PLAN["chops"] if body.get("n") == 16 else None
        if body.get("stem") == "vocals" and voices:
            song = voices.pop(0)
        if song is not None:
            await route.continue_(post_data=json.dumps(dict(body, track=song)))
            return True
        if body.get("slot") in parts:
            p = {k: v for k, v in parts[body["slot"]].items() if k not in ("mute", "lock", "solo")}
            await route.fulfill(status=200, content_type="application/json", body=json.dumps({"part": p}))
            return True

    async def add(kind, ready):
        await t.click("#mxadd")
        await t.click(f'#mxaddmodal [data-mxaddpick="{kind}"]')
        await t.until(ready, 90)
        return await pg.evaluate("CRATE.MX.order.at(-1)")
    last = "CRATE.MX.slots[CRATE.MX.order.at(-1)]"
    t.on(r"/api/stems/(pick|oneshot)$", deal)
    await t.open()
    await open_mix(t, PLAN["mix"])
    await t.begin()
    await t.click("#mxplay", dur=0.3)
    await t.bar("start")
    for slot in PLAN["deal"]:
        await t.bar(n=2, lead=1.2)
        await t.click(f'[data-mxroll="{slot}"]')
        await t.until(f"!!document.querySelector('[data-mxwave=\"{slot}\"]')||!!CRATE.MX.slots['{slot}']")
        await t.bar(slot)
    await t.bar(n=2)

    vc = await add("vchop", f"{last}&&({last}.chops||[]).length&&({last}.seq||[]).some(x=>x>=0)")
    await t.bar("vchop")
    await t.box("vchop", f'[data-mxrow="{vc}"]')
    await t.bar(n=5)
    for k in "asd":
        await pg.keyboard.down(k)
        await t.wait(0.5)
        await pg.keyboard.up(k)
    await t.bar(n=1)

    sc = await add("schop", f"{last}&&{last}.song&&!!document.querySelector('[data-screc]')")
    await t.bar("schop")
    await t.box("schop", f'[data-mxrow="{sc}"]')
    await t.click(f'[data-screc="{sc}"]')
    await t.bar("record")
    half = await pg.evaluate("30/CRATE.MX.bpm")
    for k in PLAN["keys"]:  # an 8th each; a dot rests
        if k != ".":
            await pg.keyboard.down(k)
        await t.wait(half * 0.9)
        if k != ".":
            await pg.keyboard.up(k)
        await t.wait(half * 0.1)
    await t.click(f'[data-screc="{sc}"]')
    await t.bar("played")
    await t.bar(n=4)

    await t.click(f'[data-mxrow="{vc}"] .trname', dx=0.3)
    await t.click(f'[data-xopen="{vc}"]')
    await pg.wait_for_selector('.mxx [data-x="n1"]')
    await t.box("explore", ".mxx")
    await t.click('.mxx [data-x="loud"]')  # (Turn it up: the change is heard over the rest)
    await t.bar("yours", n=2)
    await t.bar(n=1, lead=1.2)
    await t.click('.mxx [data-x="n1"]')
    await t.bar("idea")
    await t.bar(n=4, lead=1.0)
    await t.click('.mxx [data-x="keep"]')
    await t.bar("kept")

    await t.click(f'[data-mxrow="{sc}"] .trname', dx=0.3)
    await t.click(f'[data-tredit="{sc}:vary"]')
    await pg.wait_for_selector(f'[data-ostouch="{sc}"]')
    await t.box("feel", f'[data-mxrow="{sc}"]')
    await t.bar("straight")
    await t.bar(n=2, lead=1.0)
    await t.click(f'[data-ostouch="{sc}"]')
    await t.bar("touch")
    await t.bar(n=4)
    await t.end()


async def shot_mixtape(t):
    """An order, a transition, a hand on the crossfader, the whole mix."""
    await t.open()
    pg = t.page
    await t.place("mixtape")
    await pg.click("text=Add songs >> nth=0")
    for song in PLAN["songs"]:
        await pg.fill("#mtq", song)
        await pg.wait_for_timeout(1500)
        await pg.click(f".mt-add .mt-al [role=option]:has-text({json.dumps(song)})")
    await pg.click("[data-mt=put]")
    await pg.wait_for_timeout(1000)
    if await pg.is_visible("[data-mt=shut]"):
        await pg.click("[data-mt=shut]")
    await t.until("(()=>{const b=document.querySelector('[data-mt=suggest]');return b&&!b.disabled})()", 180)
    await pg.wait_for_timeout(15000)  # (every song read)
    await t.begin()
    await t.click("[data-mt=suggest]")
    await t.mark("suggest")
    await pg.wait_for_selector(".mt-pane:visible")
    await t.wait(4)
    if not await pg.is_visible(".mt-kinds"):
        await t.click("[data-mt=kind]")
    await t.click(".mt-kinds [role=radio]:has-text('Stems')")
    await t.wait(1)
    await t.box("join", ".mt-pane")
    if not await pg.evaluate("!!(SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play')"):
        await t.click("[data-mt=hear]")
    await t.until("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    await t.mark("join")
    await t.wait(8)
    await t.click("[data-mt=taken]")
    await t.mark("way")
    await t.wait(6)
    await t.click(".mt-kinds [role=radio]:has-text('Slow blend')")
    await t.until("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    await t.box("deck", ".mt-deck")
    await t.click("[data-mt=rec]")
    await t.mark("hand")
    await t.wait(4)
    knob = '.mt-deck [data-dk="fader"], .mt-deck .mt-fd'
    x, y = await t.at(knob, 0.2)
    await t.move(x, y, 0.4)
    x1, _ = await t.at(knob, 0.85)
    await t.mark("fader")
    await t.drag(x1, y, 7)
    await t.wait(1)
    await pg.keyboard.press("Escape")
    await t.wait(1)
    await t.click("[data-mt=vline]")
    await t.until("SHELL.mixtape.line.data&&SHELL.mixtape.line.data.joins.length>1")
    await t.wait(1)
    x = await pg.evaluate("(()=>{const l=SHELL.mixtape.line,s=l.data.songs[2];return l.spot(s.from-4)})()")  # just before the second transition
    bb = await pg.locator(".mt-lpic").bounding_box()
    await t.move(bb["x"] + x, bb["y"] + 200)
    await pg.mouse.down(); await pg.mouse.up()
    await t.mark("timeline")
    await t.wait(12)
    await t.end()


async def shot_sync(t):
    """A tone and a white square started together by one click in the page."""
    await t.open()
    await t.page.evaluate("""()=>{const d=document.createElement('div');
      d.style.cssText='position:fixed;left:0;top:0;width:220px;height:220px;background:#000;z-index:2147483646';
      document.documentElement.appendChild(d);
      addEventListener('mousedown',()=>{d.style.background=d.style.background==='rgb(255, 255, 255)'?'#000':'#fff';
        const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=880;o.connect(g);g.connect(AC.destination);
        g.gain.setValueAtTime(0.5,AC.currentTime);g.gain.setValueAtTime(0,AC.currentTime+0.08);o.start();o.stop(AC.currentTime+0.1)},true)}""")
    await t.move(PW * 0.6, 24)  # (the top bar, where a press does nothing)
    await t.begin()
    for gap in (0.6, 1.3, 0.7, 1.1, 0.9, 1.5, 0.8, 1.0, 0.65, 1.2, 0.75, 1.05):
        await t.wait(gap)
        await t.page.mouse.down(); await t.page.mouse.up()
    await t.wait(1.0)
    await t.end()


SHOTS = dict(opening=shot_opening, find=shot_find, mashup=shot_mashup, mixtape=shot_mixtape)
CSS = dict(find="body.sh2 .sk{max-height:64vh}")  # (the sketch taller: normally a third of the window)


def server():
    """The video library's own server, started if it isn't running: the process to stop afterwards, or None."""
    env = dict(re.findall(r"^export (\w+)=(.*)$", ENV.read_text(), re.M))
    lib = env["DIGITALCRATE_LIBRARY"]
    if not (ENV.parent / "CREDITS.md").exists():
        raise SystemExit(f"{ENV.parent} has no CREDITS.md: only a library of freely licensed songs is filmed")

    def root():
        try:
            return json.loads(urllib.request.urlopen(URL + "api/libroot", timeout=3).read()).get("root", "?")
        except OSError:
            return None
    there, p = root(), None
    if there is None:
        p = subprocess.Popen([sys.executable, "-m", "digitalcrate", "serve", "--no-browser", "--port", str(urlparse(URL).port)],
                             env=dict(os.environ, **env), cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            time.sleep(1)
            there = root()
            if there:
                break
    if there != lib:
        if p:
            p.terminate()
        raise SystemExit(f"{URL} serves {there}, not the video's library {lib}")
    return p


async def film(shots, film):
    from playwright.async_api import async_playwright
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio",
                                          f"--force-device-scale-factor={W / PW}", f"--window-size={PW},{PH}"])
        for name, f in shots.items():
            print(name)
            try:
                async with Take(b, name, film, css=CSS.get(name, "")) as t:
                    await f(t)
                if not film:
                    print("  fine: " + ", ".join(t.marks))
            except Exception as e:  # the others still get their turn; this one says where it stopped
                bad.append(name)
                print(f"  STOPPED after '{(list(t.marks) or ['opening the page'])[-1]}': {str(e).splitlines()[0][:300]}")
        await b.close()
    return bad


# ---------------------------------------------------------------------------------------------- the cut

def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


async def page_png(src, path, clear):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": W, "height": H})
        await pg.set_content(src)
        await pg.screenshot(path=str(path), omit_background=clear)
        await b.close()


def end_card():
    """The name, the address and the install line (as the README has them), and the credit line of every song in the library."""
    readme = (ROOT / "README.md").read_text()
    lines = [r.strip().strip("|").split("|")[-1].strip() for r in (ENV.parent / "CREDITS.md").read_text().splitlines()
             if r.count("|") > 3 and not set(r) <= set("|-: ") and "Artist |" not in r]
    fill = dict(ICON="data:image/png;base64," + base64.b64encode((ROOT / "digitalcrate/static/icon.png").read_bytes()).decode(),
                URL=re.search(r"github\.com/[\w-]+/DigitalCrate", readme).group(0),
                INSTALL=html.escape(re.search(r"^curl -fsSL .*install\.sh \| bash$", readme, re.M).group(0)),
                CREDITS="".join(f"<div>{html.escape(x)}</div>" for x in lines), CRSIZE="22" if len(lines) <= 9 else "17")
    card = (ASSETS / "endcard.html").read_text()
    for k, v in fill.items():
        card = card.replace(f"__{k}__", v)
    return card


def where(sg, key="clip"):
    """Where a piece starts in its clip, seconds; and the clip's own facts."""
    f = CLIPS / f"{sg[key]}.json"
    m = json.loads(f.read_text()) if f.exists() else dict(marks={}, boxes={})
    if "from" in sg and sg["from"] not in m["marks"]:
        raise SystemExit(f"the clip {sg[key]} has no moment '{sg['from']}': it has {', '.join(m['marks'])}")
    return (m["marks"][sg["from"]] if "from" in sg else sg.get("start", 0)) + sg.get("at", 0), m


def view(box, u):
    """What is seen at u (0 to 1) of a piece that moves in on a box: from the whole page, slowly."""
    x, y, w, h = box
    vw = min(W, max(w * 1.05, h * 1.05 * W / H, 1200))
    vw = W + (vw - W) * ease(u)
    cx, cy = W / 2 + (x + w / 2 - W / 2) * ease(u), H / 2 + (y + h / 2 - H / 2) * ease(u)
    vh = vw * H / W
    x0, y0 = min(max(0, cx - vw / 2), W - vw), min(max(0, cy - vh / 2), H - vh)
    return x0, y0, x0 + vw, y0 + vh


def piece(sg):
    """One piece of the cut as its own file, named by all that goes into it: one that is there already is not drawn again."""
    from PIL import Image
    src, meta = where(sg) if "clip" in sg else (0, dict(boxes={}))
    page = end_card() if "card" in sg else (ASSETS / "caption.html").read_text().replace("__TEXT__", html.escape(sg.get("cap", "")))
    clip = CLIPS / f"{sg['clip']}.mp4" if "clip" in sg else None
    box = meta["boxes"].get(sg.get("zoom"))
    look = {k: v for k, v in sg.items() if k not in ("sound", "tail", "gain")}
    key = hashlib.sha1(json.dumps([look, src, box, page if sg.get("cap") or "card" in sg else "", clip.stat().st_mtime if clip else 0, 1],
                                  sort_keys=True).encode()).hexdigest()[:16]
    out = PIECES / f"{key}.mp4"
    if out.exists():
        return str(out)
    png = PIECES / f"{key}.png"
    asyncio.run(page_png(page, png, clear="card" not in sg))
    over = np.asarray(Image.open(png).convert("RGBA")).astype(np.float32) / 255
    rows = np.flatnonzero(over[:, :, 3].max(1) > 0)
    y0, y1 = rows[0], rows[-1] + 1
    n, dur = round(sg["dur"] * FPS), sg["dur"]
    part = out.with_suffix(".part.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-profile:v", "high", "-pix_fmt", "yuv420p", str(part)], stdin=subprocess.PIPE)
    dec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{max(0, src):.3f}", "-i", str(clip), "-vf",
                            f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:-1:-1",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE) if clip else None
    img = np.zeros((H, W, 3), np.uint8)
    for f in range(n):
        if dec:
            raw = dec.stdout.read(W * H * 3)
            if len(raw) == W * H * 3:  # (a clip that is too short holds its last frame)
                img = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
        t = f / FPS
        im = np.asarray(Image.fromarray(img).resize((W, H), Image.BICUBIC, box=view(box, t / dur))) if box else img
        a = 1.0 if "card" in sg else min(ease((t - sg.get("cap_in", 0.4)) / 0.3), ease((dur - 0.25 - t) / 0.25)) if sg.get("cap") else 0
        if a > 0:
            im = np.array(im)
            o = over[y0:y1]
            al = o[:, :, 3:] * a
            im[y0:y1] = (im[y0:y1] * (1 - al) + o[:, :, :3] * al * 255 + 0.5).astype(np.uint8)
        dim = min(ease(t / sg["fade_in"]) if sg.get("fade_in") else 1, ease((dur - t) / sg["fade_out"]) if sg.get("fade_out") else 1)
        if dim < 1:
            im = (im * dim).astype(np.uint8)
        enc.stdin.write(np.ascontiguousarray(im).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError(f"ffmpeg failed on the piece '{sg['id']}'")
    if dec:
        dec.kill()
    part.rename(out)
    return str(out)


def loudness(x, sr=SR):
    """Integrated loudness (ITU-R BS.1770-4, gated), LUFS."""
    from scipy.signal import lfilter
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    y = lfilter(b2, a2, lfilter(b1, a1, x, axis=0), axis=0)
    n, hop = int(0.4 * sr), int(0.1 * sr)
    z = np.array([(y[i:i + n] ** 2).mean(0).sum() for i in range(0, len(y) - n, hop)])
    lk = -0.691 + 10 * np.log10(z + 1e-12)
    z1 = z[lk > -70]
    rel = -0.691 + 10 * np.log10(z1.mean()) - 10
    z2 = z1[-0.691 + 10 * np.log10(z1 + 1e-12) > rel]
    return -0.691 + 10 * np.log10(z2.mean())


def true_peak(x):
    from scipy.signal import resample_poly
    return 20 * np.log10(np.abs(resample_poly(x, 4, 1, axis=0)).max() + 1e-12)


def limit(x, ceiling_db=-1.3, sr=SR):
    """A look-ahead peak limiter on the 4x-oversampled peaks: gain only comes down where a true peak would pass."""
    from scipy.signal import resample_poly
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    c = 10 ** (ceiling_db / 20)
    pk = np.abs(resample_poly(x, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1)[:len(x)]
    pk = np.pad(pk, (0, len(x) - len(pk)))
    g = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    la = int(0.004 * sr)
    g = -maximum_filter1d(-g, size=2 * la + 1)  # the lowest gain around each sample (look-ahead and hold)
    g = uniform_filter1d(g, size=la)  # smooth the attack
    rel = np.exp(-1 / (0.08 * sr))  # release
    out = np.empty_like(g); v = 1.0
    for i, gi in enumerate(g):
        v = gi if gi < v else gi + (v - gi) * rel
        out[i] = v
    return x * out[:, None]


def sound(segs, total):
    """Each piece's sound from its clip, or from the one its "sound" names, ringing `tail` seconds under the next piece."""
    mix = np.zeros((int((total + 3) * SR), 2), np.float32)
    at = 0.0
    for sg in segs:
        s = sg.get("sound", sg)
        if "clip" in s:
            t0, _ = where(s)
            a = sf.read(CLIPS / f"{s['clip']}.wav", dtype="float32")[0]
            i0, n = max(0, int(t0 * SR)), int((sg["dur"] + sg.get("tail", 0.03)) * SR)
            a = a[i0:i0 + n].copy() * 10 ** (sg.get("gain", 0) / 20)
            if len(a) < n * 0.98:
                print(f"  the sound of '{sg['id']}' ends {(n - len(a)) / SR:.1f} s early: its clip is too short")
            for k, side in ((int(max(0.01, sg.get("fade_in", 0)) * SR), 1), (int(max(0.03, sg.get("tail", 0.03), sg.get("fade_out", 0)) * SR), -1)):
                k = min(k, len(a))
                if k:
                    ramp = np.sin(np.linspace(0, np.pi / 2, k))[:, None]
                    if side == 1:
                        a[:k] *= ramp
                    else:
                        a[-k:] *= ramp[::-1]
            j = int(at * SR)
            mix[j:j + len(a)] += a[:len(mix) - j]
        at += sg["dur"]
    mix = mix[:int(total * SR)]
    for _ in range(4):
        mix = limit(mix * 10 ** ((-14 - loudness(mix)) / 20), CEIL)
    sf.write(WORK / "mix.wav", mix, SR, subtype="PCM_24")
    print(f"  sound: {loudness(mix):.1f} LUFS")


def edit():
    segs = []
    for sg in PLAN["cut"]:
        sg = dict(sg)
        if "bars" in sg:
            sg["dur"] = sg["bars"] * 240 / PLAN["bpm"]
        sg["dur"] = round(sg["dur"] * FPS) / FPS
        gone = [c for c in {sg.get("clip"), sg.get("sound", {}).get("clip")} - {None} if not (CLIPS / f"{c}.mp4").exists()]
        if gone:
            print(f"  left out '{sg['id']}': not filmed yet: {', '.join(gone)}")
            continue
        segs.append(sg)
    total = sum(sg["dur"] for sg in segs)
    PIECES.mkdir(parents=True, exist_ok=True)
    had = {p.name for p in PIECES.glob("*.mp4")}
    with ProcessPoolExecutor(4) as ex:
        files = list(ex.map(piece, segs))
    print(f"  {len({Path(f).name for f in files} - had)} of {len(files)} pieces drawn")
    for p in PIECES.iterdir():
        if p.with_suffix(".mp4").name not in {Path(f).name for f in files}:
            p.unlink()
    sound(segs, total)
    (WORK / "list.txt").write_text("".join(f"file '{f}'\n" for f in files))
    out = OUT / f"{PLAN['name']}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(WORK / "list.txt"), "-i", str(WORK / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
    at = 0.0
    for sg in segs:
        print(f"  {int(at) // 60}:{at % 60:04.1f}  {sg['id']:<12} {sg.get('cap', '')}")
        at += sg["dur"]
    print(f"{out}: {total:.1f} s")
    small(out, total)


def small(src, dur, limit_mb=9.6):
    """The file for GitHub, which takes videos up to 10 MB: 720p, in two passes."""
    out, abr = src.with_name(src.stem + "_small.mp4"), 128
    vbr = int(limit_mb * 8e3 / dur - abr - 6)
    vid = ["-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-b:v", f"{vbr}k", "-maxrate", f"{vbr * 3}k",
           "-bufsize", f"{vbr * 4}k", "-pix_fmt", "yuv420p", "-tune", "stillimage", "-passlogfile", str(WORK / "x264pass")]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), *vid, "-pass", "1", "-an", "-f", "mp4", "/dev/null"], check=True)
    # (the sound from the mix itself: a second AAC encode of the first adds overshoot)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-i", str(WORK / "mix.wav"), "-map", "0:v", "-map", "1:a", *vid, "-pass", "2",
                    "-c:a", "aac", "-b:a", f"{abr}k", "-movflags", "+faststart", str(out)], check=True)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(out), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    lufs, peak = (re.findall(k + r":\s+(-?[\d.]+) (?:LUFS|dBFS)", r)[-1] for k in ("I", "Peak"))
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB, {lufs} LUFS, true peak {peak} dBTP")


if __name__ == "__main__":
    if STAGE not in ("check", "record", "edit", "sync") or set(ARGS) - set(SHOTS):
        raise SystemExit(__doc__)
    CLIPS.mkdir(parents=True, exist_ok=True)
    if STAGE == "edit":
        edit()
    else:
        proc = server()
        try:
            shots = dict(sync=shot_sync) if STAGE == "sync" else {k: f for k, f in SHOTS.items() if not ARGS or k in ARGS}
            failed = asyncio.run(film(shots, STAGE != "check"))
        finally:
            if proc:
                proc.send_signal(signal.SIGINT)
                proc.wait(10)
        raise SystemExit(1 if failed else 0)
