// The site's few moving parts: clips and sounds that play when pressed, explained words, copying, and search in the browser.
const $$ = (s, e = document) => [...e.querySelectorAll(s)];

// a clip plays once, with its sound, when asked; the same button stops it. Only one thing sounds at a time
$$('[data-clip]').forEach(b => {
  const v = b.closest('.clip').querySelector('video'), t = b.querySelector('.t'), s = b.parentNode.querySelector('.s');
  const show = () => { const on = !v.paused && !v.ended; b.classList.toggle('on', on); t.textContent = on ? 'Stop' : v.currentTime ? 'Play again' : 'Play the clip'; s.hidden = on; };
  b.onclick = () => { if (!v.paused) { v.pause(); return; } hush(); $$('.clip video').forEach(o => o !== v && o.pause()); if (v.ended) v.currentTime = 0; v.controls = true; v.play(); };   // (its own controls from then on: the volume, the whole screen)
  ['play', 'pause', 'ended'].forEach(e => v.addEventListener(e, show));
});

// the introduction on the home page: the button goes away while it plays, and comes back with the first picture when it is over
$$('[data-film]').forEach(b => {
  const v = b.parentNode.querySelector('video');
  b.onclick = () => { hush(); b.hidden = true; v.controls = true; v.play().then(() => v.focus(), () => { b.hidden = false; v.controls = false; }); };
  v.addEventListener('ended', () => { b.hidden = false; v.controls = false; v.load(); });
});

// sounds: one at a time; within one comparison the next goes on from the same place when the two are as long, so only the difference changes
let now = null;
const at = (b, x) => b.style.setProperty('--p', x);   // (how far it is: each look draws it its own way)
// (loaded whole before it plays, so that it can go on from any moment on any server; opened from a folder, as it is)
const audio = b => b._a || (b._a = Object.assign(new Audio(), { preload: 'auto' }));
const load = b => b._l || (b._l = fetch(b.dataset.sound).then(r => r.blob()).then(URL.createObjectURL, () => b.dataset.sound).then(u => new Promise(done => { const a = audio(b); a.addEventListener('loadedmetadata', done, { once: true }); a.addEventListener('error', done, { once: true }); a.src = u; })));
function hush() { if (!now) return; const b = now; now = null; audio(b).pause(); b.classList.remove('on'); b.removeAttribute('aria-pressed'); }
$$('.play').forEach(b => {
  b.onclick = () => {
    const was = now, a = audio(b), from = was && was !== b && was.closest('.compare') === b.closest('.compare') ? audio(was) : null;
    hush(); $$('.clip video').forEach(v => v.pause());
    if (was === b) { a.currentTime = 0; at(b, 0); return; }
    const go = () => { a.currentTime = from && Math.abs(from.duration - a.duration) < .2 ? from.currentTime : 0; a.play().catch(() => now === b && hush()); };
    now = b; b.classList.add('on'); b.setAttribute('aria-pressed', 'true');
    load(b).then(() => now === b && go());
    a.onended = () => { if (now === b) hush(); at(b, 0); };
    const draw = () => { if (now !== b) return; at(b, a.currentTime / (a.duration || 1)); requestAnimationFrame(draw); };
    draw();
  };
});

// explained words: hover or focus shows them (site.css); a tap does too, Escape puts them away; never past the window's edge
$$('.term').forEach(t => {
  const b = t.querySelector('button'), tip = t.querySelector('[role=tooltip]');
  const fit = () => { t.classList.remove('shut'); tip.style.marginLeft = 0; const r = tip.getBoundingClientRect(), w = document.documentElement.clientWidth; tip.style.marginLeft = r.left < 10 ? 10 - r.left + 'px' : r.right > w - 10 ? w - 10 - r.right + 'px' : 0; };
  ['pointerenter', 'focusin'].forEach(e => t.addEventListener(e, fit));
  b.onclick = () => { t.classList.toggle('open'); fit(); };
  t.addEventListener('keydown', e => { if (e.key === 'Escape') { t.classList.remove('open'); t.classList.add('shut'); } });
  t.addEventListener('focusout', () => t.classList.remove('open'));
});

$$('[data-copy]').forEach(b => b.onclick = async () => { await navigator.clipboard.writeText(document.querySelector(b.dataset.copy).textContent); b.textContent = 'Copied'; setTimeout(() => b.textContent = 'Copy', 2000); });

// where you are on the page
const links = new Map($$('.toc a').map(a => [a.hash.slice(1), a]));
if (links.size) { const seen = new IntersectionObserver(l => l.forEach(e => { if (e.isIntersecting) { links.forEach(a => a.classList.remove('here')); links.get(e.target.id)?.classList.add('here'); } }), { rootMargin: '-80px 0px -70% 0px' }); links.forEach((a, id) => { const h = document.getElementById(id); if (h) seen.observe(h); }); }
// a link into a folded part opens it
const unfold = () => { const d = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)))?.closest('details'); if (d) d.open = true; };
addEventListener('hashchange', unfold); unfold();

// search: the index made when the site is built, read only when you search (Pagefind); nothing leaves the browser
const box = document.getElementById('site-search'), q = box.querySelector('input'), list = box.querySelector('ol'), said = box.querySelector('p');
let engine = null, turn = 0;
const find = async () => {
  const mine = ++turn, text = q.value.trim();
  if (!text) { list.replaceChildren(); said.textContent = ''; return; }
  try { engine ||= await import('./pagefind/pagefind.js'); } catch (e) { said.textContent = 'Search works once the site is online.'; return; }
  const r = await engine.debouncedSearch(text, {}, 120); if (!r || mine !== turn) return;
  const hits = await Promise.all(r.results.slice(0, 6).map(x => x.data())); if (mine !== turn) return;
  list.innerHTML = hits.flatMap(h => (h.sub_results.length ? h.sub_results.slice(0, 4) : [h]).map(s => `<li><a href="${s.url}"><b>${s.title === h.meta.title ? s.title : `${h.meta.title}: ${s.title}`}</b><span>${s.excerpt}</span></a></li>`)).join('');
  said.textContent = hits.length ? '' : `Nothing about “${text}”. Try another word, such as the name of a button.`;
};
const open = () => { box.showModal(); q.select(); };
document.querySelector('[data-find]').onclick = open; q.oninput = find; box.querySelector('form').onsubmit = e => { if (e.submitter === null || document.activeElement === q) { const a = list.querySelector('a'); if (a) { e.preventDefault(); a.click(); } } };
box.addEventListener('click', e => { if (e.target === box || e.target.closest('a')) box.close(); });
q.addEventListener('keydown', e => { if (e.key === 'Escape') { e.preventDefault(); box.close(); } });   // (a search field would only empty itself)
addEventListener('keydown', e => { if (e.key === '/' && !box.open && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) { e.preventDefault(); open(); } });
