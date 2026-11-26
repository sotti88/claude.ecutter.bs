/* main.js: Start, Tastatur, Kopfzeile, Transport */
'use strict';

$('#btnPlay').onclick = togglePlay;
$('#btnUndo').onclick = undo;
$('#btnRedo').onclick = redo;
$('#btnPreview').onclick = () => startRender('preview');
$('#btnExport').onclick = () => { S.tab = 'export'; R.inspector(); startRender('final'); };
$('#btnStill').onclick = () => requestStill(S.t);
$('#chkSkip').onchange = e => { S.skipCuts = e.target.checked; };
$('#inspTabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { S.tab = b.dataset.tab; R.inspector(); } });

/* Schnitt-Werkzeuge */
function markIn() { S.markIn = S.t; toast(`Anfang bei ${fmt(S.t, 2)} gesetzt. Jetzt O drücken.`); renderTimeline(); }
function markOut() {
  if (S.markIn == null) return toast('Erst I drücken, um den Anfang zu markieren.');
  const c = addCut(Math.min(S.markIn, S.t), Math.max(S.markIn, S.t));
  S.markIn = null; renderTimeline();
  if (c) select('cut', c.id);
}
$('#btnIn').onclick = markIn;
$('#btnOut').onclick = markOut;
$('#btnSugg').onclick = () => { const b = $('#suggBar'); b.hidden = !b.hidden; if (!b.hidden) computeSugg(); else { S.sugg = []; renderClips(); } };
$('#sgClose').onclick = () => { $('#suggBar').hidden = true; S.sugg = []; renderClips(); };
for (const id of ['sgMin', 'sgDb', 'sgPad']) $('#' + id).addEventListener('input', computeSugg);
$('#sgAll').onclick = () => {
  const list = S.sugg.slice(); if (!list.length) return;
  commit(p => list.forEach(s => p.cuts.push({ id: uid(), s: s.s, e: s.e })));
  S.sugg = []; renderSuggInfo(); toast(`${list.length} Pausen herausgeschnitten`);
};

/* Zeitleisten-Zoom */
$('#zRange').oninput = e => { const t = S.t; setZoom(3 * Math.pow(500 / 3, e.target.value / 100)); const x = t * S.pxs; if (x < tlScroll.scrollLeft || x > tlScroll.scrollLeft + tlScroll.clientWidth) tlScroll.scrollLeft = Math.max(0, x - tlScroll.clientWidth / 2); };
$('#zIn').onclick = () => setZoom(S.pxs * 1.4);
$('#zOut').onclick = () => setZoom(S.pxs / 1.4);

/* Tastatur */
window.addEventListener('keydown', e => {
  const tag = (e.target.tagName || '').toLowerCase();
  if (['input', 'textarea', 'select'].includes(tag) || e.target.isContentEditable) return;
  if (!$('#picker').hidden || !$('#busy').hidden) return;
  if (!S.p || S.demo) return;
  const k = e.key.toLowerCase();
  if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); e.shiftKey ? redo() : undo(); return; }
  if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); redo(); return; }
  if ((e.ctrlKey || e.metaKey) && k === 's') { e.preventDefault(); saveNow(); return; }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const fps = S.p.fps || 30;
  if (k === ' ') { e.preventDefault(); togglePlay(); }
  else if (k === 'arrowleft') { e.preventDefault(); seek(S.t - (e.shiftKey ? 1 : 1 / fps)); }
  else if (k === 'arrowright') { e.preventDefault(); seek(S.t + (e.shiftKey ? 1 : 1 / fps)); }
  else if (k === 'home') seek(0);
  else if (k === 'end') seek(dur());
  else if (k === 'i') markIn();
  else if (k === 'o') markOut();
  else if (k === 'delete' || k === 'backspace') {
    if (!S.sel) return;
    const sel = S.sel; S.sel = null;
    commit(p => { const l = { fx: p.effects, title: p.titles, zoom: p.zooms, cut: p.cuts }[sel.kind]; const i = l.findIndex(x => x.id === sel.id); if (i >= 0) l.splice(i, 1); });
  } else if (k === 'escape') { S.markIn = null; setFocusMode(null); select(null); renderTimeline(); }
});

window.addEventListener('resize', () => { fitStage(); renderTimeline(); });
// Knoepfe geben den Fokus ab, damit Leertaste/Entf nicht doppelt wirken
document.addEventListener('click', e => { const b = e.target.closest('button'); if (b) b.blur(); });

/* Start */
(async function init() {
  try {
    [S.cat, S.fonts] = await Promise.all([api('/api/catalog'), api('/api/fonts')]);
  } catch (e) { return toast('Server nicht erreichbar: ' + e.message, true); }
  S.catById = Object.fromEntries(S.cat.effects.map(e => [e.id, e]));
  try {
    const v = await api('/api/version');
    if (v.stale) { const b = document.createElement('div'); b.className = 'stale-bar'; b.innerHTML = 'Dieser Studio-Server läuft mit <b>altem Code</b> (er wurde vor den letzten Änderungen gestartet). Bitte alle Studio-Fenster schließen und <code>.\studio.bat</code> neu starten, sonst fehlen Effekte und Uploads gehen schief.'; document.body.prepend(b); }
  } catch (e) { /* ignorieren */ }
  const mkBar = html => {
    let bar = document.getElementById('updateBar');
    if (!bar) { bar = document.createElement('div'); bar.className = 'update-bar'; bar.id = 'updateBar'; document.body.prepend(bar); }
    bar.innerHTML = html; return bar;
  };
  const finishUpdate = async (bar, note) => {
    bar.innerHTML = 'Fertig. Das Studio startet neu …';
    const v0 = (await api('/api/version')).started;
    await api('/api/restart', {}).catch(() => {});
    for (let i = 0; i < 40; i++) {
      await new Promise(res => setTimeout(res, 1500));
      try { const v = await api('/api/version'); if (v.started !== v0) { if (note) alert(note); return location.reload(); } } catch (e) { /* Server startet gerade */ }
    }
    bar.innerHTML = 'Das Update ist eingespielt. Bitte schließe das Studio-Fenster und öffne das Studio noch einmal (Claude Code: „Öffne das Cutter Studio“).';
  };
  async function zipUpdate(file) {
    try {
      toast('ZIP-Datei wird geprüft …');
      const r = await fetch('/api/update_zip_check?name=' + encodeURIComponent(file.name), { method: 'POST', headers: { 'X-Studio': '1' }, body: file });
      const j = await r.json(); if (j.error) throw new Error(j.error);
      const q = j.newer ? `Version ${j.new_version} wird eingespielt (du hast ${j.current_version}).` : `Diese ZIP-Datei hat die Version ${j.new_version}. Du hast schon ${j.current_version}.`;
      if (!confirm(q + '\n\nDeine Videos, Projekte, Einstellungen und der Schlüssel in der Datei .env bleiben unberührt. Das Studio startet danach neu.\n\nJetzt einspielen?')) return;
      const a = await api('/api/update_zip_apply', {});
      const bar = mkBar('Wird aktualisiert … bitte warten und das Fenster offen lassen.');
      let res = null;
      await runJob(a.job, { title: 'Cutter wird aktualisiert', onDone: x => { res = x || {}; } });
      if (!res) { bar.remove(); return; }
      await finishUpdate(bar, res.skills ? 'Hinweis: In dieser Version wurden auch der Agent oder die Skills geändert. Sag danach Claude Code: „Installiere die aktualisierten Agents und Skills aus dem Cutter-Ordner neu (siehe INSTALL.md).“' : '');
    } catch (e) { toast(e.message, true); }
  }
  api('/api/update').then(u => {
    if (u && u.zip) {
      const b = $('#btnUpdate'); b.hidden = false; b.title = 'Neue Version des Cutters aus einer ZIP-Datei einspielen (deine Version: ' + u.version + ')';
      const inp = document.createElement('input'); inp.type = 'file'; inp.accept = '.zip'; inp.hidden = true; document.body.appendChild(inp);
      b.onclick = () => inp.click();
      inp.onchange = () => { const f = inp.files[0]; inp.value = ''; if (f) zipUpdate(f); };
      return;
    }
    if (!u || !u.enabled || u.error || !u.behind) return;
    const what = u.subjects.slice(0, 3).map(x => '„' + x.replace(/[<>&]/g, '') + '“').join(', ');
    if (u.dirty) { mkBar('Es gibt eine neue Version des Cutters, aber in deinem Ordner wurden Dateien verändert. Bitte lies die Hinweise in STUDIO.md.'); return; }
    const bar = mkBar(`<b>Neue Version verfügbar</b> (${u.behind} Änderung${u.behind > 1 ? 'en' : ''}${what ? ': ' + what : ''}) <button class="btn small primary" id="updNow">Jetzt aktualisieren</button> <button class="btn small ghost" id="updLater">Später</button>`);
    $('#updLater').onclick = () => bar.remove();
    $('#updNow').onclick = async () => {
      bar.innerHTML = 'Wird aktualisiert … bitte warten und das Fenster offen lassen.';
      try {
        const r = await api('/api/update_apply', {});
        let ok = false;
        await runJob(r.job, { title: 'Cutter wird aktualisiert', onDone: () => { ok = true; } });
        if (ok) return finishUpdate(bar);
        bar.innerHTML = 'Das Update konnte nicht eingespielt werden (Details im Fenster davor). Dein Studio funktioniert weiter wie bisher. <button class="btn small ghost" id="updClose">Schließen</button>';
        $('#updClose').onclick = () => bar.remove();
      } catch (e) { bar.innerHTML = 'Update nicht möglich: ' + e.message; }
    };
  }).catch(() => {});
  S.fontById = Object.fromEntries(S.fonts.map(f => [f.id, f]));
  injectFonts(); renderLib(); R.inspector();
  let last = null; try { last = localStorage.getItem('studio.last'); } catch (e) { /* egal */ }
  if (last) { try { await openVideo(last); return; } catch (e) { /* weiter zur Auswahl */ } }
  openPicker();
})();
