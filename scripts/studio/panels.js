/* panels.js: Bibliothek, Inspektor (Auswahl / Marke / Untertitel / Export), Video-Auswahl, Jobs */
'use strict';

/* =========================================================== Bibliothek */
const STUDIO_ITEMS = [
  { id: '_title', label: 'Titel / Hook', desc: 'Text-Box mit Pop-Animation: Hook, Überschrift, Stempel. *Wort* wird zur Akzent-Schrift.', tag: 'Studio', cls: 'k-title' },
  { id: '_zoom', label: 'Zoom-Push', desc: 'Ruhiger Push-in auf einen wählbaren Bildpunkt, danach sanft zurück.', tag: 'Studio', cls: 'k-zoom' },
];

function renderLib() {
  const groups = ['Alle', ...S.cat.groups];
  $('#libChips').innerHTML = groups.map(g => `<button class="chip ${S.libGroup === g ? 'on' : ''}" data-g="${esc(g)}">${esc(g)}</button>`).join('');
  const q = S.libQ.trim().toLowerCase();
  const match = e => (S.libGroup === 'Alle' || e.group === S.libGroup) && (!q || (e.label + ' ' + e.desc + ' ' + e.id).toLowerCase().includes(q));
  let html = '';
  if (S.libGroup === 'Alle' && !q) {
    html += '<div class="lib-sec">Text &amp; Kamera (Studio)</div>';
    html += STUDIO_ITEMS.map(s => `<button class="fx-card" data-add="${s.id}"><i class="dot ${s.cls}"></i><b>${s.label}</b><small>${esc(s.desc)}</small><span class="tags"><span class="tag">Studio</span></span></button>`).join('');
  }
  let n = 0;
  for (const g of S.cat.groups) {
    const items = S.cat.effects.filter(e => e.group === g && match(e));
    if (!items.length) continue;
    n += items.length;
    html += `<div class="lib-sec">${esc(g)}</div>`;
    html += items.map(e => `<button class="fx-card" data-add="${e.id}"><i class="dot ${GROUP_CLS[e.group] || 'g1'}"></i><b>${esc(e.label)}</b><small>${esc(e.desc)}</small>` +
      `<span class="tags">${e.brand ? '<span class="tag brand" title="Im Marken-Look: Farben und Schriften folgen deiner Marke">Marke</span>' : ''}${e.behind ? '<span class="tag" title="Erscheint hinter dem Kopf">hinter</span>' : ''}</span></button>`).join('');
  }
  $('#libCount').textContent = `${S.cat.effects.length} Effekte`;
  $('#libList').innerHTML = html || '<div class="empty">Nichts gefunden</div>';
}

function addStudio(kind) {
  const t = Math.min(S.t, Math.max(0, dur() - 3)), end = Math.min(dur(), t + (kind === 'title' ? 3 : 4));
  const it = kind === 'title'
    ? { id: uid(), start: t, end, text: 'Dein *Hook* hier', style: 'box', y: 0.18, size: 0.075, font: 'head' }
    : { id: uid(), start: t, end, zoom: 1.08, fx: 0.5, fy: 0.38 };
  commit(p => (kind === 'title' ? p.titles : p.zooms).push(it));
  select(kind, it.id);
}
function addFx(id) {
  const spec = S.catById[id];
  const start = Math.max(0, Math.min(S.t, dur() - Math.min(spec.dur, dur())));
  const end = Math.min(dur(), start + spec.dur);
  const opts = {};
  for (const p of spec.params) if (p.type !== 'images' && p.default !== '' && p.default != null) opts[p.key] = p.default;
  const it = { id: uid(), fx: id, start, end, opts };
  commit(p => p.effects.push(it));
  select('fx', it.id);
  if (!S.demo && !LX[id]) requestClip(it.id, true);   // echte Vorschau im Hintergrund, wenn der Player nur eine Hinweiskarte hat
}

/* =========================================================== Inspektor */
const field = (label, inner, hint) => `<div class="field"><label>${label}</label>${inner}${hint ? `<div class="hint">${hint}</div>` : ''}</div>`;
const timeFields = (a, b) => `<div class="row2">
  ${field('Start (s)', `<div class="inline"><input type="number" step="0.1" id="fStart" value="${a.toFixed(2)}"><button class="icon-btn small" data-now="start" title="Auf Abspielposition setzen">⌖</button></div>`)}
  ${field('Ende (s)', `<div class="inline"><input type="number" step="0.1" id="fEnd" value="${b.toFixed(2)}"><button class="icon-btn small" data-now="end" title="Auf Abspielposition setzen">⌖</button></div>`)}
</div>`;
function refreshTimes() {
  const it = findItem(S.sel); if (!it) return;
  const k0 = S.sel.kind === 'cut' ? 's' : 'start', k1 = S.sel.kind === 'cut' ? 'e' : 'end';
  const a = $('#fStart'), b = $('#fEnd');
  if (a && document.activeElement !== a) a.value = it[k0].toFixed(2);
  if (b && document.activeElement !== b) b.value = it[k1].toFixed(2);
}

function paramHtml(p, val, e) {
  const id = 'p_' + p.key;
  switch (p.type) {
    case 'text': return field(p.label, `<input type="text" id="${id}" data-k="${p.key}" value="${esc(val)}">`);
    case 'lines': return field(p.label + ' (eine pro Zeile)', `<textarea id="${id}" data-k="${p.key}" data-lines="1" rows="${Math.max(3, String(val || '').split('|').length + 1)}">${esc(String(val || '').split('|').join('\n'))}</textarea>`);
    case 'color': return field(p.label, `<div class="colorf"><input type="color" data-k="${p.key}" value="${/^#[0-9a-f]{6}$/i.test(val) ? val : S.p.theme.colors.accent}"><input type="text" data-k="${p.key}" data-hex="1" value="${esc(val)}" placeholder="Standard (Marke)"><button class="btn small ghost" data-clear="${p.key}">Standard</button></div>`);
    case 'number': return field(p.label, `<div class="inline"><input type="range" data-k="${p.key}" data-num="1" min="${p.min}" max="${p.max}" step="${p.step}" value="${val === '' || val == null ? p.default : val}"><span class="v">${num(val === '' || val == null ? p.default : val, 2)}</span></div>`);
    case 'select': return field(p.label, `<select data-k="${p.key}">${p.options.map(o => `<option value="${esc(o[0])}" ${String(val ?? '') === o[0] ? 'selected' : ''}>${esc(o[1])}</option>`).join('')}</select>`);
    case 'times': return field(p.label, `<div class="inline"><input type="text" data-k="${p.key}" data-times="1" value="${esc(String(val || '').split('|').join(', '))}" placeholder="z. B. 3.2, 5.0"><button class="btn small" data-addtime="${p.key}">+ jetzt</button></div>`,
      (p.hint ? p.hint + '. ' : '') + 'Zeiten im Originalvideo; „+ jetzt“ nimmt die Abspielposition.');
    case 'images': {
      const has = !!val;
      return field(p.label, `<input type="file" id="${id}" accept="image/*,video/*" multiple style="display:none"><div class="imgdrop" data-drop="${p.key}"><button class="btn small" data-pick="${p.key}">Bilder oder Videos wählen …</button><span class="dim">oder hierher ziehen</span></div><div class="thumbs" data-folder="${esc(val || '')}"></div>`,
        has ? 'Diese Dateien nutzt der Effekt. Mit ✕ entfernst du eine.' : 'Reels, Screenshots oder Cover (JPG, PNG, WebP, MP4, MOV). Ohne Auswahl nimmt der Effekt Standbilder aus deinem Video.');
    }
  }
  return '';
}

function renderInspector() {
  const body = $('#inspBody');
  $$('#inspTabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === S.tab));
  if (!S.p) { body.innerHTML = '<div class="empty"><b>Los geht’s</b>Wähle oben ein Video.</div>'; return; }
  if (S.tab === 'brand') return renderBrand(body);
  if (S.tab === 'caps') return renderCaps(body);
  if (S.tab === 'export') return renderExport(body);
  const it = findItem(S.sel);
  if (!it) {
    body.innerHTML = `<div class="empty"><b>Nichts ausgewählt</b>Klicke einen Effekt links, um ihn an der Abspielposition einzufügen, oder wähle ein Stück in der Zeitleiste.<br><br>
      <span class="dim">Schnitte setzt du in der roten Spur „Schnitt“: ziehen, oder <b style="display:inline;font:inherit;color:var(--text)">I</b> / <b style="display:inline;font:inherit;color:var(--text)">O</b> auf der Tastatur. „Pausen finden“ schlägt Pausen automatisch vor.</span></div>`;
    return;
  }
  const kind = S.sel.kind;
  let h = '';
  if (kind === 'cut') {
    h = `<h4>Herausgeschnitten</h4><div class="desc">Dieses Stück fehlt im fertigen Video (${num(it.e - it.s, 2)} s).</div>${timeFields(it.s, it.e)}
      <div class="btnrow"><button class="btn" data-act="seekcut">Hierhin springen</button><button class="btn danger" data-act="del">Wiederherstellen</button></div>`;
  } else if (kind === 'zoom') {
    h = `<h4>Zoom-<i>Push</i></h4><div class="desc">Schiebt langsam ins Bild und gleitet wieder zurück. Wenige, ruhige Pushes (bis ca. 1,08) wirken am hochwertigsten.</div>${timeFields(it.start, it.end)}
      ${field('Stärke', `<div class="inline"><input type="range" id="zStr" min="1.02" max="1.4" step="0.01" value="${it.zoom}"><span class="v" id="zStrV">${num(it.zoom, 2)}×</span></div>`)}
      ${field('Fokus im Bild', `<div class="inline"><button class="btn small ${S.focusMode === it.id ? 'primary' : ''}" data-act="focus">${S.focusMode === it.id ? 'Klicke ins Bild …' : 'Fokus im Bild wählen'}</button><span class="dim">${Math.round((it.fx ?? .5) * 100)} % / ${Math.round((it.fy ?? .38) * 100)} %</span></div>`, 'Meist aufs Gesicht, etwas über der Bildmitte.')}
      <div class="btnrow"><button class="btn" data-act="dup">Duplizieren</button><button class="btn danger" data-act="del">Löschen</button></div>`;
  } else if (kind === 'title') {
    h = `<h4>Titel / <i>Hook</i></h4><div class="desc">Erscheint mit kleiner Pop-Animation. Mit <b style="display:inline;color:var(--text)">*Sternchen*</b> wird ein Wort zur Akzent-Schrift.</div>${timeFields(it.start, it.end)}
      ${field('Text', `<textarea id="tText" rows="3">${esc(it.text)}</textarea>`)}
      ${field('Stil', `<select id="tStyle">${[['box', 'Box (Hauptfarbe)'], ['glass', 'Glas'], ['light', 'Hell'], ['plain', 'Nur Text']].map(o => `<option value="${o[0]}" ${it.style === o[0] ? 'selected' : ''}>${o[1]}</option>`).join('')}</select>`)}
      ${field('Schrift', `<select id="tFont"><option value="head" ${it.font !== 'body' ? 'selected' : ''}>Headline-Schrift</option><option value="body" ${it.font === 'body' ? 'selected' : ''}>Text-Schrift</option></select>`)}
      ${field('Höhe im Bild', `<div class="inline"><input type="range" id="tY" min="0.05" max="0.95" step="0.01" value="${it.y}"><span class="v">${Math.round(it.y * 100)} %</span></div>`)}
      ${field('Größe', `<div class="inline"><input type="range" id="tSize" min="0.03" max="0.14" step="0.005" value="${it.size}"><span class="v">${num(it.size * 100, 1)}</span></div>`)}
      <div class="row2">
        ${field('Textfarbe', `<div class="colorf"><input type="color" data-tcol="color" value="${it.color || S.p.theme.colors.light}"><button class="btn small ghost" data-tclear="color">Std.</button></div>`)}
        ${field('Boxfarbe', `<div class="colorf"><input type="color" data-tcol="box_color" value="${it.box_color || S.p.theme.colors.primary}"><button class="btn small ghost" data-tclear="box_color">Std.</button></div>`)}
      </div>
      <div class="btnrow"><button class="btn" data-act="dup">Duplizieren</button><button class="btn danger" data-act="del">Löschen</button></div>`;
  } else {
    const spec = S.catById[it.fx];
    h = `<h4>${esc(spec.label)}</h4><div class="desc">${esc(spec.desc)} ${spec.brand ? '<span class="tag brand">Marken-Look</span>' : '<span class="tag">Original-Look</span>'}</div>${timeFields(it.start, it.end)}<div id="clipBox">${clipHtml(it)}</div>${posHtml(it, spec)}`;
    if (!spec.brand) h += `<div class="hint" style="margin:-4px 0 12px">Dieser Effekt hat feste Farben aus dem Skill. Wo es eine Farb-Option gibt, kannst du sie unten setzen.</div>`;
    h += spec.params.map(p => paramHtml(p, (it.opts || {})[p.key], it)).join('');
    h += `<div class="btnrow"><button class="btn" data-act="still">Echtes Standbild</button><button class="btn" data-act="dup">Duplizieren</button><button class="btn danger" data-act="del">Löschen</button></div>`;
  }
  body.innerHTML = h;
  loadThumbs();
}
R.inspector = renderInspector;

/* ---- Inspektor-Ereignisse (delegiert) */
$('#inspBody').addEventListener('input', onInspInput);
$('#inspBody').addEventListener('change', onInspInput);
$('#inspBody').addEventListener('click', onInspClick);

function setOpt(it, key, val) { it.opts = it.opts || {}; if (val === '' || val == null) delete it.opts[key]; else it.opts[key] = val; }

function onInspInput(e) {
  const el = e.target, it = findItem(S.sel);
  if (!it) return;
  const kind = S.sel.kind, id = it.id;
  const upd = (fn, key) => commit(p => fn(findIn(p, kind, id)), { key: key + id, noInsp: true });
  if (el.id === 'fStart' || el.id === 'fEnd') {
    const k = kind === 'cut' ? (el.id === 'fStart' ? 's' : 'e') : (el.id === 'fStart' ? 'start' : 'end');
    return upd(x => { x[k] = clamp(+el.value || 0, 0, dur()); }, 'time');
  }
  if (kind === 'zoom' && el.id === 'zStr') { $('#zStrV').textContent = num(el.value, 2) + '×'; return upd(x => { x.zoom = +el.value; }, 'zs'); }
  if (kind === 'title') {
    const map = { tText: ['text', v => v], tStyle: ['style', v => v], tFont: ['font', v => v], tY: ['y', v => +v], tSize: ['size', v => +v] };
    if (map[el.id]) {
      const [k, f] = map[el.id];
      if (el.type === 'range') el.nextElementSibling.textContent = k === 'y' ? Math.round(el.value * 100) + ' %' : num(el.value * 100, 1);
      return upd(x => { x[k] = f(el.value); }, 'ti' + k);
    }
    if (el.dataset.tcol) return upd(x => { x[el.dataset.tcol] = el.value; }, 'tc');
  }
  if (kind === 'fx' && el.dataset.pos) { const k = el.dataset.pos; return upd(x => { x.opts = x.opts || {}; x.opts[k] = +el.value; }, 'pos'); }
  if (kind === 'fx' && el.dataset.k) {
    const k = el.dataset.k, spec = S.catById[it.fx], p = spec.params.find(q => q.key === k);
    let v = el.value;
    if (el.dataset.lines) v = v.split('\n').map(s => s.trim()).filter(Boolean).join('|');
    else if (el.dataset.num) { v = +v; el.nextElementSibling.textContent = num(v, 2); }
    else if (el.dataset.times) v = v.split(/[,;|\s]+/).map(s => s.replace(',', '.')).filter(s => s && !isNaN(+s)).join('|');
    else if (el.type === 'color') { const hx = el.parentElement.querySelector('[data-hex]'); if (hx) hx.value = v; }
    else if (el.dataset.hex) { if (v && !/^#[0-9a-f]{6}$/i.test(v)) return; }
    return upd(x => setOpt(x, k, v), 'op' + k);
  }
}
const findIn = (p, kind, id) => ({ fx: p.effects, title: p.titles, zoom: p.zooms, cut: p.cuts }[kind]).find(x => x.id === id);

function onInspClick(e) {
  const b = e.target.closest('button'); if (!b) return;
  const it = findItem(S.sel);
  if (b.dataset.tab) return;
  if (b.dataset.playclip) return playClip(b.dataset.playclip);
  if (b.dataset.delasset) { api('/api/asset_delete', { pid: S.pid, folder: b.dataset.folder, name: b.dataset.delasset }).then(loadThumbs); return; }
  if (b.dataset.now && it) {
    const k = S.sel.kind === 'cut' ? (b.dataset.now === 'start' ? 's' : 'e') : b.dataset.now;
    commit(p => { findIn(p, S.sel.kind, it.id)[k] = +S.t.toFixed(2); });
  } else if (b.dataset.clear) {
    commit(p => setOpt(findIn(p, 'fx', it.id), b.dataset.clear, ''));
  } else if (b.dataset.tclear) {
    commit(p => { delete findIn(p, 'title', it.id)[b.dataset.tclear]; });
  } else if (b.dataset.addtime) {
    const k = b.dataset.addtime, cur = String((it.opts || {})[k] || '').split('|').filter(Boolean);
    cur.push(S.t.toFixed(2));
    commit(p => setOpt(findIn(p, 'fx', it.id), k, cur.sort((a, c) => a - c).join('|')));
  } else if (b.dataset.pick) {
    const key = b.dataset.pick, inp = $('#p_' + key);
    inp.onchange = () => uploadImages(it, key, [...inp.files]);
    inp.click();
  } else if (b.dataset.act) {
    const a = b.dataset.act;
    if (a === 'del') { const kind = S.sel.kind, id = it.id; S.sel = null; commit(p => { const l = { fx: p.effects, title: p.titles, zoom: p.zooms, cut: p.cuts }[kind]; l.splice(l.findIndex(x => x.id === id), 1); }); }
    else if (a === 'dup') { const kind = S.sel.kind; const c = JSON.parse(JSON.stringify(it)); c.id = uid(); const len = c.end - c.start; c.start = Math.min(it.end, dur() - len); c.end = c.start + len; commit(p => ({ fx: p.effects, title: p.titles, zoom: p.zooms })[kind].push(c)); select(kind, c.id); }
    else if (a === 'focus') { setFocusMode(S.focusMode === it.id ? null : it.id); seek(it.start + (it.end - it.start) * 0.5); renderInspector(); }
    else if (a === 'clip') requestClip(it.id, false);
    else if (a === 'posreset') commit(p => { const o = findIn(p, 'fx', it.id).opts || {}; delete o.dx; delete o.dy; });
    else if (a === 'still') requestStill(S.t >= it.start && S.t <= it.end ? S.t : (it.start + it.end) / 2);
    else if (a === 'seekcut') seek(it.s);
  }
}

async function uploadImages(it, key, files) {
  if (!files.length) return;
  toast(`Lade ${files.length} Datei(en) hoch …`);
  let folder = '';
  for (const f of files) {
    const r = await fetch(`/api/upload?pid=${S.pid}&folder=${encodeURIComponent(it.fx + '_' + it.id)}&name=${encodeURIComponent(f.name)}`, { method: 'POST', headers: { 'X-Studio': '1' }, body: f });
    const j = await r.json().catch(() => ({ error: 'Upload fehlgeschlagen' })); if (j.error) { toast(f.name + ': ' + j.error, true); continue; } folder = j.folder;
  }
  if (!folder) return;
  commit(p => setOpt(findIn(p, 'fx', it.id), key, folder));
  toast('Dateien hochgeladen ✓');
}

/* =========================================================== Marke */
const PRESETS = [
  { id: 'personal-brand', name: 'Personal Brand', note: 'Charcoal · Sand · Burgundy', colors: { primary: '#6A1F2B', dark: '#1A1A1A', accent: '#D9CFC4', light: '#F6F3EE', taupe: '#8B7E72', sage: '#B7BCAE' }, fonts: { head: 'playfairdisplay', accent: 'playfairdisplay-italic', body: 'montserrat' } },
  { id: 'old-money', name: 'Old Money', note: 'Kaffee · Burgund · Sand', colors: { primary: '#6A040F', dark: '#260101', accent: '#D9B991', light: '#E9D8BD', taupe: '#6E3C19', sage: '#B7BCAE' }, fonts: { head: 'playfairdisplay', accent: 'pinyonscript-regular', body: 'playfairdisplay' } },
  { id: 'skill', name: 'Skill-Original', note: 'Orange/Gelb, feste Farben', colors: { primary: '#E4572E', dark: '#161618', accent: '#FFD60A', light: '#F4E9D8', taupe: '#A7A095', sage: '#B7BCAE' }, fonts: { head: 'archivoblack-regular', accent: 'instrumentserif-italic', body: 'inter' }, brand: false },
];
const COLOR_ROLES = [['primary', 'Hauptfarbe (Boxen)'], ['dark', 'Dunkel (Glas, Rand)'], ['accent', 'Akzent'], ['light', 'Hell (Schrift)'], ['taupe', 'Taupe'], ['sage', 'Salbei']];
const FONT_ROLES = [['head', 'Headline', 'Überschriften, große Wörter, Stempel, Zahlen'], ['accent', 'Akzent', 'Kursive Hervorhebungen und Schreibschrift'], ['body', 'Text', 'Listen, Karten, Untertitel (Text-Stil)']];
let fontRole = 'head';

function renderBrand(body) {
  const th = S.p.theme, keepScroll = body.scrollTop;
  body.innerHTML = `
    <h4>Deine <i>Marke</i></h4><div class="desc">Farben und Schriften gelten für Titel, Untertitel und alle Effekte im Marken-Look.</div>
    <div class="presets">${PRESETS.map(p => `<button class="preset ${th.preset === p.id ? 'on' : ''}" data-preset="${p.id}"><div class="sw">${['primary', 'dark', 'accent', 'light'].map(k => `<i style="background:${p.colors[k]}"></i>`).join('')}</div><b>${p.name}</b><small>${p.note}</small></button>`).join('')}</div>
    <label class="toggle" style="margin-bottom:14px"><input type="checkbox" id="brandOn" ${th.brand !== false ? 'checked' : ''}><i></i>Marken-Look für die Effekte</label>
    ${brandBoardHtml()}
    <div class="sectitle">Farben</div>
    <div class="colgrid">${COLOR_ROLES.map(([k, l]) => `<div class="field"><label>${l}</label><div class="colorf"><input type="color" data-col="${k}" value="${th.colors[k]}"><input type="text" data-colhex="${k}" value="${th.colors[k]}" maxlength="7"></div></div>`).join('')}</div>
    <div class="sectitle">Schriften</div>
    <div class="fontroles">${FONT_ROLES.map(([k, l]) => `<button data-role="${k}" class="${fontRole === k ? 'on' : ''}">${l}</button>`).join('')}</div>
    <div class="hint" style="margin:-2px 0 8px">${FONT_ROLES.find(r => r[0] === fontRole)[2]}</div>
    <input type="text" class="search" id="fontSearch" style="margin:0 0 8px;width:100%" placeholder="Schrift suchen (auch alle Schriften deines Rechners) …" value="${esc(fontQ)}" autocomplete="off">
    <div class="fontlist" id="fontList">${fontListHtml()}</div>
    <div class="field" style="margin-top:12px"><label>Bei Google Fonts laden</label><div class="inline"><input type="text" id="gfName" placeholder="Schriftname, z. B. DM Sans" style="flex:1"><button class="btn small" data-gf-input="1">Laden</button></div><div class="hint">Nur freie Schriften. Dafür wird eine Internetverbindung genutzt, übertragen wird nur der Schriftname.</div></div>
    <div class="field" style="margin-top:10px"><input type="file" id="fontFile" accept=".zip,.ttf,.otf" multiple style="display:none"><button class="btn small" data-act2="addfont">Schriften hinzufügen (ZIP, TTF, OTF)</button><div class="hint">Mehrere Dateien auf einmal möglich. ZIPs (z. B. von Google Fonts oder Fontshare) werden entpackt, die Schriften stehen ab dann immer zur Auswahl.</div></div>
    <div class="sample-card"><div class="h">Headline Beispiel</div><div class="a">mit Akzent-Wort</div><div class="b">Fließtext in der gewählten Text-Schrift, ruhig und gut lesbar.</div><span class="pill">Button</span></div>`;
  body.scrollTop = keepScroll;
}
R.brand = () => { if (S.tab === 'brand' && S.p) renderBrand($('#inspBody')); if (S.p) applyThemeVars(); };

$('#inspBody').addEventListener('click', e => {
  if (S.tab !== 'brand') return;
  const pr = e.target.closest('[data-preset]'), ro = e.target.closest('[data-role]'), fo = e.target.closest('[data-font]');
  if (pr) { const p = PRESETS.find(x => x.id === pr.dataset.preset); commit(q => { q.theme.preset = p.id; q.theme.colors = { ...p.colors }; q.theme.fonts = { ...p.fonts }; q.theme.brand = p.brand !== false; if (p.captions) Object.assign(q.captions, p.captions); }, { brand: true }); applyThemeVars(); }
  else if (ro) { fontRole = ro.dataset.role; renderBrand($('#inspBody')); }
  else if (fo) { commit(q => { q.theme.fonts[fontRole] = fo.dataset.font; q.theme.preset = 'custom'; }, { brand: true }); applyThemeVars(); }
});
$('#inspBody').addEventListener('input', e => {
  if (S.tab !== 'brand') return;
  const el = e.target;
  if (el.id === 'brandOn') return commit(q => { q.theme.brand = el.checked; }, { noInsp: true });
  const k = el.dataset.col || el.dataset.colhex;
  if (!k) return;
  if (el.dataset.colhex && !/^#[0-9a-f]{6}$/i.test(el.value)) return;
  commit(q => { q.theme.colors[k] = el.value; q.theme.preset = 'custom'; }, { key: 'col' + k, noInsp: true });
  applyThemeVars();
  const o = el.dataset.col ? $(`[data-colhex="${k}"]`) : $(`[data-col="${k}"]`); if (o) o.value = el.value;
  $$('.preset').forEach(x => x.classList.remove('on'));
});

/* =========================================================== Untertitel */
function renderCaps(body) {
  const c = S.p.captions, n = S.words.length;
  body.innerHTML = `
    <h4>Unter<i>titel</i></h4><div class="desc">Wort für Wort, das aktive Wort hervorgehoben. Die Wortzeiten entstehen lokal mit Whisper.</div>
    <label class="toggle" style="margin-bottom:14px"><input type="checkbox" id="capOn" ${c.on ? 'checked' : ''}><i></i>Untertitel einblenden</label>
    <div class="sectitle">Wortzeiten</div>
    <div class="field"><div class="inline"><button class="btn small ${n ? '' : 'primary'}" data-stt="small">Schnell transkribieren</button><button class="btn small" data-stt="large-v3">Genau (large-v3)</button></div>
      <div class="hint">${n ? `${n} Wörter vorhanden. Doppelklick auf ein Wort korrigiert es.` : 'Noch keine Wortzeiten. „Schnell“ dauert meist weniger als die Videolänge, „Genau“ auf dem CPU deutlich länger, ist aber bei Nebengeräuschen besser.'}</div></div>
    <div class="sectitle">Aussehen</div>
    ${field('Stil', `<select id="cStyle">${[['box', 'Aktives Wort in Box'], ['color', 'Aktives Wort in Akzentfarbe'], ['plain', 'Nur Text']].map(o => `<option value="${o[0]}" ${c.style === o[0] ? 'selected' : ''}>${o[1]}</option>`).join('')}</select>`)}
    <div class="row2">
      ${field('Schrift', `<select id="cFont"><option value="head" ${c.font !== 'body' ? 'selected' : ''}>Headline</option><option value="body" ${c.font === 'body' ? 'selected' : ''}>Text</option></select>`)}
      ${field('Wörter pro Zeile', `<select id="cPer">${[2, 3, 4].map(n => `<option ${+c.per_page === n ? 'selected' : ''}>${n}</option>`).join('')}</select>`)}
    </div>
    ${field('Höhe im Bild', `<div class="inline"><input type="range" id="cY" min="0.1" max="0.92" step="0.01" value="${c.y}"><span class="v">${Math.round(c.y * 100)} %</span></div>`)}
    ${field('Größe', `<div class="inline"><input type="range" id="cSize" min="0.03" max="0.11" step="0.002" value="${c.size}"><span class="v">${num(c.size * 100, 1)}</span></div>`)}
    <label class="toggle" style="margin-bottom:12px"><input type="checkbox" id="cUp" ${c.upper ? 'checked' : ''}><i></i>GROSSBUCHSTABEN</label>
    ${field('Schlüsselwörter (Akzent-Schrift)', `<input type="text" id="cKeys" value="${esc(c.keys || '')}" placeholder="z. B. Geld, frei, endlich">`, 'Durch Komma getrennt.')}
    <div class="sectitle">Text-Schnitt</div>
    <div class="hint">Wörter anklicken (Umschalt für Bereich) und herausschneiden.</div>
    <div class="words" id="words"></div>
    <div class="btnrow"><button class="btn small" id="wCut" disabled>Auswahl herausschneiden</button><span class="dim" id="wInfo"></span></div>`;
  renderWords();
}
let wSel = [-1, -1];
function renderWords() {
  const el = $('#words'); if (!el) return;
  const cuts = mergedCuts();
  el.innerHTML = S.words.length ? S.words.map((w, i) => `<span class="w ${cuts.some(c => (w.s + w.e) / 2 >= c[0] && (w.s + w.e) / 2 < c[1]) ? 'gone' : ''}" data-i="${i}">${esc(w.w)}</span>`).join(' ') : '<span class="dim">Noch keine Wörter.</span>';
  markWords();
}
function markWords() {
  const el = $('#words'); if (!el) return;
  const [a, b] = [Math.min(...wSel), Math.max(...wSel)];
  let cur = -1; S.words.forEach((w, i) => { if (w.s <= S.t) cur = i; });
  [...el.children].forEach(sp => {
    const i = +sp.dataset.i;
    sp.classList.toggle('sel', a >= 0 && i >= a && i <= b);
    sp.classList.toggle('cur', i === cur && S.t - S.words[cur].e < 0.5);
  });
  const btn = $('#wCut'); if (btn) { btn.disabled = a < 0; $('#wInfo').textContent = a >= 0 ? `${b - a + 1} Wörter` : ''; }
}
R.words = markWords;

$('#inspBody').addEventListener('click', e => {
  if (S.tab !== 'caps') return;
  const w = e.target.closest('.w');
  if (w) {
    const i = +w.dataset.i;
    if (e.shiftKey && wSel[0] >= 0) wSel = [wSel[0], i]; else wSel = [i, i];
    seek(S.words[i].s); markWords(); return;
  }
  const b = e.target.closest('button'); if (!b) return;
  if (b.id === 'wCut') {
    const [a, c] = [Math.min(...wSel), Math.max(...wSel)];
    const s = Math.max(0, S.words[a].s - 0.03), en = Math.min(dur(), S.words[c].e + 0.05);
    wSel = [-1, -1]; addCut(s, en); renderWords();
  } else if (b.dataset.stt) startTranscribe(b.dataset.stt);
});
$('#inspBody').addEventListener('dblclick', e => {
  const w = e.target.closest('.w'); if (!w || S.tab !== 'caps') return;
  const i = +w.dataset.i, v = prompt('Wort korrigieren:', S.words[i].w);
  if (v != null && v.trim()) { S.words[i].w = v.trim(); capCache.key = ''; saveWords(); renderWords(); R.overlay(); }
});
let wsT = 0;
function saveWords() { clearTimeout(wsT); wsT = setTimeout(() => api('/api/words', { pid: S.pid, words: S.words }), 600); }
$('#inspBody').addEventListener('input', e => {
  if (S.tab !== 'caps') return;
  const el = e.target, c = S.p.captions;
  const map = { cStyle: ['style', v => v], cFont: ['font', v => v], cPer: ['per_page', v => +v], cY: ['y', v => +v], cSize: ['size', v => +v], cKeys: ['keys', v => v] };
  if (el.id === 'capOn') return commit(p => { p.captions.on = el.checked; }, { noInsp: true });
  if (el.id === 'cUp') return commit(p => { p.captions.upper = el.checked; }, { noInsp: true });
  if (map[el.id]) {
    const [k, f] = map[el.id];
    if (el.type === 'range') el.nextElementSibling.textContent = k === 'y' ? Math.round(el.value * 100) + ' %' : num(el.value * 100, 1);
    commit(p => { p.captions[k] = f(el.value); }, { key: 'cap' + k, noInsp: true, quiet: true });
    capCache.key = '';
  }
});

async function startTranscribe(model) {
  const r = await api('/api/transcribe', { pid: S.pid, model });
  runJob(r.job, { title: `Transkription (${model})`, onDone: async () => { S.words = await api('/api/words?pid=' + S.pid); capCache.key = ''; toast(`${S.words.length} Wörter erkannt ✓`); R.inspector(); R.overlay(); } });
}

/* =========================================================== Export */
let lastResults = [];
function renderExport(body) {
  const p = S.p, k = keptLen();
  const srcShort = Math.min(p.w, p.h), ex = p.export;
  body.innerHTML = `
    <h4>Aus<i>gabe</i></h4><div class="desc">Rendert Schnitt, Zoom, Effekte, Titel und Untertitel in einem Durchgang.</div>
    <div class="sectitle">Inhalt</div>
    <div class="hint" style="font-size:12px;color:var(--text)">Länge ${fmt(k, 1)} (von ${fmt(dur(), 1)}) · ${mergedCuts().length} Schnitte<br>${p.effects.length} Effekte · ${p.titles.length} Titel · ${p.zooms.length} Zooms · Untertitel ${p.captions.on && S.words.length ? 'an' : 'aus'}</div>
    <div class="sectitle">Qualität (Final)</div>
    <div class="row2">
      ${field('Auflösung (kurze Seite)', `<select id="xW">${[720, 1080, 2160].map(w => `<option value="${w}" ${+ex.width === w ? 'selected' : ''} ${w > srcShort ? 'disabled' : ''}>${w === 2160 ? '4K (2160)' : w + ' px'}</option>`).join('')}</select>`)}
      ${field('Bildrate', `<select id="xF">${[30, 60].map(f => `<option value="${f}" ${+ex.fps === f ? 'selected' : ''}>${f} fps</option>`).join('')}</select>`)}
    </div>
    <div class="btnrow"><button class="btn" data-x="preview">Vorschau rendern (schnell)</button><button class="btn primary" data-x="final">Final exportieren</button><button class="btn" data-x="cut">Nur Schnitt</button></div>
    <div class="hint" style="margin-top:8px">Vorschau: 720p, in Minuten. Final: volle Qualität; 4K mit Effekten kann lange dauern.</div>
    ${lastResults.length ? `<div class="sectitle">Zuletzt gerendert</div>${lastResults.map((r, i) => `<div class="job"><b>${esc(r.label)}</b><div class="dim">${fmt(r.duration, 1)} · ${esc(r.file.split(/[\\/]/).pop())}</div><div class="btnrow"><button class="btn small" data-res="${i}">Ansehen</button><button class="btn small ghost" data-reveal="${i}">Im Ordner zeigen</button></div></div>`).join('')}` : ''}`;
}
$('#inspBody').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b || S.tab !== 'export') return;
  if (b.dataset.x) startRender(b.dataset.x);
  if (b.dataset.res) showResult(lastResults[+b.dataset.res]);
  if (b.dataset.reveal) api('/api/reveal', { file: lastResults[+b.dataset.reveal].file });
});
$('#inspBody').addEventListener('change', e => {
  if (S.tab !== 'export') return;
  if (e.target.id === 'xW') commit(p => { p.export.width = +e.target.value; }, { noInsp: true });
  if (e.target.id === 'xF') commit(p => { p.export.fps = +e.target.value; }, { noInsp: true });
});

async function startRender(mode) {
  if (!S.p) return;
  if (mode === 'final' && !confirm('Final exportieren? Das kann je nach Länge und Auflösung dauern.')) return;
  await saveNow();
  const labels = { preview: 'Vorschau', final: 'Final', cut: 'Nur Schnitt' };
  const r = await api('/api/render', { pid: S.pid, project: S.p, mode, width: S.p.export.width, fps: S.p.export.fps });
  runJob(r.job, { title: labels[mode] + ' wird gerendert', onDone: res => { res.label = labels[mode]; lastResults.unshift(res); lastResults = lastResults.slice(0, 6); R.inspector(); showResult(res); } });
}
function showResult(r) {
  $('#resTitle').textContent = r.label + ' fertig';
  $('#resBody').innerHTML = `<video class="result-vid" src="${r.url}" controls autoplay></video><div class="dim">${fmt(r.duration, 1)} · ${esc(r.file)}</div>` +
    (r.skipped && r.skipped.length ? `<div class="warnbox">Übersprungen (lag komplett in einem Schnitt): ${esc(r.skipped.join(', '))}</div>` : '') +
    `<div class="btnrow"><button class="btn" id="resReveal">Im Ordner zeigen</button></div>`;
  $('#resultModal').hidden = false;
  $('#resReveal').onclick = () => api('/api/reveal', { file: r.file });
}
$('#resClose').onclick = () => { $('#resultModal').hidden = true; $('#resBody').innerHTML = ''; };

async function requestStill(t) {
  if (!S.p) return;
  if (!S.p.effects.length && !S.p.titles.length && !(S.p.captions.on && S.words.length)) return toast('Es gibt noch nichts zu rendern. Füge zuerst Effekte oder Titel hinzu.');
  await saveNow();
  const r = await api('/api/still', { pid: S.pid, project: S.p, t: t ?? S.t });
  runJob(r.job, { title: `Standbild bei ${fmt(t ?? S.t, 1)}`, onDone: res => {
    $('#resTitle').textContent = `Echtes Standbild · ${fmt(res.t, 1)}`;
    $('#resBody').innerHTML = `<img src="${res.url}" style="max-width:100%;max-height:70vh;display:block;margin:0 auto;border-radius:10px;background:#000"><div class="hint" style="margin-top:6px">So sieht dieser Moment im fertigen Video aus (Vorschau-Auflösung).</div>`;
    $('#resultModal').hidden = false;
  } });
}

/* =========================================================== Jobs */
async function runJob(jobId, { title, onDone, silent } = {}) {
  S.job = jobId;
  const bz = $('#busy');
  $('#busyTitle').textContent = title || 'Einen Moment …'; $('#busyBar').style.width = '0%'; $('#busyStage').textContent = ''; $('#busyLog').textContent = '';
  bz.hidden = false;
  $('#busyCancel').onclick = () => api('/api/cancel', { id: jobId });
  for (;;) {
    await new Promise(r => setTimeout(r, 500));
    let j; try { j = await api('/api/job?id=' + jobId); } catch (e) { bz.hidden = true; return toast(e.message, true); }
    $('#busyBar').style.width = Math.round(j.progress * 100) + '%';
    $('#busyStage').textContent = `${j.stage} · ${Math.round(j.progress * 100)} %`;
    $('#busyLog').textContent = j.log.slice(-8).join('\n');
    if (j.status === 'done') { bz.hidden = true; S.job = null; return onDone && onDone(j.result); }
    if (j.status === 'cancelled') { bz.hidden = true; return toast('Abgebrochen'); }
    if (j.status === 'error') {
      $('#busyTitle').textContent = 'Das hat nicht geklappt';
      $('#busyStage').textContent = j.stage; $('#busyCancel').textContent = 'Schließen'; $('#busyCancel').onclick = () => { bz.hidden = true; $('#busyCancel').textContent = 'Abbrechen'; };
      return;
    }
  }
}

/* =========================================================== Video-Auswahl */
async function openPicker() {
  $('#picker').hidden = false;
  const vs = await api('/api/videos');
  $('#pickGrid').innerHTML = vs.map(v => `<div class="vcard" data-path="${esc(v.path)}">${v.has_project ? '<span class="tag brand">in Arbeit</span>' : ''}<div class="ico ${v.w > v.h ? 'land' : ''}"></div><b>${esc(v.name)}</b><small>${v.w}×${v.h} · ${num(v.fps, 0)} fps</small><small>${fmt(v.duration, 0)} · ${(v.size / 1e6).toFixed(0)} MB</small></div>`).join('') || '<div class="dim">Im Ordner „videos“ liegt noch nichts. Gib unten einen Pfad ein.</div>';
}
$('#pickGrid').addEventListener('click', e => { const c = e.target.closest('.vcard'); if (c) openVideo(c.dataset.path); });
$('#pickGo').onclick = () => { const v = $('#pickPath').value.trim().replace(/^"|"$/g, ''); if (v) openVideo(v); };
$('#pickPath').addEventListener('keydown', e => { if (e.key === 'Enter') $('#pickGo').click(); });
$('#pickClose').onclick = () => { if (S.p) $('#picker').hidden = true; };
$('#btnPick').onclick = openPicker;

async function openVideo(path) {
  let r;
  try { r = await api('/api/open', { path }); } catch (e) { return toast(e.message, true); }
  $('#picker').hidden = true;
  const finish = async () => {
    S.pid = r.pid; S.p = r.project; S.sel = null; S.hist = []; S.fut = []; S.sugg = []; S.markIn = null; S.t = 0;
    S.wave = await api('/api/wave?pid=' + r.pid);
    S.words = await api('/api/words?pid=' + r.pid).catch(() => []);
    capCache.key = '';
    vid.src = `/media/${r.pid}/proxy.mp4`;
    $('#vidName').textContent = path.split(/[\\/]/).pop();
    try { localStorage.setItem('studio.last', path); } catch (e) { /* egal */ }
    applyThemeVars(); fitStage(); R.all(); fitZoom(); renderLib();
    $('#saveState').textContent = '';
  };
  S.pid = r.pid;
  if (r.job) runJob(r.job, { title: 'Video wird vorbereitet', onDone: finish });
  else finish();
}

/* ---- Bibliothek-Ereignisse */
$('#libList').addEventListener('click', e => {
  const c = e.target.closest('[data-add]'); if (!c || !S.p) return;
  const id = c.dataset.add;
  if (id === '_title') addStudio('title'); else if (id === '_zoom') addStudio('zoom'); else addFx(id);
});
$('#libChips').addEventListener('click', e => { const c = e.target.closest('.chip'); if (c) { S.libGroup = c.dataset.g; renderLib(); } });
$('#libSearch').addEventListener('input', e => { S.libQ = e.target.value; renderLib(); });


/* =========================================================== Echte Effekt-Vorschau (Clip) und Datei-Kacheln */
const clipSig = it => JSON.stringify([it.fx, +it.start.toFixed(2), +it.end.toFixed(2), it.opts || {}, S.p.theme]);

function clipHtml(it) {
  const c = (S.clips || {})[it.id], live = !!LX[it.fx];
  if (c && c.status === 'running') {
    const pr = Math.round((c.progress || 0) * 100);
    return `<div class="clipbox"><div class="bar"><div class="bar-in" style="width:${pr}%"></div></div><span class="dim">Echte Vorschau wird gerechnet … ${pr} %</span></div>`;
  }
  if (c && c.status === 'done') {
    const stale = c.sig !== clipSig(it);
    return `<div class="clipbox"><button class="btn primary" data-playclip="${it.id}">▶ Echte Vorschau ansehen</button> <button class="btn small ghost" data-act="clip">${stale ? 'Neu erstellen' : 'Neu'}</button>${stale ? '<div class="hint">Die Einstellungen haben sich seit dieser Vorschau geändert.</div>' : ''}</div>`;
  }
  if (c && c.status === 'error') return `<div class="clipbox"><div class="warnbox">Vorschau fehlgeschlagen: ${esc(c.error || '')}</div><button class="btn small" data-act="clip">Nochmal</button></div>`;
  return `<div class="clipbox"><button class="btn" data-act="clip">▶ Echte Vorschau erstellen</button><div class="hint">${live ? 'Der Player zeigt eine vereinfachte Animation, die echte siehst du hier.' : 'Der Player zeigt nur eine Hinweiskarte. Die echte Animation siehst du in dieser Vorschau.'}</div></div>`;
}
function updateClipBox() {
  const b = $('#clipBox'), it = findItem(S.sel);
  if (b && it && S.sel.kind === 'fx') b.innerHTML = clipHtml(it);
}
async function requestClip(eid, auto) {
  const it = S.p.effects.find(x => x.id === eid); if (!it) return;
  S.clips = S.clips || {};
  const sig = clipSig(it);
  S.clips[eid] = { status: 'running', progress: 0, sig };
  updateClipBox();
  try {
    await saveNow();
    const r = await api('/api/clip', { pid: S.pid, project: S.p, effect_id: eid });
    for (;;) {
      await new Promise(res => setTimeout(res, 1200));
      const j = await api('/api/job?id=' + r.job);
      S.clips[eid].progress = j.progress;
      if (j.status === 'done') { Object.assign(S.clips[eid], { status: 'done', url: j.result.url }); break; }
      if (j.status === 'error' || j.status === 'cancelled') { S.clips[eid] = { status: 'error', error: j.stage }; break; }
      updateClipBox();
    }
  } catch (e) { S.clips[eid] = { status: 'error', error: e.message }; }
  updateClipBox();
  if (S.clips[eid].status === 'done') { if (auto) toast('Echte Vorschau fertig: im Inspektor „▶ Echte Vorschau ansehen“'); else playClip(eid); }
}
function playClip(eid) {
  const c = (S.clips || {})[eid]; if (!c || !c.url) return;
  const it = S.p.effects.find(x => x.id === eid), spec = it && S.catById[it.fx];
  $('#resTitle').textContent = 'Echte Vorschau' + (spec ? ' · ' + spec.label : '');
  $('#resBody').innerHTML = `<video class="result-vid" src="${c.url}" autoplay loop controls muted></video><div class="hint">540 px, mit deinen Farben, Schriften und Texten. Der fertige Render ist schärfer.</div>`;
  $('#resultModal').hidden = false;
}

async function loadThumbs() {
  for (const box of $$('.thumbs[data-folder]')) {
    const folder = box.dataset.folder;
    if (!folder) { box.innerHTML = ''; continue; }
    try {
      const list = await api('/api/assets?pid=' + S.pid + '&folder=' + encodeURIComponent(folder));
      S.assets = S.assets || {}; S.assets[folder] = list;
      box.innerHTML = list.length ? list.map(a => `<div class="th" title="${esc(a.name)}"><img src="${a.url}">${a.kind === 'video' ? '<i>▶</i>' : ''}<button data-delasset="${esc(a.name)}" data-folder="${esc(folder)}">✕</button></div>`).join('') : '<span class="dim">Keine Dateien im Ordner.</span>';
      ovSig = ''; renderOverlay();
    } catch (e) { /* Ordner leer */ }
  }
}
$('#inspBody').addEventListener('dragover', e => { if (S.tab === 'sel' && e.target.closest('.imgdrop')) { e.preventDefault(); e.target.closest('.imgdrop').classList.add('over'); } });
$('#inspBody').addEventListener('dragleave', e => { const d = e.target.closest('.imgdrop'); if (d) d.classList.remove('over'); });
$('#inspBody').addEventListener('drop', e => {
  const d = S.tab === 'sel' && e.target.closest('.imgdrop'); if (!d) return;
  e.preventDefault(); d.classList.remove('over');
  const it = findItem(S.sel); if (it && S.sel.kind === 'fx') uploadImages(it, d.dataset.drop, [...e.dataTransfer.files]);
});


/* ---- Position verschieben (Schieberegler im Inspektor; zusaetzlich direkt im Bild ziehen) */
function posHtml(it, spec) {
  if (['full', 'cam'].includes(spec.pos)) return '';
  const o = it.opts || {};
  const sl = (k, ico) => `<div class="inline"><span class="dim">${ico}</span><input type="range" data-pos="${k}" min="-0.5" max="0.5" step="0.01" value="${+o[k] || 0}"></div>`;
  return `<div class="field"><label>Position verschieben</label><div style="display:grid;gap:4px">${sl('dx', '←→')}${sl('dy', '↑↓')}</div>
    <div class="inline" style="margin-top:6px"><button class="btn small ghost" data-act="posreset">Zurücksetzen</button><span class="hint" style="margin:0">oder den Effekt direkt im Bild ziehen</span></div></div>`;
}
R.pos = () => {
  const it = findItem(S.sel); if (!it || S.sel.kind !== 'fx') return;
  for (const k of ['dx', 'dy']) { const el = document.querySelector(`[data-pos="${k}"]`); if (el && document.activeElement !== el) el.value = +((it.opts || {})[k] || 0); }
};
