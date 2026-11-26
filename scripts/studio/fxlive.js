/* fxlive.js: animierte Live-Vorschau fuer einige Effekte (vereinfachte HTML-Nachbauten im Look der Marke).
   Alle anderen Effekte zeigen weiter die schematische Karte. Das echte Ergebnis liefert "Echtes Standbild" bzw. der Render. */
'use strict';

const eo = x => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
const bk = x => { x = clamp(x, 0, 1); const c = 2.5; return 1 + c * (x - 1) ** 3 + 1.5 * (x - 1) ** 2; };
const mixv = (a, b, p) => `color-mix(in srgb, var(--c-${a}) ${p}%, var(--c-${b}))`;

/** Hochgeladene Bilder/Video-Vorschaubilder eines Effekts (Ordner in opts.images), einmal laden und merken. */
function assetUrls(e) {
  const folder = e.opts && e.opts.images;
  if (!folder) return [];
  S.assets = S.assets || {};
  if (!(folder in S.assets)) {
    S.assets[folder] = [];
    api('/api/assets?pid=' + S.pid + '&folder=' + encodeURIComponent(folder)).then(l => { S.assets[folder] = l; ovSig = ''; renderOverlay(); }).catch(() => {});
  }
  return S.assets[folder].map(a => a.url);
}

const LX = {
  checklist(e, lt, d, o) {
    const items = String(o.text || 'Eins|Zwei|Drei').split('|'), n = items.length;
    const dn = i => 0.9 + i * Math.max(d - 1.4, n * 0.5) / n;
    let done = 0;
    const rows = items.map((it, i) => {
      const isDone = lt >= dn(i), active = !isDone && lt >= (i ? dn(i - 1) : 0.35);
      if (isDone) done++;
      const ck = isDone ? '<span class="lx-ck on">✓</span>' : active ? `<span class="lx-ck spin" style="transform:rotate(${(lt * 540) % 360}deg)"></span>` : '<span class="lx-ck"></span>';
      return `<div class="lx-row" style="opacity:${isDone || active ? 1 : .5};transform:translateX(${(1 - eo((lt - 0.2 - i * 0.12) / 0.4)) * -6}cqw)">${ck}<span>${esc(it)}</span></div>`;
    }).join('');
    return `<div class="lx-card" style="top:${60 + (1 - eo(lt / 0.45)) * 8}%"><div class="lx-h"><span>${esc(o.title || 'Währenddessen')}</span><b>${done}/${n}</b></div>${rows}</div>`;
  },

  orbit(e, lt, d, o) {
    const N = clamp(Math.round(+o.count || 6), 3, 7), sp = +o.speed || 1, sz = +o.size || 1;
    const fills = [mixv('primary', 'dark', 80), mixv('accent', 'light', 70), mixv('light', 'accent', 85), mixv('dark', 'primary', 70), mixv('primary', 'accent', 55), mixv('accent', 'primary', 60), mixv('light', 'primary', 60)];
    let tiles = []; const urls = assetUrls(e);
    for (let i = 0; i < N; i++) {
      const th = i / N * 2 * Math.PI + lt * 0.95 * sp, s = Math.sin(th), c = Math.cos(th), depth = (s + 1) / 2;
      const grow = bk((lt - i * 0.09) / 0.55);
      const dark = i % 2 === 1 || i % 7 === 3;
      tiles.push({ z: depth, html: `<div class="lx-tile" style="left:${50 + c * 38}%;top:${62 + s * 10}%;z-index:${Math.round(depth * 10)};opacity:${(0.5 + 0.5 * depth).toFixed(2)};` +
        `transform:translate(-50%,-50%) scale(${((0.78 + 0.5 * depth) * grow * sz).toFixed(3)}) rotate(${(c * 6).toFixed(1)}deg);${urls.length ? `background:url('${urls[i % urls.length]}') center/cover no-repeat;` : `background:linear-gradient(160deg,${fills[i % fills.length]},${fills[(i + 2) % fills.length]});`}color:${dark ? 'var(--c-light)' : 'var(--c-dark)'}">` +
        (urls.length ? '' : `<i>▶</i><span>REEL ${i + 1}</span>`) + '</div>' });
    }
    return tiles.sort((a, b) => a.z - b.z).map(t => t.html).join('');
  },

  'reject-stamp'(e, lt, d, o) {
    const k = clamp(lt / 0.16, 0, 1), sc = 2.4 - 1.4 * k * k;
    const shake = lt > 0.16 && lt < 0.5 ? Math.sin(lt * 90) * (0.5 - lt) * 6 : 0;
    const ring = lt > 0.14 ? `<div class="lx-ring" style="top:${(+o.y || 0.62) * 100}%;width:${(lt - 0.14) * 190}cqw;height:${(lt - 0.14) * 190}cqw;opacity:${clamp(1 - (lt - 0.14) / 0.5, 0, 1)}"></div>` : '';
    return ring + `<div class="lx-stamp" style="top:${(+o.y || 0.62) * 100}%;opacity:${k};transform:translate(calc(-50% + ${shake}cqw),-50%) rotate(${+o.angle || -8}deg) scale(${sc})">${esc(String(o.text || 'NICHT VON MIR').toUpperCase())}</div>`;
  },

  'backdrop-word'(e, lt, d, o) {
    const w = String(o.text || 'FOKUS').toUpperCase(), fs = Math.min(42, 200 / Math.max(w.length, 3));
    const k = bk(lt / 0.5);
    return `<div class="lx-back" style="font-size:${fs}cqw;opacity:${(0.92 * clamp(lt / 0.2, 0, 1)).toFixed(2)};transform:translate(-50%,calc(-50% + ${(1 - k) * -14}cqw)) scale(${(0.8 + 0.2 * k).toFixed(3)});` +
      `color:${o.color || 'var(--c-primary)'}${o.font === 'serif' ? ';font-family:var(--f-acc);text-transform:none' : ''}">${esc(w)}</div>`;
  },

  'liquid-glass-graph'(e, lt, d, o) {
    const p = eo(lt / Math.min(2.4, d * 0.7)), pr = s => { const m = String(s).match(/([\d.]+)(.*)/); return m ? [parseFloat(m[1]), m[2]] : [0, '']; };
    const [a, sa] = pr(o.from || '0'), [b, sb] = pr(o.to || '100'), val = a + (b - a) * p;
    const pts = Array.from({ length: 24 }, (_, i) => { const u = i / 23; return u <= p + 0.02 ? `${(u * 100).toFixed(1)},${(92 - 76 * Math.pow(u, 1.6) - 5 * Math.sin(u * 14) * u).toFixed(1)}` : null; }).filter(Boolean).join(' ');
    return `<div class="lx-card" style="top:${58 + (1 - eo(lt / 0.5)) * 8}%"><div class="lx-h"><span>${esc(o.text || 'Reichweite')}</span></div>` +
      `<div class="lx-num">${val >= 100 ? Math.round(val) : val.toFixed(b % 1 ? 1 : 0)}${esc(sb || sa)}</div>` +
      `<svg viewBox="0 0 100 100" preserveAspectRatio="none" class="lx-graph"><polyline points="${pts}" fill="none" stroke="var(--c-accent)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg></div>`;
  },

  'countdown-flip'(e, lt, d, o) {
    const from = Math.round(+o.from || 3), v = Math.max(1, from - Math.floor(lt)), ph = lt % 1;
    return `<div class="lx-pulse" style="opacity:${clamp(1 - ph * 1.6, 0, 1)};transform:translateX(-50%) scale(${(1 + ph * 1.6).toFixed(3)})"></div><div class="lx-count" style="transform:translateX(-50%) scale(${(1 + 0.22 * Math.max(0, 1 - ph * 4)).toFixed(3)})"><span>${v}</span></div>`;
  },

  messages(e, lt, d, o) {
    const lines = String(o.text || 'Hast du kurz Zeit?|Das musst du sehen!').split('|');
    const b = lines.map((l, i) => { const k = bk((lt - 0.3 - i * 0.9) / 0.35); return k <= 0.01 ? '' : `<div class="lx-msg" style="opacity:${clamp(k, 0, 1)};transform:translateY(${(1 - clamp(k, 0, 1)) * 5}cqw) scale(${(0.85 + 0.15 * clamp(k, 0, 1)).toFixed(3)})"><small>${esc(o.title || 'Nachrichten')}</small>${esc(l)}</div>`; }).join('');
    return `<div class="lx-msgs" style="top:${(+o.y || 0.6) * 100}%">${b}</div>`;
  },

  'led-sign'(e, lt, d, o) {
    const lines = String(o.text || 'Weniger|Aber besser').split('|'); let left = Math.max(0, Math.floor((lt - 0.3) * 16));
    const h = lines.map(l => { const part = l.slice(0, left); left = Math.max(0, left - l.length); return `<div>${esc(part)}${part.length < l.length && part.length ? '<u></u>' : ''}</div>`; }).join('');
    return `<div class="lx-led"${o.color ? ` style="color:${o.color}"` : ''}>${h}</div>`;
  },

  'tape-label'(e, lt, d, o) {
    return `<div class="lx-tape" style="transform:translateX(calc(-50% + ${(1 - eo(lt / 0.4)) * -70}cqw)) rotate(-3deg)">${esc(o.text || 'Dein Satz')}</div>`;
  },

  'comment-box'(e, lt, d, o) {
    const w = String(o.text || 'INFO'), typed = w.slice(0, Math.floor(clamp((lt - 0.4) / 1.2, 0, 1) * w.length)), posted = lt > 1.9;
    return `<div class="lx-card lx-comment" style="top:${6 + (1 - eo(lt / 0.4)) * -8}%"><div class="lx-h"><span>Kommentare</span></div>` +
      `<div class="lx-input">${posted ? '' : esc(typed) + '<u></u>'}${posted ? '<span class="lx-post">Gepostet <b style="display:inline-block;transform:scale(' + (0.6 + 0.6 * bk((lt - 1.9) / 0.35)).toFixed(2) + ')">♥</b></span>' : ''}</div>` +
      (posted ? `<div class="lx-reply" style="opacity:${clamp((lt - 2.2) / 0.3, 0, 1)}"><b>@du</b> ${esc(w)}</div>` : '') + '</div>';
  },
};

/** HTML der Live-Vorschau oder null (dann zeigt der Player die schematische Karte). */
function liveFx(e, t) {
  const f = LX[e.fx];
  if (!f) return null;
  const lt = t - e.start, d = e.end - e.start, ts = e.ts || 1;
  const fade = Math.min(clamp(lt / 0.15, 0, 1), clamp((d - lt) / 0.25, 0, 1));
  const pop = 0.88 + 0.12 * bk(lt / 0.35);
  const mdx = +((e.opts || {}).dx || 0), mdy = +((e.opts || {}).dy || 0);
  return `<div class="lx" style="opacity:${fade.toFixed(2)};transform:scale(${pop.toFixed(3)});translate:${mdx * 100}cqw ${mdy * 100}cqh">${f(e, lt * ts, d * ts, e.opts || {})}</div>`;
}
