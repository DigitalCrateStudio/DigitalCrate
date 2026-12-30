// Home only. Every loop starts from the same clock, including after an edit.
(() => {
  const $ = s => document.querySelector(s);
  const box = $('#remix'), rack = $('#rack'), film = $('.film video');
  const guide = $('.rack-guide video'), watch = $('[data-film]');
  const mix = $('[data-mix]'), beat = $('[data-beat]'), run = $('[data-run]');
  const edit = $('[data-edit]'), solo = $('[data-solo]'), playBeat = $('[data-playbeat]');
  const status = $('[data-status]'), preview = $('[data-break]'), swing = $('#rack input');
  const rows = [...box.querySelectorAll('.rm-part')];
  const cache = new Map(), bar = 240 / 128;
  const pressed = b => b.getAttribute('aria-pressed') === 'true';
  const set = (b, v) => b.setAttribute('aria-pressed', String(v));
  const names = ['Kick', 'Snare', 'Hi-hat'], colors = ['#ff7265', '#ffda72', '#8fe4ef'];
  const softMode = $('[data-softmode]');
  softMode.onclick = () => set(softMode,!pressed(softMode));
  const narrow = matchMedia('(max-width:650px)');
  const grid = $('.rack-grid');
  let ctx, bus, kit, channels = [], clock = 0, active = false;
  let revision = 0, frame = 0, pattern, sample, sampleID = 0;
  const audio = () => {
    if (!ctx) {
      ctx = new AudioContext();
      bus = ctx.createDynamicsCompressor();
      bus.threshold.value = -2;
      bus.knee.value = 1;
      bus.ratio.value = 16;
      bus.attack.value = .002;
      bus.release.value = .09;
      bus.connect(ctx.destination);
    }
    return ctx.resume();
  };
  // Lazy local bundles also work when the preview is opened directly from Finder.
  function load(name) {
    if (!cache.has(name)) {
      const job = new Promise((resolve,reject) => {
        const tag = document.createElement('script');
        tag.src = box.dataset[name];
        tag.onload = () => { tag.remove(); resolve(tag.parts); };
        tag.onerror = () => { tag.remove(); reject(Error(name)); };
        document.head.append(tag);
      }).then(items => Promise.all(items.map(s => {
        const raw = atob(s), bytes = new Uint8Array(raw.length);
        for (let j=0;j<raw.length;j++) bytes[j] = raw.charCodeAt(j);
        return ctx.decodeAudioData(bytes.buffer);
      }))).catch(e => { cache.delete(name); throw e; });
      cache.set(name, job);
    }
    return cache.get(name);
  }
  function shape(i, data) {
    const x = data.getChannelData(0), values = [];
    for (let j = 0; j < 70; j++) {
      let peak = 0;
      for (let k = Math.floor(j*x.length/70); k < (j+1)*x.length/70; k+=3)
        peak = Math.max(peak, Math.abs(x[k]));
      values.push(peak);
    }
    draw(i, values);
  }
  function draw(i, values) {
    const peak = Math.max(.001,...values);
    rows[i].querySelector('path').setAttribute('d',values.map((v,j) => {
      const h = 1 + Math.round(17 * Math.pow(v/peak,.73));
      return 'M'+(4*j+2)+' '+(20-h)+'v'+2*h;
    }).join(''));
  }
  function fill() {
    pattern = [[0,7,10],[4,12],[2,6,10,14]].map(list =>
      Array.from({length:16},(_,j) => list.includes(j) ? 1 : 0));
    [3,9,15].forEach(j => pattern[2][j] = .48);
    pattern[1][9] = .22;
    swing.value = 15;
    $('#rack output').textContent = '15%';
  }
  // A four-bar buffer lets alternate takes ring across the end of each bar.
  function makeBeat() {
    const rate = ctx.sampleRate, count = Math.round(4*bar*rate);
    const data = ctx.createBuffer(1,count,rate), out = data.getChannelData(0);
    pattern.forEach((line,i) => {
      let take = 0;
      for (let step = 0; step < 64; step++) {
        const power = line[step%16];
        if (!power) continue;
        const hit = kit[2*i + take++%2].getChannelData(0);
        const start = Math.round((step + (step%2 ? +swing.value/100 : 0))*bar*rate/16);
        for (let k = 0; k < hit.length; k++) out[(start+k)%count] += hit[k]*power;
      }
    });
    return data;
  }
  const audible = i => pressed(solo) ? i===1 : pressed(rows[i]);
  function gains() {
    channels.forEach(({vol},i) => vol.gain.setTargetAtTime(audible(i)?1:0,ctx.currentTime,.007));
    $('[data-all]').textContent = rows.every(pressed) ? 'Keys only' : 'Add all';
  }
  function retire(ch,t) {
    ch.vol.gain.setTargetAtTime(0,t,.005);
    ch.src.stop(t+.04);
  }
  function voice(buffer,i,t) {
    const src = ctx.createBufferSource(), vol = ctx.createGain();
    src.loop = true; src.buffer = buffer; src.connect(vol).connect(bus);
    vol.gain.value = 0; vol.gain.setTargetAtTime(audible(i)?1:0,t,.005);
    src.start(t,Math.max(0,t-clock) % buffer.duration);
    return {src,vol};
  }
  function paint() {
    if (!active) return;
    const phase = Math.max(0,ctx.currentTime-clock)/bar;
    box.style.setProperty('--cursor',phase%4*25+'%');
    if (!rack.hidden) {
      const col = beat.value==='edit' && audible(1) ? Math.floor(phase*16)%16 : -1;
      if (grid.dataset.col !== String(col)) {
        grid.dataset.col = col;
        grid.querySelectorAll('[data-step]').forEach(b=>b.classList.toggle('playing',+b.dataset.step===col));
      }
    }
    frame = requestAnimationFrame(paint);
  }
  function stopSample() {
    ++sampleID;
    if (sample) sample.stop();
    sample = null; preview.textContent = 'Hear the original drums';
  }
  function stop() {
    ++revision; active = false; stopSample();
    cancelAnimationFrame(frame);
    channels.forEach(ch => retire(ch,ctx.currentTime)); channels = [];
    run.textContent = 'Play loop'; playBeat.textContent = 'Play my beat';
    box.style.removeProperty('--cursor'); status.textContent = '';
    grid.querySelectorAll('.playing').forEach(b=>b.classList.remove('playing'));
    grid.dataset.col = '';
  }
  function fail() { stop(); status.textContent = 'Couldn’t load the sounds. Press play to retry.'; }
  async function update() {
    if (!active) return;
    const id = ++revision;
    const custom = beat.value==='edit';
    status.textContent = 'Loading sounds…';
    try {
      const [_, layers, hits] = await Promise.all([audio(),load(mix.value),custom?load('kit'):null]);
      if (revision!==id) return;
      if (hits) kit = hits;
      const buffers = [layers[0],custom?makeBeat():layers[beat.value==='four'?4:1],layers[2],layers[3]];
      if (custom) shape(1,buffers[1]);
      const t = ctx.currentTime+.025;
      if (!channels.length) clock = t;
      channels = buffers.map((buffer,i)=>{
        const old = channels[i];
        if (old && old.src.buffer === buffer) return old;
        if (old) retire(old,t);
        return voice(buffer,i,t);
      });
      status.textContent = ''; run.textContent = 'Stop';
      playBeat.textContent = custom?'Stop':'Play my beat';
      cancelAnimationFrame(frame); paint();
    } catch(e) { if (id===revision) fail(); }
  }
  function start() {
    film.pause(); guide.pause(); stopSample();
    if (!rows.some(pressed)) set(rows[0],true);
    active = true; run.textContent = 'Stop'; update();
  }
  function custom() {
    beat.value = 'edit'; set(rows[1],true); gains();
    if (!active) {
      const peaks = pattern[0].map((_,j)=>Math.max(...pattern.map(line=>line[j])));
      draw(1,Array.from({length:70},(_,i)=>peaks[Math.floor(i*64/70)%16]));
    }
    update();
  }
  async function listen(n,level=1) {
    const original = n===6;
    if (original && sample?.original) {stopSample();return;}
    if (original) stop(); else stopSample();
    film.pause(); guide.pause();
    const id = ++sampleID;
    try {
      await audio(); const hits = await load('kit');
      if (id!==sampleID) return;
      const src = ctx.createBufferSource(); src.buffer = hits[n];
      const gain=ctx.createGain(); gain.gain.value=level; src.connect(gain).connect(bus);
      src.original = original; sample = src;
      if (original) preview.textContent = 'Stop original';
      src.onended = () => {if (id===sampleID) {sample=null;preview.textContent='Hear the original drums';}};
      src.start();
    } catch(e) { if (id===sampleID) fail(); }
  }
  function renderGrid() {
    grid.replaceChildren(); grid.dataset.col = '';
    const width = narrow.matches?8:16;
    for (let offset=0;offset<16;offset+=width) {
      for (let i=-1;i<3;i++) {
        const line = document.createElement('div');
        line.className='rack-line';
        if (i<0) line.append(document.createElement('span'));
        else {
          line.style.setProperty('--hit',colors[i]);
          const pad = document.createElement('button'); pad.className='pad';
          pad.textContent=names[i]; pad.onclick=()=>listen(2*i);
          pad.setAttribute('aria-label','Hear '+names[i]); line.append(pad);
        }
        for (let j=offset;j<offset+width;j++) {
          if (i<0) {
            const count=document.createElement('span');
            count.textContent=j%4?'·':String(1+j/4);line.append(count);continue;
          }
          const cell=document.createElement('button');
          cell.dataset.step=j;
          const display=()=>{
            const value=pattern[i][j], soft=value>0&&value<1;
            set(cell,value!==0);cell.dataset.soft=String(soft);
            cell.setAttribute('aria-label',names[i]+', step '+(j+1)+(soft?', soft':''));
          };
          cell.onclick=e=>{
            const old=pattern[i][j];
            pattern[i][j]=(e.shiftKey||pressed(softMode))?(old>0&&old<1?1:.45):(old?0:1);
            display();custom();
            if (!active && pattern[i][j]) listen(2*i,pattern[i][j]);
          };
          display();line.append(cell);
        }
        grid.append(line);
      }
    }
  }
  function openRack(show) {
    rack.hidden=!show;
    if (!show) {
      guide.pause();
      stopSample();
      if (pressed(solo)) {set(solo,false);gains();}
    }
    edit.setAttribute('aria-expanded',String(show));
    edit.textContent=show?'Hide grid':'Edit beat';
    if (show) {
      if (!grid.children.length) renderGrid();
      rack.scrollIntoView({block:'nearest'});
    }
  }
  run.onclick = ()=>active?stop():start();
  film.addEventListener('play',()=>{guide.pause();stop();});
  guide.addEventListener('play',()=>{film.pause();stop();});
  $('.rack-guide').addEventListener('toggle',e=>{if(!e.target.open) guide.pause();});
  rows.forEach(row=>row.onclick=()=>{
    set(solo,false);set(row,!pressed(row));gains();
    if (!rows.some(pressed)) stop();
  });
  $('[data-all]').onclick=()=>{
    const full=rows.every(pressed);set(solo,false);
    rows.forEach((r,i)=>set(r,!full||i===0));gains();
  };
  beat.onchange=()=>{
    if (beat.value==='edit') {openRack(true);custom();return;}
    previewMix();
    set(rows[1],true);gains();update();
  };
  const liftPoster = film.poster;
  function previewMix() {
    const bloom = mix.value==='bloom';
    film.poster = bloom ? box.dataset.bloomPoster : liftPoster;
    const peaks = JSON.parse(bloom ? box.dataset.bloomPeaks : box.dataset.peaks);
    [0,beat.value==='four'?4:1,2,3].forEach((k,i)=>{if (i!==1 || beat.value!=='edit') draw(i,peaks[k]);});
  }
  mix.onchange=()=>{
    film.pause();
    previewMix();
    if (mix.value==='bloom') film.src=box.dataset.bloomFilm;
    else film.removeAttribute('src');
    film.controls=false; watch.hidden=false; film.load();
    update();
  };
  edit.onclick=()=>openRack(rack.hidden);
  preview.onclick=()=>listen(6);
  playBeat.onclick=()=>{
    if (active&&beat.value==='edit') {stop();return;}
    custom(); if (!active) start();
  };
  solo.onclick=()=>{set(solo,!pressed(solo));set(rows[1],true);gains();};
  $('[data-reset]').onclick=()=>{set(softMode,false);fill();renderGrid();custom();};
  swing.oninput=()=>{$('#rack output').textContent=swing.value+'%';custom();};
  addEventListener('pagehide',stop);
  document.addEventListener('visibilitychange',()=>{if (document.hidden) stop();});
  narrow.addEventListener('change',()=>{if (grid.children.length) renderGrid();});
  fill();
  mix.value='lift'; beat.value='broken';
  previewMix();
  box.hidden=false;
})();
