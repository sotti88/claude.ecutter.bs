/* preview.js: Videoplayer, Schnitt-Vorschau (Ueberspringen), Overlay fuer Titel/Untertitel/Zoom und schematische Effekt-Hinweise */
'use strict';

const vid = $('#vid'), ov = $('#ov'), stage = $('#stage');

function fitStage() {
  if (!S.p) return;
  const wrap = $('#stageWrap'), aw = wrap.clientWidth - 26, ah = wrap.clientHeight - 26, ar = S.p.w / S.p.h;
  const w = Math.max(80, Math.min(aw, ah * ar));
  stage.style.width = w + 'px'; stage.style.height = w / ar + 'px';
}
new ResizeObserver(fitStage).observe($('#stageWrap'));

function seek(t) {
  t = clamp(t, 0, dur());
  S.t = t;
  try { vid.currentTime = t; } catch (e) { /* noch nicht geladen */ }
  onTime();
}
function togglePlay() {
  if (vid.paused) {
    if (vid.currentTime >= dur() - 0.05) seek(0);
    vid.play();
  } else vid.pause();
}
vid.addEventListener('play', () => { S.playing = true; $('#icoPlay').innerHTML = '<path d="M6 4h4v16H6zM14 4h4v16h-4z" fill="currentColor"/>'; });
vid.addEventListener('pause', () => { S.playing = false; $('#icoPlay').innerHTML = '<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>'; onTime(); });
vid.addEventListener('seeked', () => { if (!S.playing) { S.t = vid.currentTime; onTime(); } });
vid.addEventListener('loadedmetadata', () => { fitStage(); onTime(); });

function frame() {
  if (S.playing) {
    S.t = vid.currentTime;
    if (S.demoLoop && S.t > S.demoLoop[1]) { vid.currentTime = S.demoLoop[0]; S.t = S.demoLoop[0]; }
    if (S.skipCuts) {
      const c = cutAt(S.t + 0.03);
      if (c) { if (c[1] >= dur() - 0.05) { vid.pause(); seek(c[0]); } else { vid.currentTime = c[1]; S.t = c[1]; } }
    }
    onTime();
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

function onTime() {
  $('#tCur').textContent = fmt(S.t, 1);
  updatePlayhead();
  renderOverlay();
  if (R.words) R.words();
}
R.top = () => {
  if (!S.p) return;
  $('#tDur').textContent = fmt(dur(), 1);
  const k = keptLen(), n = mergedCuts().length;
  $('#cutLen').textContent = n ? `Schnittlänge ${fmt(k, 1)} · ${n} Schnitt${n > 1 ? 'e' : ''} · −${num(dur() - k, 1)} s` : 'noch keine Schnitte';
  $('#topInfo').textContent = `${S.p.w}×${S.p.h} · ${num(S.p.fps, 0)} fps`;
};

/* ---- Zoom (wie studio_post.py) */
const eio = x => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
function zoomState(t) {
  let z = 1, item = null;
  for (const it of S.p.zooms) {
    const d = Math.max(it.end - it.start, 0.1), u = (t - it.start) / d;
    if (u < 0 || u > 1) continue;
    const k = u < 0.55 ? eio(u / 0.55) : u < 0.75 ? 1 : 1 - eio((u - 0.75) / 0.25);
    const zz = 1 + (it.zoom - 1) * k;
    if (zz > z) { z = zz; item = it; }
  }
  return { z, item };
}

/* ---- Untertitel-Seiten (wie studio_post.py) */
const normW = w => w.trim().replace(/^[.,?!—\-:;"'()… ]+|[.,?!—\-:;"'()… ]+$/g, '').toLowerCase();
let capCache = { key: '', pages: [] };
function capPages() {
  const c = S.p.captions, key = S.words.length + '|' + c.per_page + '|' + (S.words[0] ? S.words[0].s : 0) + '|' + (S.words.length ? S.words[S.words.length - 1].e : 0);
  if (capCache.key === key) return capCache.pages;
  const words = S.words.filter(w => w.w.trim()).map(w => ({ t: w.w.trim(), s: Math.max(w.s, w.e - (0.10 + 0.065 * normW(w.w).length)), e: w.e }));
  const pages = []; let cur = [];
  const per = +c.per_page || 3;
  for (const w of words) {
    if (cur.length && (cur.length >= per || cur.reduce((a, x) => a + x.t.length, 0) + w.t.length > 18)) { pages.push(cur); cur = []; }
    cur.push(w);
    if ('.?!:;'.includes(w.t[w.t.length - 1]) || cur.length >= per) { pages.push(cur); cur = []; }
  }
  if (cur.length) pages.push(cur);
  capCache = { key, pages };
  return pages;
}
function capPageAt(t) {
  const pages = capPages();
  for (let i = 0; i < pages.length; i++) {
    const pg = pages[i], p0 = pg[0].s, nxt = i + 1 < pages.length ? pages[i + 1][0].s : 1e9, p1 = Math.min(nxt, pg[pg.length - 1].e + 0.3);
    if (t >= p0 && t < p1) { let act = 0; pg.forEach((w, k) => { if (w.s <= t) act = k; }); return { pg, act, lt: t - p0 }; }
  }
  return null;
}
const backEase = (x, s = 1.5) => { x = clamp(x, 0, 1); const c = s + 1; return 1 + c * (x - 1) ** 3 + s * (x - 1) ** 2; };

const richHtml = txt => esc(txt).split('*').map((p, i) => (i % 2 ? `<i>${p}</i>` : p)).join('');

function fxMainText(e, spec) {
  const o = e.opts || {};
  for (const k of ['text', 'title', 'label', 'item']) if (o[k]) return String(o[k]).split('|')[0].replace(/\*/g, '').replace(/::.*/, '');
  for (const p of spec.params) if (p.type === 'text' && p.default) return p.default;
  return '';
}

let ovSig = '';
function renderOverlay() {
  if (!S.p) return;
  const t = S.t, P_ = S.p;
  // Zoom auf dem Video
  const zs = zoomState(t);
  if (S.focusMode || zs.z <= 1.0005) vid.style.transform = '';
  else { vid.style.transform = `scale(${zs.z})`; vid.style.transformOrigin = `${(zs.item.fx ?? .5) * 100}% ${(zs.item.fy ?? .38) * 100}%`; }

  const parts = [];
  // Effekt-Hinweise
  const active = P_.effects.filter(e => t >= e.start && t <= e.end).slice(0, 3);
  let schem = false;
  active.forEach((e, i) => {
    const spec = S.catById[e.fx]; if (!spec) return;
    const live = liveFx(e, t);
    if (live) { parts.push(live); return; }
    schem = true;
    const k = clamp((t - e.start) / 0.3, 0, 1), o = clamp((e.end - t) / 0.25, 0, 1);
    parts.push(`<div class="ov-fx ${spec.pos}" style="translate:${(+(e.opts || {}).dx || 0) * 100}cqw ${(+(e.opts || {}).dy || 0) * 100}cqh;opacity:${(Math.min(k, o)).toFixed(2)};${spec.pos === 'side' ? '' : `margin-top:${i * 11}cqw`}"><small>${esc(spec.label)}</small>${fxMainText(e, spec) ? `<b>${esc(fxMainText(e, spec))}</b>` : ''}</div>`);
  });
  if (schem) parts.push('<div class="ov-note">Nur Hinweiskarte · die echte Animation siehst du im Inspektor unter „Echte Vorschau“</div>');
  // Titel
  for (const tt of P_.titles) {
    if (t < tt.start || t > tt.end) continue;
    const lt = t - tt.start, rest = tt.end - t;
    let sc = 0.6 + 0.4 * backEase(lt / 0.32), a = clamp(lt / 0.12, 0, 1) * (rest < 0.25 ? clamp(rest / 0.25, 0, 1) : 1);
    if (rest < 0.25) sc *= 0.94 + 0.06 * clamp(rest / 0.25, 0, 1);
    const st = tt.style || 'box';
    const css = `top:${(tt.y ?? .2) * 100}%;font-size:${(tt.size ?? .075) * 100}cqw;opacity:${a.toFixed(2)};transform:translate(-50%,-50%) scale(${sc.toFixed(3)});` +
      (tt.font === 'body' ? 'font-family:var(--f-body);font-weight:700;' : '') + (tt.color ? `color:${tt.color};` : '') + (tt.box_color && st !== 'plain' ? `background:${tt.box_color};` : '');
    parts.push(`<div class="ov-title ${st}" style="${css}">${richHtml(tt.text)}</div>`);
  }
  // Untertitel
  const cp = P_.captions;
  if (cp.on && S.words.length && !cutAt(t)) {
    const pg = capPageAt(t);
    if (pg) {
      const keys = new Set(String(cp.keys || '').split(',').map(normW).filter(Boolean));
      const sc = 0.92 + 0.08 * backEase(pg.lt / 0.14);
      const html = pg.pg.map((w, i) => {
        const kw = keys.has(normW(w.t)), act = i === pg.act;
        const txt = cp.upper ? w.t.toUpperCase() : w.t;
        return `<span class="${act && cp.style === 'box' ? 'act box' : act && cp.style === 'color' ? 'act color' : ''} ${kw ? 'kw' : ''}">${esc(txt)}</span>`;
      }).join('');
      parts.push(`<div class="ov-cap ${cp.font === 'body' ? 'body' : ''}" style="top:${cp.y * 100}%;font-size:${cp.size * 100}cqw;transform:translate(-50%,-50%) scale(${sc.toFixed(3)})">${html}</div>`);
    }
  }
  // Fokus-Punkt
  if (S.focusMode) {
    const z = P_.zooms.find(x => x.id === S.focusMode);
    if (z) parts.push(`<div class="focus-dot" style="left:${(z.fx ?? .5) * 100}%;top:${(z.fy ?? .38) * 100}%"></div>`);
  }
  { const sel = S.sel && S.sel.kind === 'fx' ? findItem(S.sel) : null, sp = sel && S.catById[sel.fx]; stage.classList.toggle('movable', !!(sp && !['full', 'cam'].includes(sp.pos)) && !S.focusMode); }
  const html = parts.join('');
  if (html !== ovSig) { ov.innerHTML = html; ovSig = html; }
}
R.overlay = renderOverlay;

/* ---- Zoom-Fokus per Klick */
ov.addEventListener('click', e => {
  if (!S.focusMode) return;
  const r = stage.getBoundingClientRect();
  const fx = clamp((e.clientX - r.left) / r.width, 0.05, 0.95), fy = clamp((e.clientY - r.top) / r.height, 0.05, 0.95);
  commit(p => { const z = p.zooms.find(x => x.id === S.focusMode); if (z) { z.fx = +fx.toFixed(3); z.fy = +fy.toFixed(3); } }, { noInsp: false });
  setFocusMode(null);
});
function setFocusMode(id) {
  S.focusMode = id;
  stage.classList.toggle('focusing', !!id);
  renderOverlay();
}

/* ---- Theme -> CSS-Variablen */
function applyThemeVars() {
  const th = S.p.theme, r = document.documentElement.style;
  r.setProperty('--c-primary', th.colors.primary); r.setProperty('--c-dark', th.colors.dark);
  r.setProperty('--c-accent', th.colors.accent); r.setProperty('--c-light', th.colors.light);
  r.setProperty('--f-head', fontFam(th.fonts.head)); r.setProperty('--f-acc', fontFam(th.fonts.accent)); r.setProperty('--f-body', fontFam(th.fonts.body));
  ovSig = '';
}


/* ---- Effekt im Bild ziehen (verschiebt ihn: opts.dx / opts.dy als Anteil der Bildbreite/-hoehe) */
let moveDrag = null;
stage.addEventListener('pointerdown', e => {
  if (S.focusMode || (S.demo && e.isTrusted) || !S.sel || S.sel.kind !== 'fx') return;
  const it = findItem(S.sel), spec = it && S.catById[it.fx];
  if (!spec || ['full', 'cam'].includes(spec.pos)) return;
  moveDrag = { x: e.clientX, y: e.clientY, dx: +((it.opts || {}).dx || 0), dy: +((it.opts || {}).dy || 0), moved: false, id: it.id, pid: e.pointerId };
});
window.addEventListener('pointermove', e => {
  if (!moveDrag) return;
  if (!moveDrag.moved && Math.hypot(e.clientX - moveDrag.x, e.clientY - moveDrag.y) < 5) return;
  const it = findItem({ kind: 'fx', id: moveDrag.id }); if (!it) { moveDrag = null; return; }
  if (!moveDrag.moved) { pushHist('move' + moveDrag.id + Math.random()); moveDrag.moved = true; }
  const r = stage.getBoundingClientRect();
  it.opts = it.opts || {};
  it.opts.dx = +clamp(moveDrag.dx + (e.clientX - moveDrag.x) / r.width, -0.6, 0.6).toFixed(3);
  it.opts.dy = +clamp(moveDrag.dy + (e.clientY - moveDrag.y) / r.height, -0.6, 0.6).toFixed(3);
  renderOverlay();
  if (R.pos) R.pos();
});
window.addEventListener('pointerup', () => { if (moveDrag && moveDrag.moved) { scheduleSave(); R.inspector(); } moveDrag = null; });
