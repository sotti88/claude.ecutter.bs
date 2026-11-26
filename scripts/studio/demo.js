/* demo.js: "Schaufenster": das Studio fuehrt sich selbst vor (zum Abfilmen), schnell und bunt.
   Arbeitet auf einer Kopie, am Ende ist alles wie vorher. */
'use strict';

S.demo = false; S.demoLoop = null;
let demoRun = 0;
const sleep = ms => new Promise(r => setTimeout(r, ms));
class DemoStop extends Error {}

function setBanner(n, total, title, sub) {
  const b = $('#demoBanner');
  b.hidden = false;
  $('.db-title', b).textContent = title;
  $('.db-sub', b).textContent = sub || '';
  $('.db-dots', b).innerHTML = Array.from({ length: total }, (_, i) => `<i class="${i < n ? 'on' : ''}"></i>`).join('');
}
const flash = el => { if (!el) return; el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 900); };
const findFont = label => S.fonts.find(f => f.label === label) || S.fonts.find(f => f.label.toLowerCase().startsWith(label.toLowerCase()) && !/italic|oblique|kursiv/i.test(f.label + f.style));

/* Effekt-Zugaben pro Takt: Farbwisch, Einschlag (Zoom + Blitz), Konfetti in den Markenfarben */
function punch() {
  const st = $('#stage');
  st.classList.remove('punch'); void st.offsetWidth; st.classList.add('punch');
  const wipe = document.createElement('div'); wipe.className = 'fx-wipe'; st.appendChild(wipe); setTimeout(() => wipe.remove(), 700);
  const cols = ['var(--c-primary)', 'var(--c-accent)', 'var(--c-light)', 'var(--c-primary)', 'var(--c-accent)'];
  for (let i = 0; i < 26; i++) {
    const c = document.createElement('i'); c.className = 'fx-confetti';
    const ang = Math.random() * Math.PI * 2, r = 30 + Math.random() * 60;
    c.style.cssText = `background:${cols[i % cols.length]};--dx:${Math.cos(ang) * r}cqw;--dy:${Math.sin(ang) * r * 0.9 - 10}cqw;--rot:${Math.random() * 900 - 450}deg;animation-delay:${Math.random() * 0.12}s`;
    st.appendChild(c); setTimeout(() => c.remove(), 1400);
  }
}

/* Die Montage: jeder Takt wechselt Look, Schriften, Titeltext, Titelstil und Effekt */
const VARIANTS = {
  v1: {
    key: 'v1', styles: ['box', 'glass', 'light'],
    heads: ['Playfair Display', 'Anton', 'Archivo Black', 'Cocogoose Condensed', 'Public Sans', 'Bulgash', 'Montserrat', 'Marathon'],
    accents: ['Sondra Script', 'Californian Signature', 'Cormorant Garamond Kursiv', 'Playfair Display Kursiv', 'Instrument Serif Kursiv'],
    bodies: ['Montserrat', 'Inter', 'Cormorant Garamond', 'Public Sans'],
    beats: [
      { fx: 'orbit', opts: { count: 6, speed: 1.6 }, title: 'Deine *Reels* im Orbit', look: 'look07' },
      { fx: 'checklist', opts: { title: 'Dein Plan', text: 'Hook schreiben|Szene planen|Posten' }, title: 'Dein *Plan*', look: 'look14', move: true },
      { fx: 'reject-stamp', opts: { text: 'Schluss damit', angle: -8 }, title: 'Schluss mit *Chaos*', look: 'look30' },
      { fx: 'backdrop-word', opts: { text: 'FOKUS' }, title: 'Mehr *Fokus*', look: 'look20', top: true },
      { fx: 'liquid-glass-graph', opts: { text: 'Reichweite', from: '12K', to: '197K' }, title: 'Sichtbar *werden*', look: 'look34' },
      { type: 'zoom', title: 'Rein und *raus*' },
      { fx: 'countdown-flip', opts: { from: 3 }, title: 'Los *geht’s*', look: 'look45', top: true },
      { fx: 'led-sign', opts: { text: 'Weniger|Aber besser' }, title: 'Weniger *ist* mehr', look: 'look03', top: true },
      { fx: 'messages', opts: { text: 'Hast du kurz Zeit?|Das musst du sehen!', title: 'Nachrichten' }, title: 'Das *Gespräch* startet', look: 'look36' },
      { fx: 'orbit', opts: { count: 5, speed: 2.2 }, title: 'Dein *Look* dreht sich', look: 'look44' },
      { fx: 'checklist', opts: { title: 'Heute', text: 'Mut|Klarheit|Umsetzung' }, title: '*Mut* zuerst', look: 'look23' },
      { fx: 'backdrop-word', opts: { text: 'JETZT' }, title: '*Jetzt* starten', look: 'look41', top: true },
      { fx: 'reject-stamp', opts: { text: 'Genau so', angle: 7 }, title: 'Genau *so*', look: 'look50' },
    ],
  },
  /* Variante 2: kuehler, kraeftiger, mit sichtbarem Handschnitt */
  v2: {
    key: 'v2', manualCuts: true, styles: ['light', 'glass', 'box'],
    heads: ['Archivo Black', 'Montserrat', 'Cocogoose Condensed', 'Marathon', 'Anton', 'Public Sans'],
    accents: ['Californian Signature', 'Sondra Script', 'Instrument Serif Kursiv'],
    bodies: ['Inter', 'Montserrat', 'Public Sans'],
    beats: [
      { fx: 'countdown-flip', opts: { from: 3 }, title: 'Bereit für *mehr*?', look: 'look06', top: true },
      { fx: 'messages', opts: { text: 'Neue Anfrage!|Deal abgeschlossen', title: 'Posteingang' }, title: 'Neue *Kunden*', look: 'look16' },
      { fx: 'orbit', opts: { count: 7, speed: 2.0 }, title: 'Dein *Content* kreist', look: 'look22', move: true },
      { fx: 'liquid-glass-graph', opts: { text: 'Umsatz', from: '4K', to: '28K' }, title: 'Mehr *Umsatz*', look: 'look28' },
      { type: 'zoom', title: 'Näher *ran*' },
      { fx: 'reject-stamp', opts: { text: 'Gebucht!', angle: -6 }, title: '*Ausgebucht*', look: 'look12' },
      { fx: 'checklist', opts: { title: 'Dein Weg', text: 'Angebot|Termin|Start' }, title: 'In *3 Schritten*', look: 'look26' },
      { fx: 'led-sign', opts: { text: 'Mehr|Wirkung' }, title: 'Echte *Wirkung*', look: 'look43', top: true },
      { fx: 'backdrop-word', opts: { text: 'WOW' }, title: 'Das *sitzt*', look: 'look35', top: true },
      { fx: 'orbit', opts: { count: 4, speed: 2.6 }, title: 'Immer *in Bewegung*', look: 'look46' },
      { fx: 'checklist', opts: { title: 'Dein Video', text: 'Idee|Skript|Dreh|Schnitt' }, title: 'Vom *Plan* zum Reel', look: 'look29' },
      { fx: 'backdrop-word', opts: { text: 'MACHEN' }, title: '*Einfach* machen', look: 'look41', top: true },
      { fx: 'reject-stamp', opts: { text: 'Fertig', angle: 8 }, title: '*Fertig* ist besser', look: 'look01' },
    ],
  },
};

async function runDemo() {
  if (!S.p || S.demo) return;
  const run = ++demoRun, snapP = snap(), snapTab = S.tab;
  const W = async ms => { await sleep(ms); if (!S.demo || run !== demoRun) throw new DemoStop(); };
  S.demo = true; S.sel = null; S.hist = []; S.fut = [];
  document.body.classList.add('demo');
  vid.muted = !$('#demoSound').checked;
  S.p.cuts = []; S.p.effects = []; S.p.titles = []; S.p.zooms = []; S.sugg = []; S.markIn = null;
  S.p.captions.on = false;
  R.all();
  const V = VARIANTS[$('#demoVariant').value] || VARIANTS.v1; document.body.classList.toggle('demo-v2', V.key === 'v2');
  const heads = V.heads.map(findFont).filter(Boolean), accents = V.accents.map(findFont).filter(Boolean), bodies = V.bodies.map(findFont).filter(Boolean);
  const total = 6; let n = 0;
  try {
    // Schriften vorladen, damit beim Wechsel nichts aufblitzt
    await Promise.all([...heads, ...accents, ...bodies].map(f => document.fonts.load(`24px ${fontFam(f.id)}`).catch(() => 0)));
    for (let i = 3; i > 0; i--) { setBanner(0, total, `Start in ${i}`, 'Cutter Studio'); await W(600); }
    const D = dur();
    const loopAt = (a, b) => { S.demoLoop = [a, b]; seek(a); vid.play(); };

    // Die Hand: ein sichtbarer Mauszeiger, der alles anklickt
    const cur = $('#demoCursor'); cur.hidden = false;
    const cursorAt = (x, y, ms) => { cur.style.transitionDuration = ms + 'ms'; cur.style.transform = `translate(${x - 4}px, ${y - 3}px)`; };
    const cursorTo = async (el, ms = 380, dx = 0.5, dy = 0.5) => { const r = el.getBoundingClientRect(); cursorAt(r.left + r.width * dx, r.top + r.height * dy, ms); await W(ms); };
    const cursorClick = async el => { cur.classList.add('click'); await W(90); cur.classList.remove('click'); flash(el); el.click(); };
    cursorAt(innerWidth * 0.45, innerHeight * 0.55, 0);

    // 1 Pausen finden (Zeiger klickt die Knoepfe)
    setBanner(++n, total, 'Schneiden', 'Pausen automatisch finden');
    S.tab = 'sel'; R.inspector(); seek(0.3); vid.play();
    await cursorTo($('#btnSugg'), 500); await cursorClick($('#btnSugg'));
    $('#sgMin').value = 0.3; $('#sgDb').value = -34; $('#sgPad').value = 0.08; computeSugg(); await W(700);
    if (S.sugg.length) { const bt = $('#sgAll'); await cursorTo(bt, 350); await cursorClick(bt); await W(700); }
    $('#suggBar').hidden = true; S.sugg = []; renderClips();

    // 1b Der Zeiger markiert Saetze auf der Schnitt-Spur und schneidet sie sichtbar heraus
    const dragCut = async (t0, t1, label) => {
      setBanner(n, total, 'Schneiden', label);
      const lane = L.cut, inner = tlInner.getBoundingClientRect(), lr = lane.getBoundingClientRect();
      const xAt = t => inner.left + t * S.pxs, y = lr.top + lr.height / 2;
      seek(Math.max(0, t0 - 0.6)); vid.play();
      cursorAt(xAt(t0), y, 420); await W(450);
      cur.classList.add('click'); await W(100);
      const ghost = document.createElement('div'); ghost.className = 'cut'; ghost.style.pointerEvents = 'none';
      ghost.style.left = t0 * S.pxs + 'px'; ghost.style.width = '0px'; lane.appendChild(ghost);
      for (let k = 1; k <= 10; k++) { const t = t0 + (t1 - t0) * k / 10; ghost.style.width = (t - t0) * S.pxs + 'px'; cursorAt(xAt(t), y, 45); await W(45); }
      cur.classList.remove('click'); await W(110);
      ghost.remove();
      const c = addCut(t0, t1); if (c) select('cut', c.id);
      await W(350);
      seek(Math.max(0, t0 - 0.9)); vid.play(); await W(900);   // die Wiedergabe springt ueber die Luecke
      S.sel = null; R.timeline();
    };
    {
      const ws = S.words, nw = ws.length, regs = nw > 30
        ? [[ws[Math.floor(nw * 0.28)].s - 0.05, ws[Math.floor(nw * 0.28) + 5].e + 0.05], [ws[Math.floor(nw * 0.66)].s - 0.05, ws[Math.floor(nw * 0.66) + 4].e + 0.05]]
        : [[D * 0.3, D * 0.3 + 2.2], [D * 0.66, D * 0.66 + 1.8]];
      await dragCut(regs[0][0], regs[0][1], 'Satz markieren und herausschneiden');
      await dragCut(regs[1][0], regs[1][1], 'Noch ein Versprecher: raus damit');
    }

    // 2 Montage: links Effekt aussuchen, rechts Look und Schrift
    const cutsNow = mergedCuts();  // inkl. Handschnitte
    const pick = i => {   // gleichmaessig verteilt; liegt der Start in einem Schnitt, dahinter weiterrutschen
      let x = 1 + i * ((D - 5.5) / (V.beats.length - 1));
      const c = cutsNow.find(c => x >= c[0] - 0.05 && x < c[1]); if (c) x = c[1] + 0.1;
      return clamp(x, 0, Math.max(0, D - 3.5));
    };
    S.libGroup = 'Alle'; S.libQ = ''; $('#libSearch').value = ''; renderLib();
    S.tab = 'brand'; palOpen.looks = true; fontOpen.studio = true; fontOpen.custom = true; fontRole = 'head'; fontQ = ''; R.inspector();
    setBanner(++n, total, 'Effekte, Looks, Schriften', 'Links wird der Effekt gewählt, rechts Look und Schrift');
    await W(500);
    let tIdx = 0;
    for (const [i, b] of V.beats.entries()) {
      if (b.type === 'zoom') {   // Zoom-Push: rein und wieder raus
        const x = pick(i), zc = document.querySelector('#libList [data-add="_zoom"]');
        setBanner(n, total, 'Zoom-Push', 'Langsam rein, sanft wieder raus');
        if (zc) { zc.scrollIntoView({ block: 'center' }); await cursorTo(zc, 340, 0.75, 0.5); }
        loopAt(x, x + 3.7);
        if (zc) await cursorClick(zc); else addStudio('zoom');
        const zid = S.p.zooms[S.p.zooms.length - 1].id;
        commit(p => { const q = p.zooms.find(q => q.id === zid); q.start = x + 0.2; q.end = x + 3.5; q.zoom = 1.3; q.fx = 0.5; q.fy = 0.4; }, { noInsp: true });
        commit(p => p.titles.push({ id: uid(), start: x + 0.4, end: x + 3.3, text: b.title || 'Rein und *raus*', style: V.styles[tIdx++ % V.styles.length], y: 0.1, size: 0.095, font: 'head' }), { noInsp: true });
        punch(); await W(3700); continue;
      }
      const spec = S.catById[b.fx]; if (!spec) continue;
      const x = pick(i), look = S.looks.find(l => l.id === b.look) || S.looks[(i * 7) % Math.max(S.looks.length, 1)];
      const t0 = performance.now(), dEff = b.move ? 3.2 : 1.35;
      // a) links: Effekt anklicken
      const card = document.querySelector(`#libList [data-add="${b.fx}"]`);
      if (card) { card.scrollIntoView({ block: 'center' }); await cursorTo(card, 340, 0.75, 0.5); }
      loopAt(x, x + (b.move ? 3.8 : 1.95));
      if (card) await cursorClick(card); else addFx(b.fx);
      const eid = S.p.effects[S.p.effects.length - 1].id, es = x + 0.5;
      commit(p => { const e = p.effects.find(e => e.id === eid); e.start = es; e.end = es + dEff; e.opts = { ...b.opts }; e.ts = b.move ? 1.2 : 2.3; }, { noInsp: true });
      commit(p => p.titles.push({ id: uid(), start: es, end: es + dEff, text: b.title, style: V.styles[tIdx++ % V.styles.length], y: b.top ? 0.88 : 0.1, size: 0.095, font: 'head' }), { noInsp: true });
      punch(); setBanner(n, total, spec.label, look ? look.name : '');
      // b) rechts: Look anklicken (Farben wechseln waehrend der Effekt laeuft)
      const lel = look && document.querySelector(`#inspBody [data-uselook="${look.id}"]`);
      if (lel) { lel.scrollIntoView({ block: 'center' }); await cursorTo(lel, 330, 0.8, 0.3); await cursorClick(lel); }
      // c) rechts: Schrift anklicken
      const present = [...document.querySelectorAll('#fontList [data-font]')].map(e => e.dataset.font);
      const hf = heads.slice(i).concat(heads.slice(0, i)).find(f => present.includes(f.id)) || heads[0];
      const fel = hf && document.querySelector(`#fontList [data-font="${CSS.escape(hf.id)}"]`);
      if (fel) { fel.scrollIntoView({ block: 'center' }); await cursorTo(fel, 330, 0.7, 0.45); await cursorClick(fel); }
      const acc = accents[i % accents.length], body = bodies[i % bodies.length];
      commit(q => { if (acc) q.theme.fonts.accent = acc.id; if (body) q.theme.fonts.body = body.id; }, { brand: true, noInsp: true, quiet: true });
      applyThemeVars();
      setBanner(n, total, spec.label, `${look ? look.name : ''} · ${hf ? hf.label : ''}`);
      if (b.move) {   // Position aendern: der Zeiger zieht den Effekt im Bild an eine andere Stelle
        setBanner(n, total, spec.label, 'Position ändern: Effekt im Bild ziehen');
        S.sel = { kind: 'fx', id: eid }; renderOverlay();
        const st = document.getElementById('stage'), r = st.getBoundingClientRect();
        const A = [r.left + r.width * 0.55, r.top + r.height * 0.72], Bp = [r.left + r.width * 0.38, r.top + r.height * 0.30];
        cursorAt(A[0], A[1], 380); await W(420);
        cur.classList.add('click'); await W(90);
        st.dispatchEvent(new PointerEvent('pointerdown', { clientX: A[0], clientY: A[1], bubbles: true, pointerId: 7 }));
        for (let k = 1; k <= 12; k++) {
          const x2 = A[0] + (Bp[0] - A[0]) * k / 12, y2 = A[1] + (Bp[1] - A[1]) * k / 12;
          cursorAt(x2, y2, 45); window.dispatchEvent(new PointerEvent('pointermove', { clientX: x2, clientY: y2, bubbles: true, pointerId: 7 })); await W(45);
        }
        window.dispatchEvent(new PointerEvent('pointerup', { clientX: Bp[0], clientY: Bp[1], bubbles: true, pointerId: 7 }));
        cur.classList.remove('click'); S.sel = null; renderOverlay();
      }
      const rest = (b.move ? 3900 : 1850) - (performance.now() - t0); if (rest > 0) await W(rest);
    }
    S.sel = null; R.timeline();

    // 3 Untertitel (Zeiger waehlt Reiter und Stil)
    if (S.words.length) {
      setBanner(++n, total, 'Untertitel Wort für Wort', 'Stil frei wählbar');
      const w0 = S.words.find(w => w.s > 1) || S.words[0];
      commit(p => { p.titles = []; p.effects = []; p.captions.on = true; }, { noInsp: true });
      loopAt(Math.max(0, w0.s - 0.3), w0.s + 8);
      const tab = document.querySelector('#inspTabs [data-tab="caps"]'); await cursorTo(tab, 450); await cursorClick(tab); await W(300);
      for (const v of ['box', 'color', 'box']) {
        const sel = $('#cStyle'); if (!sel) break;
        await cursorTo(sel, 350); flash(sel); sel.value = v; sel.dispatchEvent(new Event('input', { bubbles: true })); punch(); await W(950);
      }
    }
    cur.hidden = true;

    // 4 Ergebnis + Abschluss
    S.demoLoop = null; vid.pause();
    const res = '/media/' + S.pid + '/demo/result.mp4';
    let has = false; try { has = (await fetch(res, { headers: { Range: 'bytes=0-0' } })).ok; } catch (e) { /* kein Ergebnisvideo */ }
    if (has) {
      setBanner(++n, total, 'Das fertige Video', 'Schnitt, Effekte, Marken-Look, Untertitel');
      $('#resTitle').textContent = 'Ergebnis';
      $('#resBody').innerHTML = `<video class="result-vid" src="${res}" autoplay ${$('#demoSound').checked ? '' : 'muted'} loop></video>`;
      $('#resultModal').hidden = false; await W(4500);
      $('#resultModal').hidden = true; $('#resBody').innerHTML = '';
    }
    setBanner(total, total, 'Cutter Studio', 'Schneiden. Gestalten. Veröffentlichen.'); await W(1600);
  } catch (e) {
    if (!(e instanceof DemoStop)) { console.error(e); toast('Schaufenster angehalten: ' + e.message, true); }
  } finally {
    S.demo = false; S.demoLoop = null; if (run === demoRun) demoRun++;
    document.body.classList.remove('demo', 'demo-v2'); $('#demoBanner').hidden = true; $('#demoCursor').hidden = true;
    $('#resultModal').hidden = true; $('#resBody').innerHTML = ''; $('#suggBar').hidden = true; S.sugg = [];
    vid.pause(); vid.muted = false;
    S.p = JSON.parse(snapP); S.sel = null; S.tab = snapTab; S.hist = []; S.fut = [];
    applyThemeVars(); R.all(); R.brand(); renderLib(); fitZoom();
    $('#saveState').textContent = '';
  }
}
function stopDemo() { S.demo = false; }

$('#btnDemo').onclick = () => (S.demo ? stopDemo() : runDemo());
$('#demoStop').onclick = stopDemo;
window.addEventListener('keydown', e => { if (e.key === 'Escape' && S.demo) stopDemo(); });
