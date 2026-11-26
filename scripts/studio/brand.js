/* brand.js: Brandboard-Upload (PDF/Bild), Paletten-Bibliothek, Farbzuordnung, eigene Schriften */
'use strict';

S.palettes = []; S.board = null; S.looks = [];
const palOpen = { looks: false, mine: false };   // eingeklappt ist der Standard
const palSel = { key: null, idx: [] };   // ausgewaehlte Farbfelder (max. 2), key = 'board' oder Paletten-ID

/* ---- Farbrechnung */
const h2r = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const r2h = c => '#' + c.map(v => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')).join('').toUpperCase();
const lumOf = h => { const [r, g, b] = h2r(h).map(v => v / 255); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const satOf = h => { const [r, g, b] = h2r(h); const mx = Math.max(r, g, b), mn = Math.min(r, g, b); return mx ? (mx - mn) / mx : 0; };
const mixH = (a, b, t) => { const B = h2r(b); return r2h(h2r(a).map((v, i) => v + (B[i] - v) * t)); };

const ROLE_LABEL = { primary: 'Hauptfarbe', dark: 'Dunkel', accent: 'Akzent', light: 'Hell', taupe: 'Taupe', sage: 'Salbei' };

/** Verteilt beliebig viele Farben sinnvoll auf die sechs Rollen. */
function autoAssign(cols) {
  const cur = S.p.theme.colors;
  const c = [...new Set(cols.map(x => x.toUpperCase()))];
  if (!c.length) return {};
  if (c.length === 1) return pairAssign(c[0], c[0]);
  const by = [...c].sort((a, b) => lumOf(a) - lumOf(b));
  const out = {};
  const darkest = by[0], lightest = by[by.length - 1];
  out.dark = lumOf(darkest) < 0.25 ? darkest : mixH(by.find(x => satOf(x) > 0.25) || darkest, '#000000', 0.6);
  out.light = lumOf(lightest) > 0.78 ? lightest : mixH(lightest, '#FFFFFF', 0.82);
  const rest = c.filter(x => x !== out.dark && x !== out.light);
  const bySat = arr => [...arr].sort((a, b) => satOf(b) - satOf(a));
  out.primary = bySat(rest.filter(x => lumOf(x) < 0.5))[0] || bySat(rest)[0] || mixH(out.dark, '#FFFFFF', 0.25);
  const r2 = rest.filter(x => x !== out.primary);
  out.accent = [...r2.filter(x => lumOf(x) >= 0.35)].sort((a, b) => lumOf(b) * (0.4 + satOf(b)) - lumOf(a) * (0.4 + satOf(a)))[0] || r2[0] || mixH(out.primary, '#FFFFFF', 0.7);
  const r3 = r2.filter(x => x !== out.accent);
  out.taupe = r3[0] || cur.taupe; out.sage = r3[1] || cur.sage;
  return out;
}
/** Zwei Farben als Paar: dunklere = Hauptfarbe, hellere = Akzent; Dunkel und Hell werden passend abgeleitet. */
function pairAssign(a, b) {
  const [p, ac] = lumOf(a) <= lumOf(b) ? [a, b] : [b, a];
  return { primary: p, accent: ac, dark: mixH(p, '#000000', 0.55), light: mixH(ac, '#FFFFFF', lumOf(ac) > 0.8 ? 0.55 : 0.85) };
}
function applyColors(obj, msg) {
  commit(q => { q.theme.colors = { ...q.theme.colors, ...obj }; q.theme.preset = 'custom'; }, { brand: true });
  applyThemeVars();
  toast(msg || 'Farben übernommen ✓');
}

/* ---- HTML */
const blockColors = key => key === 'board' ? (S.board ? S.board.colors.map(c => c.hex) : []) : ((S.palettes.find(p => p.id === key) || {}).colors || []);

function palBlock(key, title, sub, colors, actions) {
  const sel = palSel.key === key ? palSel.idx : [];
  const chosen = sel.map(i => colors[i]).filter(Boolean);
  let act = '';
  if (chosen.length === 1) act = `<div class="pal-act"><span class="dim">${chosen[0]} zuweisen als</span>${Object.entries(ROLE_LABEL).map(([r, l]) => `<button class="chipbtn" data-assign="${r}">${l}</button>`).join('')}</div>`;
  else if (chosen.length === 2) act = `<div class="pal-act"><button class="btn small primary" data-pair="1">Diese zwei als Paar nutzen</button><span class="dim">dunklere = Hauptfarbe, hellere = Akzent, der Rest wird passend abgeleitet</span></div>`;
  else act = `<div class="pal-act"><span class="dim">Farbe anklicken zum Zuweisen, zwei anklicken für ein passendes Paar.</span></div>`;
  return `<div class="pal" data-pal="${key}"><div class="pal-h"><b>${esc(title)}</b><span class="dim">${sub}</span></div>
    <div class="swrow">${colors.map((h, i) => `<button class="sw-btn ${sel.includes(i) ? 'on' : ''}" data-sw="${i}" style="background:${h}" title="${h}"><span>${h.slice(1)}</span></button>`).join('')}</div>
    ${act}<div class="pal-btns"><button class="btn small" data-auto="1">Automatisch zuordnen</button>${actions || ''}</div></div>`;
}

function brandBoardHtml() {
  let h = `<div class="sectitle">Brandboard hochladen</div>
    <input type="file" id="bbFile" accept=".pdf,.png,.jpg,.jpeg,.webp" style="display:none">
    <div class="drop" id="bbDrop"><b>PDF oder Bild hierher ziehen</b><span class="dim">oder klicken. Farben und Schriftnamen werden ausgelesen, nichts verlässt deinen Rechner.</span></div>`;
  if (S.board) {
    h += palBlock('board', 'Aus „' + S.board.name + '“', `${S.board.colors.length} Farben`, S.board.colors.map(c => c.hex),
      `<input type="text" id="palName" class="mini" value="${esc(S.board.name)}" placeholder="Name"><button class="btn small" data-savepal="board">Als Palette speichern</button>`);
    if (S.board.fonts.length) {
      h += `<div class="lbl" style="margin-top:12px">Schriften im Brandboard</div>` + S.board.fonts.map(f => f.match
        ? `<div class="bfont"><span><b>${esc(f.name)}</b> <span class="tag brand">vorhanden</span></span><span>${[['head', 'Headline'], ['accent', 'Akzent'], ['body', 'Text']].map(([r, l]) => `<button class="chipbtn" data-usefont="${f.match}:${r}">${l}</button>`).join('')}</span></div>`
        : `<div class="bfont"><span><b>${esc(f.name)}</b> <span class="tag">fehlt</span></span><span><button class="chipbtn" data-gf="${esc(f.family || f.name)}">Von Google Fonts laden</button></span></div><div class="hint" style="margin:0 0 4px">Bezahlschrift? Dann die .ttf/.otf-Datei unten bei den Schriften hinzufügen.</div>`).join('');
    }
  }
  h += `<div class="sectitle">Farb-Looks</div>`;
  h += psec('looks', 'Marken-Looks', S.looks.length, S.looks.map(lookRow).join(''));
  h += psec('mine', 'Meine Paletten', S.palettes.length, S.palettes.length ? S.palettes.map(p => palBlock(p.id, p.name, `${p.colors.length} Farben`, p.colors, `<button class="btn small ghost danger" data-delpal="${p.id}">Löschen</button>`)).join('')
    : '<div class="hint">Noch keine gespeicherten Paletten.</div>');
  h += `<div class="field" style="margin-top:10px"><label>Hex-Codes einfügen</label><textarea id="hexPaste" rows="2" placeholder="z. B. #6E1D1D #EAD7C3 #3E0F0F  (auch aus einer Nachricht kopiert)"></textarea>
    <div class="inline" style="margin-top:6px"><input type="text" id="hexName" placeholder="Name der Palette" style="flex:1"><button class="btn small" data-hexsave="1">Speichern</button></div></div>`;
  return h;
}

/* ---- Marken-Looks (Farbkombinationen aus der Excel-Liste) und einklappbare Bereiche */
const psec = (key, title, n, body) => `<button class="fsec ${palOpen[key] ? 'open' : ''}" data-psec="${key}"><i>▸</i><span>${title}</span><b>${n}</b></button>` + (palOpen[key] ? `<div class="fsec-body">${body}</div>` : '');
const lookRow = l => `<div class="look"><div class="look-top"><div><b>${esc(l.name)}</b><div class="look-note">${esc(l.note)}</div></div><button class="btn small" data-uselook="${l.id}">Verwenden</button></div><div class="look-sw">${l.colors.map(c => `<span style="background:${c}" title="${c}"></span>`).join('')}</div></div>`;

/* ---- Speicher */
async function savePalettes() { await api('/api/palettes', { palettes: S.palettes }); }

/* ---- Ereignisse */
async function readBoard(file) {
  if (!file) return;
  toast('Brandboard wird gelesen …');
  try {
    const r = await fetch('/api/brandboard?name=' + encodeURIComponent(file.name), { method: 'POST', headers: { 'X-Studio': '1' }, body: file });
    const j = await r.json(); if (j.error) throw new Error(j.error);
    S.board = j; palSel.key = null; palSel.idx = [];
    if (S.tab === 'brand') R.brand();
    toast(`${j.colors.length} Farben${j.fonts.length ? ', ' + j.fonts.length + ' Schriften' : ''} gefunden ✓`);
  } catch (e) { toast(e.message, true); }
}

$('#inspBody').addEventListener('click', async e => {
  if (S.tab !== 'brand') return;
  const t = e.target;
  if (t.closest('#bbDrop')) return $('#bbFile').click();
  const act2 = t.closest('[data-act2]');
  if (act2 && act2.dataset.act2 === 'addfont') return $('#fontFile').click();
  const block = t.closest('[data-pal]');
  const key = block && block.dataset.pal;
  const sw = t.closest('[data-sw]');
  if (sw) {
    const i = +sw.dataset.sw;
    if (palSel.key !== key) { palSel.key = key; palSel.idx = []; }
    palSel.idx = palSel.idx.includes(i) ? palSel.idx.filter(x => x !== i) : [...palSel.idx, i].slice(-2);
    return R.brand();
  }
  const cols = key ? blockColors(key) : [];
  const as = t.closest('[data-assign]');
  if (as) { const c = cols[palSel.idx[0]]; return applyColors({ [as.dataset.assign]: c }, `${c} als ${ROLE_LABEL[as.dataset.assign]} gesetzt ✓`); }
  if (t.closest('[data-pair]')) return applyColors(pairAssign(cols[palSel.idx[0]], cols[palSel.idx[1]]), 'Paar übernommen: Haupt-, Akzent-, Dunkel- und Hell-Farbe gesetzt ✓');
  if (t.closest('[data-auto]')) return applyColors(autoAssign(cols), 'Palette automatisch zugeordnet ✓ (Feinschliff bei den Farben darunter)');
  const sp = t.closest('[data-savepal]');
  if (sp && S.board) {
    const name = ($('#palName').value || S.board.name || 'Palette').trim();
    S.palettes.push({ id: uid(), name, colors: S.board.colors.map(c => c.hex), source: 'brandboard' });
    palOpen.mine = true; await savePalettes(); toast('Palette gespeichert ✓'); return R.brand();
  }
  const dp = t.closest('[data-delpal]');
  if (dp && confirm('Palette löschen?')) { S.palettes = S.palettes.filter(p => p.id !== dp.dataset.delpal); await savePalettes(); palSel.key = null; return R.brand(); }
  if (t.closest('[data-hexsave]')) {
    const codes = [...new Set(($('#hexPaste').value.match(/#?[0-9a-fA-F]{6}\b/g) || []).map(x => ('#' + x.replace('#', '')).toUpperCase()))];
    if (!codes.length) return toast('Keine Hex-Codes gefunden (z. B. #6E1D1D)', true);
    S.palettes.push({ id: uid(), name: ($('#hexName').value || 'Palette ' + (S.palettes.length + 1)).trim(), colors: codes, source: 'hex' });
    palOpen.mine = true; await savePalettes(); toast(`${codes.length} Farben gespeichert ✓`); return R.brand();
  }
  const uf = t.closest('[data-usefont]');
  if (uf) { const [id, role] = uf.dataset.usefont.split(':'); commit(q => { q.theme.fonts[role] = id; q.theme.preset = 'custom'; }, { brand: true }); applyThemeVars(); toast('Schrift gesetzt ✓'); }
});

$('#inspBody').addEventListener('change', async e => {
  if (S.tab !== 'brand') return;
  if (e.target.id === 'bbFile') { const f = e.target.files[0]; e.target.value = ''; readBoard(f); }
  if (e.target.id === 'fontFile') {
    const files = [...e.target.files]; e.target.value = ''; if (!files.length) return;
    let n = 0;
    for (const f of files) {
      try {
        toast(`Lade ${f.name} …`);
        const r = await fetch('/api/font?name=' + encodeURIComponent(f.name), { method: 'POST', headers: { 'X-Studio': '1' }, body: f });
        const j = await r.json(); if (j.error) throw new Error(f.name + ': ' + j.error);
        S.fonts = j.fonts; S.fontById = Object.fromEntries(j.fonts.map(x => [x.id, x])); n += j.added.length;
      } catch (err) { toast(err.message, true); }
    }
    if (n) { injectFonts(); fontQ = ''; R.brand(); toast(`${n} Schrift${n > 1 ? 'en' : ''} als Standard hinzugefügt ✓`); }
  }
});

const dz = () => $('#bbDrop');
$('#inspBody').addEventListener('dragover', e => { if (S.tab === 'brand' && e.target.closest('#bbDrop')) { e.preventDefault(); dz().classList.add('over'); } });
$('#inspBody').addEventListener('dragleave', e => { if (dz()) dz().classList.remove('over'); });
$('#inspBody').addEventListener('drop', e => { if (S.tab === 'brand' && e.target.closest('#bbDrop')) { e.preventDefault(); dz().classList.remove('over'); readBoard(e.dataTransfer.files[0]); } });
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => e.preventDefault());

(async () => {
  try { S.palettes = await api('/api/palettes'); } catch (e) { S.palettes = []; }
  try { S.looks = await (await fetch('/looks.json')).json(); } catch (e) { S.looks = []; }
})();
$('#inspBody').addEventListener('click', e => {
  if (S.tab !== 'brand') return;
  const ps = e.target.closest('[data-psec]');
  if (ps) { palOpen[ps.dataset.psec] = !palOpen[ps.dataset.psec]; return R.brand(); }
  const ul = e.target.closest('[data-uselook]');
  if (ul) { const l = S.looks.find(x => x.id === ul.dataset.uselook); applyColors(autoAssign(l.colors), `Look „${l.name}“ übernommen ✓ (Feinschliff bei den Farben darunter)`); }
});


/* ---- Schriftliste mit Suche (Studio, hinzugefuegte, Rechner) */
let fontQ = '';
const fontOpen = { studio: false, custom: false };   // eingeklappt ist der Standard
function fontListHtml() {
  const q = fontQ.trim().toLowerCase(), th = S.p.theme, cur = th.fonts[fontRole];
  const hit = f => !q || (f.label + ' ' + (f.family || '') + ' ' + f.id).toLowerCase().includes(q);
  const card = f => `<div class="fontcard ${cur === f.id ? 'on' : ''}" data-font="${esc(f.id)}" title="${esc(f.label)}"><div class="sample" style="font-family:${fontFam(f.id)}">${esc(f.label)}</div><small>${f.src === 'system' ? 'Rechner' : f.src === 'user' ? 'hinzugefügt' : f.src === 'custom' ? 'eigene' : 'Studio'}${f.note ? ' · ' + esc(f.note) : ''}${f.style && !/regular/i.test(f.style) ? ' · ' + esc(f.style) : ''}</small></div>`;
  const sec = (key, title, items, open) => `<button class="fsec ${open ? 'open' : ''}" data-fsec="${key}"><i>▸</i><span>${title}</span><b>${items.length}</b></button>` + (open ? `<div class="fsec-body">${items.slice(0, 60).map(card).join('')}${items.length > 60 ? '<div class="hint">… weitere, Suche eingrenzen</div>' : ''}</div>` : '');
  const all = S.fonts.filter(hit);
  const studio = all.filter(f => f.src === 'studio' || f.src === 'user'), custom = all.filter(f => f.src === 'custom');
  const sysAll = S.fonts.filter(f => f.src === 'system'), sysHit = q.length >= 2 ? sysAll.filter(hit) : [];
  let h = '';
  const c = S.fonts.find(f => f.id === cur);
  if (c) h += `<div class="lbl" style="margin-top:2px">Ausgewählt</div>${card(c)}`;
  if (studio.length) h += sec('studio', 'Studio-Schriften', studio, !!q || fontOpen.studio);
  if (custom.length) h += sec('custom', 'Meine Schriften', custom, !!q || fontOpen.custom);
  if (sysHit.length) h += sec('system', 'Auf diesem Rechner', sysHit, true);
  else if (!q && sysAll.length) h += `<div class="hint" style="margin-top:6px">+ ${sysAll.length} Schriften deines Rechners: oben den Namen eingeben.</div>`;
  if (q.length >= 3 && !studio.length && !custom.length && !sysHit.length) h += `<div class="hint">Nichts gefunden.</div><button class="btn small" data-gf="${esc(fontQ.trim())}">„${esc(fontQ.trim())}“ bei Google Fonts suchen</button>`;
  return h;
}
$('#inspBody').addEventListener('click', e => {
  const s = S.tab === 'brand' && e.target.closest('[data-fsec]');
  if (!s) return;
  const k = s.dataset.fsec;
  if (k in fontOpen) fontOpen[k] = !fontOpen[k];
  $('#fontList').innerHTML = fontListHtml();
});
$('#inspBody').addEventListener('input', e => {
  if (S.tab === 'brand' && e.target.id === 'fontSearch') { fontQ = e.target.value; $('#fontList').innerHTML = fontListHtml(); }
});

/* ---- Google Fonts */
async function loadGoogleFont(family) {
  family = (family || '').trim();
  if (!family) return toast('Bitte einen Schriftnamen eingeben', true);
  if (!confirm(`„${family}“ von Google Fonts laden?

Dafür wird eine Internetverbindung genutzt. Übertragen wird nur der Schriftname, die Schrift ist frei (offene Lizenz).`)) return;
  toast('Lade Schrift …');
  try {
    const j = await api('/api/gfont', { family });
    S.fonts = j.fonts; S.fontById = Object.fromEntries(j.fonts.map(x => [x.id, x])); injectFonts();
    const cand = j.added.map(i => S.fontById[i]).filter(Boolean);
    const bf = S.board && S.board.fonts.find(f => (f.family || f.name).toLowerCase() === family.toLowerCase());
    const want = ((bf && bf.name.match(/(thin|extralight|light|regular|medium|semibold|extrabold|bold|black)/i)) || [])[1] || 'regular';
    const plain = cand.filter(f => !/italic/i.test(f.style + f.id));
    const pick = (cand.find(f => /wght/i.test(f.id) && !/italic/i.test(f.id)) || plain.find(f => f.style.replace(/\s/g, '').toLowerCase() === want.toLowerCase()) || plain.find(f => f.style.toLowerCase() === 'regular') || plain[0] || cand[0] || {}).id;
    const fam = family.toLowerCase();
    if (S.board) S.board.fonts.forEach(f => { if (!f.match && ((f.family || f.name).toLowerCase() === fam)) f.match = pick; });
    fontQ = family;
    R.brand();
    toast(`„${family}“ hinzugefügt ✓ (${j.added.length} Datei${j.added.length > 1 ? 'en' : ''})`);
  } catch (err) { toast(err.message, true); }
}
$('#inspBody').addEventListener('click', e => {
  if (S.tab !== 'brand') return;
  const g = e.target.closest('[data-gf]');
  if (g) return loadGoogleFont(g.dataset.gf);
  if (e.target.closest('[data-gf-input]')) loadGoogleFont($('#gfName').value);
});
