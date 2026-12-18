// Blue Water Outlook map sandbox page (bwoweather.com/sandbox). WordPress loads this file from GitHub Pages.
(() => {
  const CSS = "\n.bwo-sb{--navy:#0d4280;--teal:#007d97;--ink:#1f2d3d;--mut:#5a6b80;--line:#d6dee8;max-width:1280px;margin:0 auto;padding:8px 16px 32px;color:var(--ink);font:16px/1.5 Inter,system-ui,-apple-system,\"Segoe UI\",sans-serif}\n.bwo-sb *{box-sizing:border-box}\n.bwo-sb [hidden]{display:none!important}  /* themes such as Divi force sections to stay visible */\n.bwo-sb header{border-top:5px solid var(--navy);padding:18px 0 12px}\n.bwo-sb .sb-brand{margin:0 0 4px;padding:0;font-size:16px;line-height:1.3;font-weight:700;color:var(--teal)}\n.bwo-sb h2{margin:0;font-size:clamp(24px,3vw,32px);line-height:1.2;color:var(--navy);font-weight:700}\n.bwo-sb h3{margin:28px 0 12px;font-size:20px;color:var(--navy);font-weight:700}\n.bwo-sb .sb-group{grid-column:1/-1;margin:14px 0 0;padding:14px 0 0;border-top:1px solid var(--line);font-size:18px;line-height:1.3;color:var(--navy);font-weight:700}\n.bwo-sb .sb-status{margin:6px 0 0;color:var(--mut);font-size:15px}\n.bwo-sb button{font:600 14px/1 inherit;font-family:inherit;min-height:40px;padding:0 14px;border:1px solid var(--line);border-radius:6px;background:#fff;color:var(--navy);cursor:pointer}\n.bwo-sb button:hover{border-color:var(--navy)}\n.bwo-sb button:focus-visible{outline:3px solid #2f8fe0;outline-offset:2px}\n.bwo-sb button.sb-main,.bwo-sb .sb-tabs button[aria-pressed=true]{background:var(--navy);border-color:var(--navy);color:#fff}\n.bwo-sb .sb-tabs{display:flex;flex-wrap:wrap;gap:8px}\n.bwo-sb .sb-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:18px}\n.bwo-sb .sb-card{margin:0;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:#fff;display:flex;flex-direction:column}\n.bwo-sb figcaption{padding:12px 14px;font-weight:700;font-size:16px;line-height:1.3;color:var(--ink);text-align:left}\n.bwo-sb .sb-thumb{display:block;width:100%;padding:0;border:0;border-block:1px solid var(--line);border-radius:0;background:#f1f4f7;aspect-ratio:16/9;cursor:zoom-in}\n.bwo-sb .sb-thumb img{display:block;width:100%;height:100%;object-fit:contain}\n.bwo-sb .sb-row{display:flex;gap:8px;padding:12px 14px 8px}\n.bwo-sb .sb-row button{min-height:30px;padding:0 10px;font-size:12px;border-radius:5px}\n.bwo-sb .sb-src{margin:0;padding:0 14px 12px;font-size:12px;color:var(--mut)}\n.bwo-sb .sb-late{color:#a03a12;font-weight:600}\n.bwo-sb .sb-none .sb-row{visibility:hidden}\n.bwo-sb .sb-none .sb-thumb{pointer-events:none;color:var(--mut);font-weight:500}\n.bwo-sb .sb-box{width:min(96vw,1700px);max-width:none;max-height:96vh;padding:0;border:0;border-radius:8px;background:#fff;color:var(--ink);overflow:auto}\n.bwo-sb .sb-box::backdrop{background:rgba(10,25,45,.78)}\n.bwo-sb .sb-bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;padding:10px 14px}\n.bwo-sb .sb-bar span{display:flex;flex-wrap:wrap;gap:8px}\n.bwo-sb .sb-box img{display:block;width:100%;max-height:calc(96vh - 100px);object-fit:contain}\n.bwo-sb .sb-msg{margin:0;padding:6px 14px 10px;font-size:13px;color:var(--mut);min-height:34px}\n\n@media (min-width:700px){.bwo-sb .sb-two{grid-template-columns:1fr 1fr}}\n.bwo-sb .sb-head{display:flex;flex-wrap:wrap;align-items:center;gap:14px;margin:28px 0 12px}\n.bwo-sb .sb-head h3{margin:0}\n.bwo-sb .sb-play{display:flex;flex-wrap:wrap;gap:14px;align-items:center;padding:0 14px 10px}\n.bwo-sb .sb-play [data-act=toggle]{min-width:84px}\n.bwo-sb .sb-play:not([hidden])~img{max-height:calc(96vh - 160px);cursor:pointer}\n.bwo-sb .sb-play label{font-size:14px;color:var(--mut)}\n.bwo-sb .sb-play select{font:inherit;font-size:14px;min-height:40px;padding:0 8px;border:1px solid var(--line);border-radius:6px;background:#fff;color:var(--ink)}\n.bwo-sb .sb-dots{display:flex;flex-wrap:wrap;gap:6px}\n.bwo-sb .sb-dots button{min-height:32px;min-width:44px;padding:0 10px;font-size:13px}\n.bwo-sb .sb-dots button[aria-pressed=true]{background:var(--navy);border-color:var(--navy);color:#fff}\n";
  const HTML = "  <header>\n    <p class=\"sb-brand\">Blue Water Outlook<\/p>\n    <h2>Weather, Water and Climate Maps<\/h2>\n    <p class=\"sb-status\" role=\"status\">Loading maps...<\/p>\n  <\/header>\n  <nav class=\"sb-tabs\" aria-label=\"Map groups\"><\/nav>\n  <div class=\"sb-maps\"><\/div>\n  <dialog class=\"sb-box\" aria-label=\"Enlarged map\">\n    <div class=\"sb-bar\"><strong><\/strong>\n      <span><button type=\"button\" data-act=\"prev\">Previous<\/button><button type=\"button\" data-act=\"next\">Next<\/button><button type=\"button\" class=\"sb-main\" data-act=\"pptx\" hidden>Save for PowerPoint<\/button><button type=\"button\" data-act=\"mp4\" hidden>Save video<\/button><button type=\"button\" class=\"sb-main\" data-act=\"save\">Save image<\/button><button type=\"button\" data-act=\"close\">Close<\/button><\/span><\/div>\n    <div class=\"sb-play\" hidden><button type=\"button\" class=\"sb-main\" data-act=\"toggle\">Stop<\/button><label>Speed <select><option value=\"1200\">Slow<\/option><option value=\"750\" selected>Normal<\/option><option value=\"400\">Fast<\/option><\/select><\/label><span class=\"sb-dots\"><\/span><\/div>\n    <img alt=\"\">\n    <p class=\"sb-msg\" role=\"status\"><\/p>\n  <\/dialog>\n";
  const root = document.querySelector('.bwo-sb'); if (!root || root.dataset.ready) return; root.dataset.ready = '1';
  const base = root.dataset.base || 'https://raw.githubusercontent.com/johnbwoweather-lgtm/Weather-Summary/sandbox-maps/';
  const style = document.createElement('style'); style.textContent = CSS; document.head.append(style); root.innerHTML = HTML;
  const box = root.querySelector('dialog');
  const nav = root.querySelector('.sb-tabs'), area = root.querySelector('.sb-maps'), note = root.querySelector('.sb-status'), msg = box.querySelector('.sb-msg');
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const button = (text, act, cls) => { const b = el('button', cls, text); b.type = 'button'; b.onclick = act; return b; };
  const play = box.querySelector('.sb-play'), dots = box.querySelector('.sb-dots'), toggle = box.querySelector('[data-act=toggle]'), speed = box.querySelector('select');
  let loops = [], reel = null, timer = 0;
  let maps = [], current = '', at = 0, stamp = 0;
  const url = m => (m.url || base + m.key + '.png') + '?t=' + stamp;         // m.url: a live picture on another organization's site
  const open = () => maps.filter(m => !m.missing && (!current ? !m.copy : m.section === current));

  function pick(name) {
    current = name;
    nav.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.tab === name));
    area.querySelectorAll('.sb-sec').forEach(s => { s.hidden = !!name && s.dataset.sec !== name; });
    area.querySelectorAll('[data-copy="1"]').forEach(c => { c.hidden = !name; });
  }
  // ---- loops
  const day = m => { const x = /^(\w{3})\w*, \w+ (\d+)/.exec(m.title); const y = /days? (?:1\u2013)?(\d)$/.exec(m.title); return x ? x[1] + ' ' + x[2] : y ? 'Day ' + y[1] : m.title; };
  function frame(i) {
    reel.i = (i + reel.list.length) % reel.list.length; const m = reel.list[reel.i], im = box.querySelector('img');
    im.src = reel.pics[reel.i].src; im.alt = m.title + ' map'; box.querySelector('strong').textContent = reel.loop.title;
    dots.querySelectorAll('button').forEach((b, k) => b.setAttribute('aria-pressed', k === reel.i));
  }
  function run(on) {
    clearTimeout(timer); if (!reel) return; reel.on = on; toggle.textContent = on ? 'Stop' : 'Start';
    if (on) timer = setTimeout(() => { frame(reel.i + 1); run(true); }, +speed.value * (reel.i === reel.list.length - 1 ? 2 : 1));
  }
  function stopLoop() { clearTimeout(timer); reel = null; play.hidden = true; extras([]); box.querySelector('[data-act=save]').textContent = 'Save image'; }
  function extras(files) {                // loops can also be saved as a video or a PowerPoint slide, both with controls
    ['pptx', 'mp4'].forEach(x => { box.querySelector('[data-act=' + x + ']').hidden = !files.includes(x); });
    box.querySelector('[data-act=save]').classList.toggle('sb-main', !files.includes('pptx'));
  }
  async function buildLoop(loop) {
    const list = loop.frames.map(k => maps.find(m => m.key === k && !m.copy)).filter(Boolean);
    note.textContent = 'Building the loop...';
    const pics = await Promise.all(list.map(m => new Promise(ok => { const im = new Image(); im.onload = () => ok(im); im.onerror = () => ok(null); im.src = url(m); })));
    const good = list.map((m, i) => [m, pics[i]]).filter(x => x[1]);
    if (good.length < 2) { note.textContent = 'The loop could not be built right now. Please try again in a few minutes.'; return; }
    reel = {loop, list: good.map(x => x[0]), pics: good.map(x => x[1]), i: 0, on: true};
    dots.replaceChildren(...reel.list.map((m, i) => button(day(m), () => { run(false); frame(i); })));
    play.hidden = false; msg.textContent = ''; box.querySelector('[data-act=save]').textContent = (loop.files || []).length > 1 ? 'Save GIF' : 'Save loop'; extras(loop.files || []); note.textContent = 'Select a map to enlarge it.';
    frame(0); if (!box.open) box.showModal(); run(!matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function show(m) {
    stopLoop();
    at = open().indexOf(m); const im = box.querySelector('img');
    im.src = url(m); im.alt = m.title + ' map'; box.querySelector('strong').textContent = m.title; msg.textContent = '';
    if (m.url) box.querySelector('[data-act=save]').textContent = 'Open original';
    if (!box.open) box.showModal();
  }
  const step = n => { if (reel) { run(false); frame(reel.i + n); return; } const l = open(); show(l[(at + n + l.length) % l.length]); };
  async function save(m, say, ext) {
    say.textContent = 'Saving ' + m.title + '...';
    try {
      const r = await fetch(ext ? base + m.key + '.' + ext + '?t=' + stamp : url(m)); if (!r.ok) throw 0;
      const a = el('a'); a.href = URL.createObjectURL(await r.blob());
      a.download = 'Blue Water Outlook ' + m.title.replace(/\u2013/g, '-').replace(/[^A-Za-z0-9 -]+/g, ' ').replace(/\s+/g, ' ') + ' ' + new Date().toLocaleDateString('en-CA') + '.' + (ext || 'png');
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      say.textContent = m.title + ' saved.';
    } catch (e) { say.textContent = 'That map could not be saved. Enlarge it, then right-click and choose Save image.'; }
  }
  function card(m) {
    const f = el('figure', 'sb-card'), im = el('img'), th = button('', () => show(m), 'sb-thumb'), row = el('div', 'sb-row'), src = el('p', 'sb-src', 'Source: ' + (m.site ? '' : m.source));
    if (m.site) { const a = el('a', '', m.source); a.href = m.site; a.target = '_blank'; a.rel = 'noopener'; src.append(a, ' \u00b7 Live from their site'); }
    im.loading = 'lazy'; im.alt = m.title + ' map'; th.setAttribute('aria-label', 'Enlarge ' + m.title); th.append(im);
    im.onerror = () => { m.missing = true; f.classList.add('sb-none'); im.alt = 'Map not available right now'; };
    im.onload = () => { m.missing = false; f.classList.remove('sb-none'); };
    im.src = url(m);
    if (m.updated) {
      const d = new Date(m.updated), late = Date.now() - d > 20 * 36e5;
      src.append(el('span', late ? 'sb-late' : '', (late ? ' \u00b7 Not updated since ' : ' \u00b7 Built ') + d.toLocaleString('en-US', {month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'America/Chicago'}) + ' CT'));
    }
    row.append(button('Enlarge', () => show(m)), m.url ? button('Open original', () => window.open(m.url, '_blank', 'noopener'), 'sb-main') : button('Save image', () => save(m, note), 'sb-main'));
    f.append(el('figcaption', '', m.title), th, row, src); return f;
  }
  // The WordPress page can hold a second, unfilled copy of the map block; remove its leftover "Loading maps..." text.
  function tidy() {
    document.querySelectorAll('.bwo-sb').forEach(b => { if (b !== root && !b.dataset.ready) b.remove(); });
    [...(root.parentNode ? root.parentNode.childNodes : [])].forEach(n => { if (n !== root && n.textContent.trim() === 'Loading maps...') n.remove(); });
  }
  async function load() {
    tidy();
    stamp = Math.floor(Date.now() / 3e5);
    let s;
    try { const r = await fetch(base + 'status.json?t=' + stamp); if (!r.ok) throw 0; s = await r.json(); }
    catch (e) { if (!maps.length) note.textContent = 'The maps could not be loaded. Please try again in a few minutes.'; return; }
    maps = Object.entries(s.maps).flatMap(([key, m]) => [{key, ...m}, ...(m.also || []).map(x => ({key, ...m, section: x, copy: true}))]);
    maps = [...maps.filter(m => !m.group), ...maps.filter(m => m.group)];      // grouped maps go below the rest of their tab
    loops = s.loops || [];
    const names = [...new Set(maps.map(m => m.section))];
    nav.replaceChildren(...['', ...names].map(n => { const b = button(n || 'All maps', () => pick(n)); b.dataset.tab = n; return b; }));
    area.replaceChildren(...names.map(n => {
      const sec = el('section', 'sb-sec'), g = el('div', 'sb-grid' + ((s.columns || {})[n] === 2 ? ' sb-two' : '')); sec.dataset.sec = n;
      let under = ''; g.append(...maps.filter(m => m.section === n).flatMap(m => { const c = card(m); c.dataset.copy = m.copy ? 1 : ''; const h = m.group && m.group !== under ? [el('h4', 'sb-group', under = m.group)] : []; return [...h, c]; })); const head = el('div', 'sb-head'); head.append(el('h3', '', n));
      loops.filter(l => l.section === n).forEach(l => head.append(button(l.button || 'Build loop', () => buildLoop(l), 'sb-main')));
      sec.append(head, g); return sec;
    }));
    tidy(); note.textContent = 'Select a map to enlarge it.'; pick(names.includes(current) ? current : '');
  }
  box.querySelector('[data-act=prev]').onclick = () => step(-1);
  box.querySelector('[data-act=next]').onclick = () => step(1);
  box.querySelector('[data-act=save]').onclick = () => reel ? save(reel.loop, msg, 'gif') : open()[at].url ? window.open(open()[at].url, '_blank', 'noopener') : save(open()[at], msg);
  toggle.onclick = () => run(!reel.on);
  ['pptx', 'mp4'].forEach(x => { box.querySelector('[data-act=' + x + ']').onclick = () => { if (reel) save(reel.loop, msg, x); }; });
  box.querySelector('img').onclick = () => { if (reel) run(!reel.on); };       // clicking the map also stops or starts a loop
  speed.onchange = () => { if (reel && reel.on) run(true); };
  box.addEventListener('close', stopLoop);
  box.querySelector('[data-act=close]').onclick = () => box.close();
  box.onclick = e => { if (e.target === box) box.close(); };
  box.onkeydown = e => { if (e.key === 'ArrowRight') step(1); if (e.key === 'ArrowLeft') step(-1); };
  load(); setInterval(() => { if (!box.open) load(); }, 18e5);
})();
