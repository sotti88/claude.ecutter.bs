/* timeline.js: Zeitleiste mit Wellenform, Schnitt-Spur, Effekt- und Text-Spuren */
'use strict';

const TL = { ROW: 30, rulerH: 26, cutH: 36, waveH: 70, pad: 220, dpr: window.devicePixelRatio || 1 };
const tlScroll = $('#tlScroll'), tlInner = $('#tlInner'), tlGutter = $('#tlGutter');
let L = {};          // Lanes
let phEl = null;     // Playhead

function buildLanes() {
  tlInner.innerHTML = '';
  const mk = (cls, h) => { const d = document.createElement('div'); d.className = 'lane ' + cls; d.style.height = h + 'px'; tlInner.appendChild(d); return d; };
  L.ruler = mk('ln-ruler', TL.rulerH); L.rc = document.createElement('canvas'); L.ruler.appendChild(L.rc);
  L.cut = mk('ln-cut', TL.cutH);
  L.wave = mk('ln-wave', TL.waveH); L.wc = document.createElement('canvas'); L.wave.appendChild(L.wc);
  L.shade = document.createElement('div'); L.wave.appendChild(L.shade);
  L.fx = mk('ln-fx', TL.ROW + 8);
  L.txt = mk('ln-txt', TL.ROW + 8);
  phEl = document.createElement('div'); phEl.className = 'playhead'; tlInner.appendChild(phEl);
  L.mark = document.createElement('div'); L.mark.className = 'marker-in'; L.mark.hidden = true; tlInner.appendChild(L.mark);

  // Seek per Zeiger auf Lineal + Wellenform
  for (const el of [L.ruler, L.wave]) {
    el.addEventListener('pointerdown', e => {
      if (e.target.closest('.cut,.sugg')) return;
      select(null);
      const move = ev => seek(clamp(xToT(ev.clientX), 0, dur()));
      move(e); el.setPointerCapture(e.pointerId);
      el.onpointermove = move; el.onpointerup = () => { el.onpointermove = null; el.onpointerup = null; };
    });
  }
  // Schnitt-Spur: ziehen = neues Stueck herausschneiden
  L.cut.addEventListener('pointerdown', e => {
    if (e.target.closest('.cut,.sugg')) return;
    const t0 = xToT(e.clientX); let moved = false;
    const ghost = document.createElement('div'); ghost.className = 'cut'; ghost.style.pointerEvents = 'none'; L.cut.appendChild(ghost);
    L.cut.setPointerCapture(e.pointerId);
    L.cut.onpointermove = ev => {
      moved = true; const t1 = xToT(ev.clientX);
      ghost.style.left = Math.min(t0, t1) * S.pxs + 'px'; ghost.style.width = Math.abs(t1 - t0) * S.pxs + 'px';
    };
    L.cut.onpointerup = ev => {
      L.cut.onpointermove = null; L.cut.onpointerup = null; ghost.remove();
      const t1 = xToT(ev.clientX);
      if (moved && Math.abs(t1 - t0) > 0.05) { const c = addCut(snapT(Math.min(t0, t1)), snapT(Math.max(t0, t1))); if (c) select('cut', c.id); }
      else { select(null); seek(clamp(t0, 0, dur())); }
    };
  });
  tlScroll.addEventListener('scroll', () => { tlGutter.scrollTop = tlScroll.scrollTop; drawCanvases(); });
  tlScroll.addEventListener('wheel', e => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    const t = xToT(e.clientX);
    setZoom(S.pxs * (e.deltaY < 0 ? 1.18 : 1 / 1.18), t, e.clientX);
  }, { passive: false });
}

const xToT = cx => (cx - tlInner.getBoundingClientRect().left) / S.pxs;
function snapT(t, ignoreId) {
  const cands = [0, dur(), S.t];
  const P_ = S.p;
  for (const a of [...P_.effects, ...P_.titles, ...P_.zooms]) if (a.id !== ignoreId) cands.push(a.start, a.end);
  for (const c of P_.cuts) if (c.id !== ignoreId) cands.push(c.s, c.e);
  const th = 8 / S.pxs;
  let best = t, bd = th;
  for (const c of cands) { const d = Math.abs(c - t); if (d < bd) { bd = d; best = c; } }
  return best;
}

function setZoom(pxs, anchorT, anchorX) {
  const vw = tlScroll.clientWidth;
  S.pxs = clamp(pxs, 3, 500);
  const v = Math.round(100 * Math.log(S.pxs / 3) / Math.log(500 / 3));
  $('#zRange').value = v;
  renderTimeline();
  if (anchorT !== undefined) {
    const left = tlInner.getBoundingClientRect().left - tlScroll.scrollLeft;   // Ursprung im Viewport
    tlScroll.scrollLeft = anchorT * S.pxs - (anchorX - tlScroll.getBoundingClientRect().left);
  }
  drawCanvases();
}
function fitZoom() { setZoom(clamp((tlScroll.clientWidth - 40) / Math.max(1, dur()), 3, 140)); }

/* ---- Zeilen-Packung */
function pack(items) {
  const rows = []; const out = new Map();
  for (const it of [...items].sort((a, b) => a.start - b.start)) {
    let r = rows.findIndex(end => end <= it.start + 0.001);
    if (r < 0) { r = rows.length; rows.push(0); }
    rows[r] = it.end; out.set(it.id, r);
  }
  return { rows: Math.max(1, rows.length), at: out };
}

const GROUP_CLS = { 'Text & Schlagworte': 'g0', 'Listen & Widgets': 'g1', 'Reels & Bilder': 'g2', 'Kamera & Look': 'g3' };

function clipEl(kind, it, row, cls, label) {
  const d = document.createElement('div');
  d.className = `clip ${cls}` + (S.sel && S.sel.id === it.id ? ' sel' : '');
  d.style.left = it.start * S.pxs + 'px'; d.style.width = Math.max(10, (it.end - it.start) * S.pxs) + 'px'; d.style.top = 4 + row * TL.ROW + 'px';
  d.innerHTML = `<i class="h l"></i><span>${esc(label)}</span><i class="h r"></i>`;
  d.title = label + ` (${fmt(it.start)} – ${fmt(it.end)})`;
  d.addEventListener('pointerdown', e => beginDrag(e, kind, it, e.target.classList.contains('h') ? (e.target.classList.contains('l') ? 'l' : 'r') : 'm'));
  d.addEventListener('dblclick', () => seek(it.start));
  return d;
}

function beginDrag(e, kind, it, mode) {
  e.stopPropagation(); e.preventDefault();
  const isCut = kind === 'cut';
  const k0 = isCut ? 's' : 'start', k1 = isCut ? 'e' : 'end';
  select(kind, it.id);
  pushHist('drag-' + it.id + Math.random());
  const t0 = xToT(e.clientX), a0 = it[k0], b0 = it[k1];
  const minLen = isCut ? 0.05 : 0.3;
  const move = ev => {
    const dt = xToT(ev.clientX) - t0;
    if (mode === 'm') {
      let a = a0 + dt; const len = b0 - a0;
      const sa = snapT(a, it.id), sb = snapT(a + len, it.id);
      a = Math.abs(sa - a) <= Math.abs(sb - (a + len)) ? sa : sb - len;
      a = clamp(a, 0, dur() - len); it[k0] = a; it[k1] = a + len;
    } else if (mode === 'l') it[k0] = clamp(snapT(a0 + dt, it.id), 0, b0 - minLen);
    else it[k1] = clamp(snapT(b0 + dt, it.id), a0 + minLen, dur());
    renderClips(); R.overlay(); R.top();
    if (S.tab === 'sel') refreshTimes();
  };
  const up = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); scheduleSave(); R.inspector(); };
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
}

/* ---- Zeichnen */
function renderClips() {
  const P_ = S.p;
  // Schnitt-Spur
  L.cut.querySelectorAll('.cut:not([style*="pointer-events"]),.sugg').forEach(n => n.remove());
  for (const c of P_.cuts) {
    const d = document.createElement('div');
    d.className = 'cut' + (S.sel && S.sel.id === c.id ? ' sel' : '');
    d.style.left = c.s * S.pxs + 'px'; d.style.width = Math.max(4, (c.e - c.s) * S.pxs) + 'px';
    d.innerHTML = `<i class="h l"></i><i class="h r"></i><span class="lab">${num(c.e - c.s, 2)} s</span>`;
    d.title = `Herausgeschnitten: ${fmt(c.s, 2)} – ${fmt(c.e, 2)} (Entf zum Wiederherstellen)`;
    d.addEventListener('pointerdown', e => beginDrag(e, 'cut', c, e.target.classList.contains('h') ? (e.target.classList.contains('l') ? 'l' : 'r') : 'm'));
    L.cut.appendChild(d);
  }
  for (const [i, s] of S.sugg.entries()) {
    const d = document.createElement('div');
    d.className = 'sugg'; d.style.left = s.s * S.pxs + 'px'; d.style.width = Math.max(4, (s.e - s.s) * S.pxs) + 'px';
    d.title = `Pause ${num(s.e - s.s, 2)} s: klicken zum Herausschneiden`;
    d.addEventListener('pointerdown', e => { e.stopPropagation(); S.sugg.splice(i, 1); addCut(s.s, s.e); renderSuggInfo(); });
    L.cut.appendChild(d);
  }
  // Schatten ueber der Wellenform
  L.shade.innerHTML = '';
  for (const c of mergedCuts()) {
    const d = document.createElement('div'); d.className = 'cutshade';
    d.style.left = c[0] * S.pxs + 'px'; d.style.width = (c[1] - c[0]) * S.pxs + 'px'; L.shade.appendChild(d);
  }
  // Effekte
  const pf = pack(P_.effects);
  L.fx.innerHTML = ''; L.fx.style.height = pf.rows * TL.ROW + 8 + 'px';
  for (const e of P_.effects) {
    const spec = S.catById[e.fx]; if (!spec) continue;
    L.fx.appendChild(clipEl('fx', e, pf.at.get(e.id), GROUP_CLS[spec.group] || 'g1', spec.label));
  }
  // Text + Zoom
  const tx = [...P_.titles.map(t => ({ ...t, _k: 'title' })), ...P_.zooms.map(z => ({ ...z, _k: 'zoom' }))];
  const pt = pack(tx);
  L.txt.innerHTML = ''; L.txt.style.height = pt.rows * TL.ROW + 8 + 'px';
  for (const t of P_.titles) L.txt.appendChild(clipEl('title', t, pt.at.get(t.id), 'k-title', 'Titel: ' + t.text.replace(/\*/g, '').replace(/\n/g, ' ')));
  for (const z of P_.zooms) L.txt.appendChild(clipEl('zoom', z, pt.at.get(z.id), 'k-zoom', `Zoom ${num(z.zoom, 2)}×`));
  renderGutter();
  updatePlayhead();
}

function renderGutter() {
  const rows = [['', TL.rulerH], ['Schnitt', TL.cutH], ['Ton', TL.waveH], ['Effekte', parseInt(L.fx.style.height)], ['Titel & Zoom', parseInt(L.txt.style.height)]];
  tlGutter.innerHTML = rows.map(([l, h]) => `<div style="height:${h}px">${l}</div>`).join('');
}

function renderTimeline() {
  if (!S.p) return;
  if (!L.ruler) buildLanes();
  tlInner.style.width = dur() * S.pxs + TL.pad + 'px';
  for (const l of [L.ruler, L.cut, L.wave, L.fx, L.txt]) l.style.width = dur() * S.pxs + TL.pad + 'px';
  L.mark.hidden = S.markIn == null; if (S.markIn != null) L.mark.style.left = S.markIn * S.pxs + 'px';
  renderClips();
  drawCanvases();
}

function sizeCanvas(c, h) {
  const w = tlScroll.clientWidth;
  if (c.width !== Math.round(w * TL.dpr) || c.height !== Math.round(h * TL.dpr)) {
    c.width = Math.round(w * TL.dpr); c.height = Math.round(h * TL.dpr); c.style.width = w + 'px'; c.style.height = h + 'px';
  }
  const g = c.getContext('2d'); g.setTransform(TL.dpr, 0, 0, TL.dpr, 0, 0); g.clearRect(0, 0, w, h);
  return g;
}

function drawCanvases() {
  if (!S.p || !L.ruler) return;
  const sl = tlScroll.scrollLeft, vw = tlScroll.clientWidth;
  // Lineal
  let g = sizeCanvas(L.rc, TL.rulerH);
  const steps = [0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];
  const step = steps.find(s => s * S.pxs >= 80) || 600;
  g.fillStyle = '#9a9aa4'; g.strokeStyle = 'rgba(255,255,255,.25)'; g.font = '10.5px Inter, sans-serif'; g.textBaseline = 'middle';
  const sub = step / (step >= 5 ? 5 : step >= 1 ? 4 : 2);
  for (let t = Math.floor(sl / S.pxs / sub) * sub; t * S.pxs < sl + vw; t += sub) {
    const x = Math.round(t * S.pxs - sl) + .5; if (t < 0) continue;
    const major = Math.abs(t / step - Math.round(t / step)) < 1e-6;
    g.beginPath(); g.moveTo(x, TL.rulerH); g.lineTo(x, TL.rulerH - (major ? 12 : 5)); g.stroke();
    if (major) g.fillText(fmt(t, step < 1 ? 1 : 0), x + 4, 9);
  }
  // Wellenform
  g = sizeCanvas(L.wc, TL.waveH);
  const w = S.wave;
  if (!w) { g.fillStyle = '#9a9aa4'; g.fillText('Wellenform wird berechnet …', 12, 20); return; }
  const mid = TL.waveH / 2, rate = w.rate, pk = w.peak;
  g.fillStyle = 'rgba(255,255,255,.07)'; g.fillRect(0, mid - .5, vw, 1);
  g.fillStyle = '#c9ccd6';
  for (let x = 0; x < vw; x++) {
    const t0 = (sl + x) / S.pxs; if (t0 > dur()) break;
    const i0 = Math.floor(t0 * rate), i1 = Math.max(i0 + 1, Math.floor((t0 + 1 / S.pxs) * rate));
    let m = 0; for (let i = i0; i < i1 && i < pk.length; i++) if (pk[i] > m) m = pk[i];
    const h = Math.pow(m / 255, 0.6) * (mid - 3);
    if (h > 0.3) g.fillRect(x, mid - h, 1, h * 2);
  }
}

function updatePlayhead() {
  if (!phEl) return;
  phEl.style.left = S.t * S.pxs + 'px';
  if (S.playing) {
    const x = S.t * S.pxs, sl = tlScroll.scrollLeft, vw = tlScroll.clientWidth;
    if (x < sl || x > sl + vw - 60) tlScroll.scrollLeft = Math.max(0, x - vw * 0.25);
  }
}

/* ---- Pausen-Vorschlaege (aus den Lautstaerke-Werten der Wellenform) */
function computeSugg() {
  if (!S.wave) return;
  const min = +$('#sgMin').value, thr = +$('#sgDb').value, pad = +$('#sgPad').value;
  $('#sgMinV').textContent = num(min, 2) + ' s'; $('#sgDbV').textContent = thr + ' dB'; $('#sgPadV').textContent = num(pad, 2) + ' s';
  const db = S.wave.db, rate = S.wave.rate, out = [];
  let start = -1;
  for (let i = 0; i <= db.length; i++) {
    const quiet = i < db.length && (db[i] / 2 - 90) < thr;
    if (quiet && start < 0) start = i;
    if (!quiet && start >= 0) {
      const s = start / rate, e = i / rate;
      if (e - s >= min) { const a = start === 0 ? s : s + pad, b = i >= db.length ? e : e - pad; if (b - a > 0.12) out.push({ s: a, e: b }); }
      start = -1;
    }
  }
  const cuts = mergedCuts();
  S.sugg = out.filter(s => !cuts.some(c => s.s >= c[0] - 0.02 && s.e <= c[1] + 0.02));
  renderSuggInfo(); renderClips();
}
function renderSuggInfo() {
  const tot = S.sugg.reduce((a, s) => a + s.e - s.s, 0);
  $('#sgInfo').textContent = `${S.sugg.length} Pausen, zusammen ${num(tot, 1)} s`;
  renderClips();
}

R.timeline = renderTimeline;
