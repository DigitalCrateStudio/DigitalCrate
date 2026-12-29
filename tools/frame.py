"""The page as the picture tools drive it: in its new frame (?shell=2), where a control is shown once its place, its
sample or its group is open. Every tool opens those the way a person does."""

READY = "typeof S!=='undefined' && document.querySelectorAll('#list .row').length>{n} && window.SHELL && SHELL.ready"


def url(base):
    return base + ("&" if "?" in base else "?") + "shell=2"


def settle(page, rows=10):
    page.wait_for_function(READY.format(n=rows))


def place(page, name, line=None):
    """library, sketches, mashup, import, check or settings; and a line of its pane (Y is Scout)"""
    page.click(f"#shtop [data-sh={name}]")
    if line:
        page.click(f".sh-pane [data-shsub={line}]")
    page.wait_for_timeout(400)


def view(page, name):
    """List, Songs, Crate or Map"""
    if not page.is_visible("[data-sh=view]"):
        place(page, "library")
    page.click("[data-sh=view]")
    page.click(f".sh-menu button:has-text('{name}')")
    page.wait_for_timeout(400)


def category(page, name="", add=False):
    page.locator(f'#cats [data-v="{name}"]').click(modifiers=["Meta"] if add else [])


def group(page, name):
    """make, send or details of the open sample"""
    b = page.locator(f"[data-shgr={name}]")
    if b.get_attribute("aria-expanded") != "true":
        b.click()
    page.wait_for_timeout(200)


def tool(page, button):
    """a tool of the open sample: #edopen, #padsopen, #chordsopen, #midiopen, #kitaround"""
    if not page.is_visible(button):
        group(page, "make")
    page.click(button)


def sketch(page, shown=True):
    if page.evaluate("!!SK.open") != shown:
        page.click("#skbtn")
        page.wait_for_timeout(300)
