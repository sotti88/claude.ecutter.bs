/* core.js: Zustand, API, Hilfsfunktionen, Rueckgaengig, Autosave */
'use strict';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const uid = () => Math.random().toString(36).slice(2, 9);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = (t, d = 1) => { t = Math.max(0, t || 0); const m = Math.floor(t / 60); return `${m}:${(t - m * 60).toFixed(d).padStart(d ? d + 3 : 2, '0')}`; };
const num = (v, d = 1) => String(+(+v).toFixed(d)).replace('.', ',');

const S = {
  pid: null, p: null, cat: null, catById: {}, fonts: [], fontById: {},
  wave: null, words: [], t: 0, playing: false, sel: null, pxs: 40, skipCuts: true,
  sugg: [], hist: [], fut: [], lastKey: '', lastPush: 0, markIn: null, tab: 'sel', focusMode: null,
  libGroup: 'Alle', libQ: '', job: null,
};

async function api(path, body) {
  const opt = body === undefined ? {} : { method: 'POST', headers: { 'X-Studio': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json();
  if (j && j.error) throw new Error(j.error);
  return j;
}

let toastT = 0;
function toast(msg, bad = false) {
  const t = $('#toast');
  t.textContent = msg; t.className = 'toast' + (bad ? ' bad' : ''); t.hidden = false;
  clearTimeout(toastT); toastT = setTimeout(() => (t.hidden = true), bad ? 5000 : 2200);
}

/* ---- Projekt-Zugriff */
const P = () => S.p;
const dur = () => (S.p ? S.p.duration : 0);
function findItem(sel) {
  if (!sel || !S.p) return null;
  const list = { fx: S.p.effects, title: S.p.titles, zoom: S.p.zooms, cut: S.p.cuts }[sel.kind];
  return list ? list.find(x => x.id === sel.id) : null;
}
function select(kind, id) {
  S.sel = kind ? { kind, id } : null;
  if (kind && !S.demo) S.tab = 'sel';
  R.timeline(); R.inspector(); R.overlay();
}

/* ---- Rendern (Entkopplung): Module setzen R.* */
const R = { timeline() {}, inspector() {}, overlay() {}, all() { R.timeline(); R.inspector(); R.overlay(); R.top(); }, top() {} };

/* ---- Rueckgaengig + Autosave */
const snap = () => JSON.stringify(S.p);
function pushHist(key) {
  const now = performance.now();
  if (key && key === S.lastKey && now - S.lastPush < 1500) { S.lastPush = now; return; }
  S.hist.push(snap()); if (S.hist.length > 80) S.hist.shift();
  S.fut = []; S.lastKey = key || ''; S.lastPush = now;
}
/** Aenderung am Projekt. opts.key = Zusammenfassen (z. B. beim Tippen), opts.no = Bereiche nicht neu zeichnen */
function commit(fn, opts = {}) {
  pushHist(opts.key);
  fn(S.p);
  scheduleSave();
  if (!opts.quiet) R.timeline();
  if (!opts.noInsp) R.inspector();
  R.overlay(); R.top();
  if (opts.brand) R.brand();
}
function undo() { if (!S.hist.length) return; S.fut.push(snap()); S.p = JSON.parse(S.hist.pop()); afterHist(); }
function redo() { if (!S.fut.length) return; S.hist.push(snap()); S.p = JSON.parse(S.fut.pop()); afterHist(); }
function afterHist() { if (S.sel && !findItem(S.sel)) S.sel = null; scheduleSave(); R.all(); R.brand(); }
R.brand = () => {};

let saveT = 0;
function scheduleSave() {
  if (S.demo) return;
  $('#saveState').textContent = 'Änderungen …';
  clearTimeout(saveT);
  saveT = setTimeout(saveNow, 700);
}
async function saveNow() {
  if (!S.pid || S.demo) return;
  try { await api('/api/save', { pid: S.pid, project: S.p }); $('#saveState').textContent = 'Gespeichert ✓'; }
  catch (e) { $('#saveState').textContent = 'Speichern fehlgeschlagen'; }
}

/* ---- Schnitt-Rechnung */
function mergedCuts() {
  const cs = S.p.cuts.map(c => [Math.max(0, c.s), Math.min(dur(), c.e)]).filter(c => c[1] - c[0] > 0.01).sort((a, b) => a[0] - b[0]);
  const out = [];
  for (const c of cs) { if (out.length && c[0] <= out[out.length - 1][1]) out[out.length - 1][1] = Math.max(out[out.length - 1][1], c[1]); else out.push([...c]); }
  return out;
}
function keptLen() { return dur() - mergedCuts().reduce((a, c) => a + c[1] - c[0], 0); }
function cutAt(t) { return mergedCuts().find(c => t >= c[0] && t < c[1]); }
/** Quellzeit -> Ausgabezeit (Schnittzeit) */
function toOut(t) {
  let cut = 0;
  for (const c of mergedCuts()) { if (t <= c[0]) break; cut += Math.min(t, c[1]) - c[0]; }
  return t - cut;
}

function addCut(s, e) {
  s = clamp(Math.min(s, e), 0, dur()); e = clamp(Math.max(s, e), 0, dur());
  if (e - s < 0.05) return null;
  const c = { id: uid(), s, e };
  commit(p => p.cuts.push(c));
  return c;
}

/* ---- Fonts als @font-face */
function injectFonts() {
  $('#fontfaces').textContent = S.fonts.map(f => `@font-face{font-family:'f_${f.id}';src:url('/fonts/${encodeURIComponent(f.file)}');font-weight:100 900;}`).join('\n');
}
const fontFam = id => `'f_${id}'`;
