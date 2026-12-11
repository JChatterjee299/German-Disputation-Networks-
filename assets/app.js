/* Disputation Networks at the Universities of Jena and Wittenberg, 1565–1785
   Single-page interface over data/disputations-*.json (listed in data/meta.json). No build step; d3 is used for the
   network layout only. */
(function () {
'use strict';

// ------------------------------------------------------------------ configuration
const SITE = {
  title: 'Disputation Networks at the Universities of Jena and Wittenberg, 1565–1785',
  short: 'Disputation Networks',
  author: 'Jacob Donald Chatterjee',
  affiliation: 'New College, Oxford',
  release: 'Version of December 2026',
  year: '2026',
  contact: '',   // e.g. 'firstname.lastname@new.ox.ac.uk'; shown on the About page when set
  url: 'https://jchatterjee299.github.io/German-Disputation-Networks-/',   // canonical address; used in citations
};
const UNI = { W: 'Wittenberg', J: 'Jena' };
const FAC = { theol: 'Theology', jur: 'Law', phil: 'Arts', med: 'Medicine' };
const FAC_ORDER = ['theol', 'jur', 'phil', 'med'];
const ROLE = { P: 'Praeses', R: 'Respondent', D: 'Dedicatee', C: 'Contributor', E: 'Editor', H: 'Also named' };
const ROLE_PL = { P: 'Praesides', R: 'Respondents', D: 'Dedicatees', C: 'Contributors', E: 'Editors', H: 'Also named' };
const BASIS = {
  c: 'Stated in the catalogue record',
  t: 'Read from the title-page formula (praeside …, respondente …)',
  e: 'Inferred from the order of the catalogue’s author entries (the main entry is taken as praeses)',
  k: 'Inferred from this person’s other disputations',
  n: 'Named on the title page only; the catalogue record does not list this person',
};
const BASIS_SHORT = { c: 'catalogue', t: 'title page', e: 'entry order', k: 'career', n: 'title page only' };
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const YEAR_MIN = 1565, YEAR_MAX = 1785;
const EVENTS = [
  { y: 1573, text: 'Jena. After the death of Duke Johann Wilhelm, the regency of Elector August dismisses the Gnesio-Lutheran theologians Johann Wigand and Tilemann Heshusius.' },
  { y: 1574, text: 'Wittenberg. Elector August moves against the Philippist party: Christoph Pezel, Heinrich Moller, Friedrich Widebram and Caspar Cruciger the younger are briefly imprisoned and lose their posts; Caspar Peucer is imprisoned until 1586.' },
  { y: 1577, text: 'The Formula of Concord is completed at Kloster Berge, near Magdeburg, and sent out for subscription.' },
  { y: 1580, text: 'The Book of Concord is published at Dresden.' },
  { y: 1586, text: 'Christian I succeeds as Elector of Saxony; with Nikolaus Krell as his counsellor, and from 1589 chancellor, the Philippists regain ground.' },
  { y: 1592, text: 'After Christian I’s death in 1591 the regency of Duke Friedrich Wilhelm of Saxe-Weimar imposes the Saxon Visitation Articles, and Philippist teachers are removed from Wittenberg.' },
  { y: 1616, text: 'Jena. Johann Gerhard becomes professor of theology (until his death in 1637).' },
  { y: 1617, text: 'The centenary of the Reformation is celebrated in Electoral Saxony and in other Protestant territories.' },
  { y: 1618, text: 'The Defenestration of Prague opens the Thirty Years’ War.' },
  { y: 1631, text: 'Electoral Saxony allies with Sweden; the Swedish and Saxon armies defeat Tilly at Breitenfeld.' },
  { y: 1635, text: 'The Peace of Prague: Electoral Saxony makes peace with the Emperor.' },
  { y: 1648, text: 'The Peace of Westphalia ends the Thirty Years’ War.' },
  { y: 1650, text: 'Wittenberg. Abraham Calov, the leading opponent of the “syncretism” of Georg Calixt at Helmstedt, is called to the theological faculty.' },
  { y: 1686, text: 'Philipp Jakob Spener becomes chief court preacher at Dresden (until 1691).' },
  { y: 1694, text: 'The University of Halle, later a centre of Pietism and of the early Enlightenment, is inaugurated.' },
  { y: 1697, text: 'Elector Friedrich August I (Augustus the Strong) converts to Catholicism and is elected King of Poland.' },
  { y: 1705, text: 'Jena. Johann Franz Buddeus comes from Halle as professor of theology.' },
  { y: 1723, text: 'Christian Wolff is expelled from Halle and from Prussia.' },
  { y: 1737, text: 'The University of Göttingen is inaugurated.' },
  { y: 1756, text: 'Prussia invades Electoral Saxony, opening the Seven Years’ War.' },
  { y: 1760, text: 'Wittenberg, held by Prussian troops, is bombarded by the Imperial army; the Castle Church burns, with its wooden doors.' },
];
const PERIODS = [
  { id: 'all', label: 'All years, 1565–1785', from: 1565, to: 1785 },
  { id: 'p1', label: '1565–1600', from: 1565, to: 1600 },
  { id: 'p2', label: '1601–1648, to the Peace of Westphalia', from: 1601, to: 1648 },
  { id: 'p3', label: '1649–1694, to the opening of Halle', from: 1649, to: 1694 },
  { id: 'p4', label: '1695–1740', from: 1695, to: 1740 },
  { id: 'p5', label: '1741–1785', from: 1741, to: 1785 },
  { id: 'early', label: '1565–1585', from: 1565, to: 1585, sub: true },
  { id: 'christian', label: '1586–1591, reign of Christian I', from: 1586, to: 1591, sub: true },
  { id: 'late', label: '1592–1600, after the Visitation', from: 1592, to: 1600, sub: true },
];

// checks of random samples against the title transcriptions (About page)
const AUDIT_NOTE = 'Samples chosen at random were read against the title transcriptions. In 60 records from 1601–1785 the praeses was right in 56 of 59 and the respondent in 55 of 59. The sixtieth was a printed treatise. The rules behind these errors were then corrected, and a second sample of 40 records found the praeses right in 37 of 38 and the respondent in 38 of 39, with one record (a disputation reprinted in a collected edition) that should have been excluded. An earlier check of 80 records from 1565–1600 found the praeses right in all 76 whose title names one and the respondent in 68 of the 77 that could be checked. These samples preceded the checks described under Method.';

// ------------------------------------------------------------------ state
const S = { D: [], byId: new Map(), P: new Map(), meta: null, searchScroll: 0, lastSearchHash: '' };

// ------------------------------------------------------------------ helpers
function el(tag, props, ...kids) {
  const e = document.createElement(tag);
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v == null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k.startsWith('on') && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : String(v));
    }
  }
  for (const c of kids.flat(Infinity)) {
    if (c == null || c === false) continue;
    e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return e;
}
const svgNS = 'http://www.w3.org/2000/svg';
function sv(tag, attrs, ...kids) {
  const e = document.createElementNS(svgNS, tag);
  if (attrs) for (const [k, v] of Object.entries(attrs)) if (v != null) e.setAttribute(k, String(v));
  for (const c of kids.flat(Infinity)) {
    if (c == null) continue;
    e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return e;
}
function norm(s) {
  return String(s || '')
    .replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/Ä/g, 'Ae').replace(/Ö/g, 'Oe').replace(/Ü/g, 'Ue')
    .normalize('NFD').replace(/[̀-ͯͤ]/g, '').toLowerCase()
    .replace(/æ/g, 'ae').replace(/œ/g, 'oe').replace(/ß/g, 'ss').replace(/ſ/g, 's')
    .replace(/(\w)[-=⸗]\s*\|\|\s*(\w)/g, '$1$2').replace(/\|+/g, ' ')
    .replace(/vv/g, 'w').replace(/v/g, 'u').replace(/j/g, 'i').replace(/y/g, 'i')
    .replace(/[^a-z0-9]+/g, ' ').trim();
}
function natural(name) {
  // 'Reyger, Arnold von' -> 'Arnold von Reyger'; forms without a comma stay as they are
  if (!name || name.includes('<') || !name.includes(',')) return name || '';
  const i = name.indexOf(',');
  const sur = name.slice(0, i).trim(), rest = name.slice(i + 1).trim();
  return rest ? rest + ' ' + sur : sur;
}
function lifeDates(d) {
  if (!d) return '';
  return d.replace(/^-/, 'd. ').replace(/-$/, '–').replace(/(\d)-(\d)/, '$1–$2');
}
function fmt(n) { return Number(n).toLocaleString('en-GB'); }
function longDate(iso) { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ''); return m ? +m[3] + ' ' + MONTHS[+m[2] - 1] + ' ' + m[1] : (iso || ''); }
function plural(n, one, many) { return fmt(n) + ' ' + (n === 1 ? one : many); }
function vd16Url(v) { return 'http://gateway-bayern.de/' + v.trim().replace(/\s+/g, '+'); }
// VD16 numbers resolve at the Bavarian gateway; VD17 and VD18 numbers lead to the K10plus record that carries them
function vdUrl(d, i) { const v = d.v[i]; return v.startsWith('VD16') ? vd16Url(v) : (d.vk && d.vk[i] ? k10Url(d.vk[i]) : null); }
function k10Url(ppn) { return 'https://opac.k10plus.de/DB=2.1/PPNSET?PPN=' + encodeURIComponent(ppn); }
function gndUrl(g) { return 'https://d-nb.info/gnd/' + g; }
function recHref(d) { return '#/d/' + encodeURIComponent(d.id); }
function personHref(k) { return '#/p/' + encodeURIComponent(k); }
function siteUrl() { return SITE.url || (location.origin + location.pathname); }
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function uniTag(u) { return el('span', { class: 'uni ' + u }, UNI[u]); }
function dateLabel(d) {
  if (!d.d) return '';
  return d.d[1] + ' ' + MONTHS[d.d[0] - 1];
}
function personLink(x, opts) {
  const [k, n, dates] = x;
  const a = el('a', { href: personHref(k) }, natural(n));
  if (opts && opts.dates && dates) return [a, ' ', el('span', { class: 'dates' }, '(' + lifeDates(dates) + ')')];
  return a;
}
function copyText(text, button) {
  const done = () => { const old = button.textContent; button.textContent = 'Copied'; setTimeout(() => { button.textContent = old; }, 1600); };
  const fallback = () => {
    const ta = el('textarea', { style: 'position:fixed;left:-9999px;top:0' });
    ta.value = text; document.body.append(ta); ta.select();
    try { document.execCommand('copy'); done(); } catch (e) { /* the text stays selectable on the page */ }
    ta.remove();
  };
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
    else fallback();
  } catch (e) { fallback(); }
}
const tip = {
  node: null,
  show(evt, content) {
    if (!this.node) this.node = document.getElementById('tooltip');
    const t = this.node;
    t.replaceChildren(content);
    t.hidden = false;
    const pad = 14, r = t.getBoundingClientRect();
    let x = evt.clientX + pad, y = evt.clientY + pad;
    if (x + r.width > window.innerWidth - 8) x = evt.clientX - r.width - pad;
    if (y + r.height > window.innerHeight - 8) y = evt.clientY - r.height - pad;
    t.style.left = Math.max(8, x) + 'px';
    t.style.top = Math.max(8, y) + 'px';
  },
  hide() { if (this.node) this.node.hidden = true; },
};
function download(filename, text, type) {
  const blob = new Blob([text], { type: type || 'text/csv;charset=utf-8' });
  const a = el('a', { href: URL.createObjectURL(blob), download: filename });
  document.body.append(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function csvCell(v) {
  const s = String(v == null ? '' : v);
  return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
}

// ------------------------------------------------------------------ data
async function loadData() {
  // meta.json lists the data files, one per period of years
  const mr = await fetch('data/meta.json');
  if (!mr.ok) throw new Error('The list of data files could not be loaded (' + mr.status + ').');
  S.meta = await mr.json();
  const files = S.meta.parts.map(p => p.file);
  const note = document.querySelector('#main .loading');
  let done = 0;
  const parts = await Promise.all(files.map(f => fetch('data/' + f).then(r => {
    if (!r.ok) throw new Error('The data file ' + f + ' could not be loaded (' + r.status + ').');
    return r.json();
  }).then(j => {
    done++;
    if (note) note.textContent = 'Loading the disputations… (' + done + ' of ' + files.length + ' files)';
    return j;
  })));
  const D = parts.flat();
  const nameNorm = new Map();
  for (const d of D) {
    for (const x of d.p) {
      let nn = nameNorm.get(x[1]);
      if (nn === undefined) { nn = norm(x[1] + ' ' + natural(x[1])); nameNorm.set(x[1], nn); }
      x.nn = nn;
    }
    d.sn = norm(d.s);
    S.byId.set(d.id, d);
    for (const x of d.p) {
      let P = S.P.get(x[0]);
      if (!P) { P = { k: x[0], n: x[1], dates: x[2], g: x[3], items: [], nn: x.nn }; S.P.set(x[0], P); }
      P.items.push({ d, r: x[4], b: x[5] });
    }
  }
  for (const P of S.P.values()) {
    P.nP = P.items.filter(i => i.r === 'P').length;
    P.nR = P.items.filter(i => i.r === 'R').length;
    P.nO = P.items.length - P.nP - P.nR;
    const ys = P.items.map(i => i.d.y);
    P.y0 = Math.min(...ys); P.y1 = Math.max(...ys);
    P.W = P.items.filter(i => i.d.u === 'W').length;
    P.J = P.items.filter(i => i.d.u === 'J').length;
    const py = P.items.filter(i => i.r === 'P').map(i => i.d.y);
    P.firstP = py.length ? Math.min(...py) : null;
    P.sort = norm(P.n);
  }
  S.D = D;
  // the full-text index is built in the background after the first page is drawn, or at the first search
  setTimeout(function index(i) {
    const end = Math.min(D.length, i + 1500);
    for (; i < end; i++) searchText(D[i]);
    if (i < D.length) setTimeout(index, 0, i);
  }, 300, 0);
}
function searchText(d) {
  if (d.n === undefined) d.n = norm([d.s, d.t, d.c, d.pr, d.v.join(' '), d.p.map(x => x.nn).join(' ')].join(' '));
  return d.n;
}

// ------------------------------------------------------------------ router
function parseHash() {
  const h = decodeURI(location.hash || '').replace(/^#\/?/, '');
  const qi = h.indexOf('?');
  const path = qi >= 0 ? h.slice(0, qi) : h;
  const params = new URLSearchParams(qi >= 0 ? h.slice(qi + 1) : '');
  const parts = path.split('/').filter(Boolean).map(p => { try { return decodeURIComponent(p); } catch (e) { return p; } });
  return { parts, params };
}
function setHashQuiet(path, params) {
  const qs = params.toString();
  const h = '#/' + path + (qs ? '?' + qs : '');
  if (location.hash !== h) history.replaceState(null, '', h);
}
function route() {
  const { parts, params } = parseHash();
  const main = document.getElementById('main');
  const view = parts[0] || 'search';
  const leavingSearch = document.body.dataset.view === 'search';
  if (leavingSearch) S.searchScroll = window.scrollY;
  document.body.dataset.view = view;
  const navKey = { d: 'search', search: 'search', p: 'people' }[view] || view;
  document.querySelectorAll('.nav a').forEach(a => {
    if (a.dataset.nav === navKey) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  tip.hide();
  if (S.netCleanup) { S.netCleanup(); S.netCleanup = null; }
  main.replaceChildren();
  let title = SITE.title;
  try {
    if (view === 'search') title = viewSearch(main, params) || title;
    else if (view === 'd') title = viewRecord(main, parts[1]) || title;
    else if (view === 'p') title = viewPerson(main, parts[1]) || title;
    else if (view === 'people') title = viewPeople(main, params) || title;
    else if (view === 'network') title = viewNetwork(main, params) || title;
    else if (view === 'chronology') title = viewChronology(main) || title;
    else if (view === 'about') title = viewAbout(main) || title;
    else viewNotFound(main);
  } catch (err) {
    console.error(err);
    main.replaceChildren(el('p', { class: 'empty' }, 'This page could not be displayed: ' + err.message));
  }
  document.title = title === SITE.title ? title : title + ' · ' + SITE.short;
  if (view === 'search' && S.restoreSearchScroll) { window.scrollTo(0, S.searchScroll); S.restoreSearchScroll = false; }
  else window.scrollTo(0, 0);
}
window.addEventListener('hashchange', () => {
  const { parts } = parseHash();
  if ((parts[0] || 'search') === 'search' && location.hash === S.lastSearchHash) S.restoreSearchScroll = true;
  route();
});

// ------------------------------------------------------------------ search view
function searchParams(params) {
  const p = {
    q: params.get('q') || '',
    u: ['W', 'J'].includes(params.get('u')) ? params.get('u') : '',
    f: [...FAC_ORDER, 'none'].includes(params.get('f')) ? params.get('f') : '',
    role: ['P', 'R'].includes(params.get('role')) ? params.get('role') : '',
    from: parseInt(params.get('from'), 10) || YEAR_MIN,
    to: parseInt(params.get('to'), 10) || YEAR_MAX,
    sort: ['year', 'year-desc', 'title', 'vd'].includes(params.get('sort')) ? params.get('sort') : 'year',
  };
  p.from = Math.min(Math.max(p.from, YEAR_MIN), YEAR_MAX);
  p.to = Math.min(Math.max(p.to, YEAR_MIN), YEAR_MAX);
  if (p.from > p.to) [p.from, p.to] = [p.to, p.from];
  return p;
}
function paramsFrom(p) {
  const o = new URLSearchParams();
  if (p.q) o.set('q', p.q);
  if (p.u) o.set('u', p.u);
  if (p.f) o.set('f', p.f);
  if (p.role) o.set('role', p.role);
  if (p.from !== YEAR_MIN) o.set('from', p.from);
  if (p.to !== YEAR_MAX) o.set('to', p.to);
  if (p.sort !== 'year') o.set('sort', p.sort);
  return o;
}
function filterRecords(p) {
  const toks = norm(p.q).split(' ').filter(Boolean);
  const out = S.D.filter(d => {
    if (p.u && d.u !== p.u) return false;
    if (p.f === 'none' ? d.f : (p.f && d.f !== p.f)) return false;
    if (d.y < p.from || d.y > p.to) return false;
    if (!toks.length) return !p.role || d.p.some(x => x[4] === p.role);
    if (p.role) {
      return d.p.some(x => x[4] === p.role && toks.every(t => (' ' + x.nn).includes(' ' + t)));
    }
    const s = ' ' + searchText(d);
    return toks.every(t => s.includes(' ' + t));
  });
  const by = {
    year: (a, b) => a.y - b.y || a.u.localeCompare(b.u) || a.sn.localeCompare(b.sn),
    'year-desc': (a, b) => b.y - a.y || a.u.localeCompare(b.u) || a.sn.localeCompare(b.sn),
    title: (a, b) => a.sn.localeCompare(b.sn) || a.y - b.y,
    vd: (a, b) => (a.v[0] ? 0 : 1) - (b.v[0] ? 0 : 1) || (a.v[0] || '').localeCompare(b.v[0] || '', 'en', { numeric: true }),
  }[p.sort];
  out.sort(by);
  return { list: out, toks };
}
function peopleMatching(toks, role) {
  if (!toks.length) return [];
  const hits = [];
  for (const P of S.P.values()) {
    if (role === 'P' && !P.nP) continue;
    if (role === 'R' && !P.nR) continue;
    if (toks.every(t => (' ' + P.nn).includes(' ' + t))) hits.push(P);
  }
  hits.sort((a, b) => (b.nP + b.nR) - (a.nP + a.nR) || a.sort.localeCompare(b.sort));
  return hits;
}
function roleSummary(P) {
  const parts = [];
  if (P.nP) parts.push('praeses ' + fmt(P.nP));
  if (P.nR) parts.push('respondent ' + fmt(P.nR));
  if (P.nO) parts.push('named ' + fmt(P.nO));
  return parts.join(', ');
}
function resultItem(d) {
  const pr = d.p.filter(x => x[4] === 'P'), rs = d.p.filter(x => x[4] === 'R');
  const meta = el('div', { class: 'res-meta' },
    uniTag(d.u),
    d.f ? el('span', null, FAC[d.f]) : null,
    pr.length ? el('span', null, el('span', { class: 'role' }, 'Praeses '), pr.map((x, i) => [i ? ', ' : '', personLink(x)])) : null,
    rs.length ? el('span', null, el('span', { class: 'role' }, rs.length > 1 ? 'Respondents ' : 'Respondent '), rs.map((x, i) => [i ? ', ' : '', personLink(x)])) : null,
  );
  const ids = el('div', { class: 'res-ids' },
    d.v.length ? el('span', { class: 'mono' }, d.v[0] + (d.v.length > 1 ? ' +' + (d.v.length - 1) : '')) : el('span', null, 'K10plus ' + d.k[0]),
    d.l.length ? el('span', null, 'digitised') : null,
    d.x ? el('span', null, d.x) : null,
  );
  return el('li', { class: 'res' },
    el('div', { class: 'res-year' }, String(d.y), d.d ? el('span', { class: 'res-date' }, d.d[1] + ' ' + MONTHS[d.d[0] - 1].slice(0, 3) + '.') : null),
    el('div', null, el('a', { class: 'res-title', href: recHref(d) }, d.s || '(untitled)'), meta, ids),
  );
}
function exportCsv(list, name) {
  const head = ['id', 'year', 'year_held', 'announced', 'printed_later', 'university', 'faculty', 'short_title', 'praeses', 'respondents', 'dedicatees', 'others', 'printer', 'extent', 'vd_numbers', 'k10plus_ppn', 'digitised_copies', 'title_transcription'];
  const rows = [head.join(',')];
  const names = (d, codes) => d.p.filter(x => codes.includes(x[4])).map(x => x[1] + (x[3] ? ' [GND ' + x[3] + ']' : '')).join('; ');
  for (const d of list) {
    rows.push([d.id, d.y, d.h || '', d.d ? d.d[1] + ' ' + MONTHS[d.d[0] - 1] : '', d.rp || '', UNI[d.u], FAC[d.f] || '', d.s, names(d, 'P'), names(d, 'R'), names(d, 'D'), names(d, 'CEH'),
      d.pr, d.x, d.v.join('; '), d.k.join('; '), d.l.map(l => l[0]).join(' '), d.t].map(csvCell).join(','));
  }
  download(name, '﻿' + rows.join('\n'));
}
function viewSearch(main, params) {
  const p = searchParams(params);
  const m = S.meta || {};
  const intro = el('section', { class: 'intro' },
    el('p', { class: 'lede' }, 'The academic disputations printed at the Lutheran universities of Wittenberg and Jena between 1565 and 1785, with the professors who presided over them and the students who defended the theses.'),
    el('p', { class: 'figures' },
      el('strong', null, fmt(S.D.length)), ' disputations (', el('strong', null, fmt(S.D.filter(d => d.u === 'W').length)), ' Wittenberg, ',
      el('strong', null, fmt(S.D.filter(d => d.u === 'J').length)), ' Jena) · ', el('strong', null, fmt(S.P.size)), ' people · ',
      el('strong', null, fmt(S.D.filter(d => d.l.length).length)), ' with digitised copies · drawn from VD16, VD17, VD18 and the K10plus union catalogue. ',
      el('a', { href: '#/about' }, 'How the data were compiled')),
  );

  // --- filters
  const q = el('input', { id: 'q', type: 'search', value: p.q, placeholder: 'e.g. Calov, iustificatione, VD17 23:620654X', autocomplete: 'off', 'aria-describedby': 'q-help' });
  const segU = el('div', { class: 'seg', role: 'radiogroup', 'aria-label': 'University' },
    ['', 'W', 'J'].map(u => [
      el('input', { type: 'radio', name: 'u', id: 'u-' + (u || 'all'), value: u, checked: p.u === u }),
      el('label', { for: 'u-' + (u || 'all') }, u ? uniTag(u) : 'Both'),
    ]));
  const fsel = el('select', { id: 'f' },
    el('option', { value: '' }, 'All faculties'),
    FAC_ORDER.map(f => el('option', { value: f, selected: p.f === f }, FAC[f])),
    el('option', { value: 'none', selected: p.f === 'none' }, 'Not recorded'));
  const rsel = el('select', { id: 'role' },
    el('option', { value: '' }, 'Anyone named'),
    el('option', { value: 'P', selected: p.role === 'P' }, 'Praeses'),
    el('option', { value: 'R', selected: p.role === 'R' }, 'Respondent'));
  const from = el('input', { id: 'from', type: 'number', min: YEAR_MIN, max: YEAR_MAX, value: p.from, 'aria-label': 'From year' });
  const to = el('input', { id: 'to', type: 'number', min: YEAR_MIN, max: YEAR_MAX, value: p.to, 'aria-label': 'To year' });
  const reset = el('button', { type: 'button', class: 'btn' }, 'Clear');
  const form = el('form', { class: 'filters', role: 'search', onsubmit: e => e.preventDefault() },
    el('div', { class: 'field' }, el('label', { for: 'q' }, 'Search titles and names'), q,
      el('span', { id: 'q-help', class: 'small muted' }, 'Spelling is treated loosely: u/v, i/j and w/vv match each other.')),
    el('fieldset', { class: 'field' }, el('legend', null, 'University'), segU),
    el('div', { class: 'field' }, el('label', { for: 'f' }, 'Faculty'), fsel),
    el('div', { class: 'field' }, el('label', { for: 'role' }, 'Name searched as'), rsel),
    el('fieldset', { class: 'field' }, el('legend', null, 'Years'), el('div', { class: 'years' }, from, el('span', null, 'to'), to)),
    el('div', { class: 'actions' }, reset),
  );

  // --- results
  const count = el('div', { class: 'results-count', 'aria-live': 'polite' });
  const sortSel = el('select', { id: 'sort', 'aria-label': 'Sort order' },
    el('option', { value: 'year', selected: p.sort === 'year' }, 'Earliest first'),
    el('option', { value: 'year-desc', selected: p.sort === 'year-desc' }, 'Latest first'),
    el('option', { value: 'title', selected: p.sort === 'title' }, 'Title'),
    el('option', { value: 'vd', selected: p.sort === 'vd' }, 'VD number'));
  const csvBtn = el('button', { type: 'button', class: 'btn link' }, 'Download these results (CSV)');
  const head = el('div', { class: 'results-head' }, count, el('div', { class: 'results-tools' }, el('label', { for: 'sort', class: 'muted' }, 'Sort'), sortSel, csvBtn));
  const hits = el('div', { class: 'people-hits' });
  const list = el('ol', { class: 'result-list' });
  const more = el('div', { class: 'more' });
  const results = el('section', { class: 'results', 'aria-label': 'Results' }, head, hits, list, more);
  main.append(intro, el('div', { class: 'search-layout' }, form, results));

  let shown = 50, current = [];
  function read() {
    p.q = q.value.trim();
    p.u = (form.querySelector('input[name="u"]:checked') || {}).value || '';
    p.f = fsel.value; p.role = rsel.value; p.sort = sortSel.value;
    p.from = Math.min(Math.max(parseInt(from.value, 10) || YEAR_MIN, YEAR_MIN), YEAR_MAX);
    p.to = Math.min(Math.max(parseInt(to.value, 10) || YEAR_MAX, YEAR_MIN), YEAR_MAX);
  }
  function renderList() {
    list.replaceChildren(...current.slice(0, shown).map(resultItem));
    more.replaceChildren();
    if (current.length > shown) {
      more.append(el('button', { type: 'button', class: 'btn', onclick: () => { shown += 100; renderList(); } }, 'Show more'),
        el('span', null, 'Showing ' + fmt(shown) + ' of ' + fmt(current.length)));
    }
    if (!current.length) list.append(el('li', { class: 'empty' }, 'No disputations match. Try fewer words, a wider span of years, or both universities.'));
  }
  function run(push) {
    read();
    const { list: res, toks } = filterRecords(p);
    current = res; shown = 50;
    const n = res.length;
    count.replaceChildren(el('strong', null, fmt(n)), n === 1 ? ' disputation' : ' disputations');
    const ph = peopleMatching(toks, p.role);
    hits.replaceChildren();
    hits.hidden = !ph.length;
    if (ph.length) {
      hits.append(el('span', { class: 'label' }, ph.length === 1 ? 'Person:' : 'People:'));
      ph.slice(0, 8).forEach(P => hits.append(el('span', null, el('a', { href: personHref(P.k) }, natural(P.n)), ' ', el('span', { class: 'muted' }, '(' + roleSummary(P) + ')'))));
      if (ph.length > 8) hits.append(el('a', { href: '#/people?q=' + encodeURIComponent(p.q) }, 'all ' + fmt(ph.length) + ' in the index'));
    }
    renderList();
    if (push !== false) setHashQuiet('', paramsFrom(p));
    S.lastSearchHash = location.hash;
  }
  let timer = null;
  q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 160); });
  form.addEventListener('change', e => { if (e.target !== q) run(); });
  sortSel.addEventListener('change', () => run());
  reset.addEventListener('click', () => {
    q.value = ''; fsel.value = ''; rsel.value = ''; from.value = YEAR_MIN; to.value = YEAR_MAX;
    form.querySelector('#u-all').checked = true; run(); q.focus();
  });
  csvBtn.addEventListener('click', () => exportCsv(current, 'disputations-selection.csv'));
  run(false);
  S.lastSearchHash = location.hash || '#/';
  return null;
}

// ------------------------------------------------------------------ record view
function titleLines(t) {
  const lines = t.split(/\s*\|\|\s*/).map(s => s.trim()).filter(Boolean);
  return lines.map(s => s.replace(/[=]$/, '⸗').replace(/-$/, '-'));
}
function isCaps(s) {
  const letters = s.replace(/[^A-Za-zÀ-ÿ]/g, '');
  if (letters.length < 3) return false;
  const up = letters.replace(/[^A-ZÀ-Þ]/g, '').length;
  return up / letters.length > 0.7;
}
function viewRecord(main, id) {
  const d = S.byId.get(id);
  if (!d) { viewNotFound(main, 'No disputation has the identifier ' + id + '.'); return null; }
  const crumbs = el('nav', { class: 'crumbs', 'aria-label': 'Breadcrumb' },
    el('a', { href: S.lastSearchHash || '#/' }, 'Disputations'), el('span', null, '›'), el('span', null, UNI[d.u] + ', ' + d.y));

  // title page
  const tp = el('figure', { class: 'titlepage' });
  const diplomatic = d.t.includes('||');
  if (diplomatic) {
    titleLines(d.t).forEach((line, i) => tp.append(el('span', { class: 'line' + (isCaps(line) ? ' caps' : '') + (i === 0 ? ' first' : '') }, line)));
    if (d.c) tp.append(el('p', { class: 'para', style: 'margin-top:.8em' }, d.c));
  } else {
    tp.append(el('p', { class: 'para' }, d.t));
    if (d.c) tp.append(el('p', { class: 'para' }, d.c));
  }
  const tpWrap = el('div', null, tp, el('p', { class: 'titlepage-note' },
    diplomatic ? 'Title as transcribed in the catalogue record; line breaks follow the title page, and “…” marks the cataloguer’s omissions.'
               : 'Title as recorded in the catalogue.'));

  // facts
  const facts = el('dl', { class: 'facts' });
  const add = (label, ...content) => { facts.append(el('dt', null, label), el('dd', null, ...content)); };
  if (d.rp) add('Date', String(d.y), el('span', { class: 'muted' }, ' · the year of the disputation in the catalogue’s dissertation note; this edition was reprinted in ' + d.rp));
  else if (d.h) add('Date', 'Printed ' + d.y, el('span', { class: 'muted' }, ' · disputation held ' + (d.d ? dateLabel(d) + ' ' : '') + d.h + ', according to the catalogue'));
  else add('Date', String(d.y), d.d ? el('span', { class: 'muted' }, ' · announced for ' + dateLabel(d)) : null);
  add('University', uniTag(d.u));
  add('Faculty', d.f ? FAC[d.f] : el('span', { class: 'muted' }, 'Not recorded'),
    d.f && d.fb === 't' ? el('span', { class: 'basis', title: 'Faculty inferred from the subject words of the title' }, 'from title') : null,
    d.f && d.fb === 'p' ? el('span', { class: 'basis', title: 'Faculty inferred from the praeses’s other disputations in the same years' }, 'from praeses') : null);
  const personLines = code => d.p.filter(x => x[4] === code).map(x =>
    el('span', { class: 'person-line' }, personLink(x, { dates: true }),
      x[5] ? el('span', { class: 'basis', title: BASIS[x[5]] }, BASIS_SHORT[x[5]]) : null));
  for (const code of ['P', 'R', 'D', 'C', 'E', 'H']) {
    const lines = personLines(code);
    if (!lines.length) continue;
    add(lines.length > 1 ? ROLE_PL[code] : ROLE[code], lines);
  }
  if (!d.p.some(x => x[4] === 'R')) add('Respondent', el('span', { class: 'muted' }, 'Not named in the catalogue record'));
  if (d.pr) add('Printer', d.pr);
  if (d.x) add('Extent', d.x);
  const series = [...new Set(d.v.map(v => v.slice(0, 4)))];
  add(series.length === 1 ? series[0] : 'VD numbers',
    d.v.length ? d.v.map((v, i) => { const u = vdUrl(d, i); return [i ? ', ' : '', u ? el('a', { href: u, class: 'mono', rel: 'noopener' }, v) : el('span', { class: 'mono' }, v)]; })
               : el('span', { class: 'muted' }, 'No VD number in the catalogue records used'),
    d.ed > 1 ? el('div', { class: 'small muted' }, 'The theses were printed in ' + d.ed + ' editions or issues, recorded separately in the VD.') : null,
    d.v.some(v => /^VD18 .*-\d{3}$/.test(v)) ? el('div', { class: 'small muted' }, 'A VD18 number with a suffix (-001, -003) marks an issue or variant state of the edition.') : null);
  add('K10plus', d.k.slice(0, 3).map((k, i) => [i ? ', ' : '', el('a', { href: k10Url(k), class: 'mono', rel: 'noopener' }, 'PPN ' + k)]),
    d.k.length > 3 ? el('span', { class: 'muted' }, ' and ' + (d.k.length - 3) + ' further ' + (d.k.length - 3 === 1 ? 'record' : 'records')) : null);
  if (d.l.length) {
    const byHolder = new Map();
    for (const l of d.l) if (!byHolder.has(l[1])) byHolder.set(l[1], l[0]);
    add('Digitised', [...byHolder].map(([h, u], i) => [i ? el('br') : '', el('a', { href: u, rel: 'noopener' }, h)]));
  }

  const roleBases = [...new Set(d.p.filter(x => 'PR'.includes(x[4])).map(x => x[5]).filter(Boolean))];
  const note = roleBases.length ? el('p', { class: 'note' }, 'Roles: ', roleBases.map((b, i) => [i ? ' ' : '', el('strong', null, BASIS_SHORT[b] + ':'), ' ', BASIS[b].charAt(0).toLowerCase() + BASIS[b].slice(1) + '.'])) : null;

  const cite = SITE.author + ', “' + d.s + '” (' + UNI[d.u] + ', ' + d.y + '), in ' + SITE.title + ', ' + (SITE.release.charAt(0).toLowerCase() + SITE.release.slice(1)) + ', record ' + (d.v[0] || 'K10plus PPN ' + d.k[0]) + ', ' + siteUrl() + '#/d/' + encodeURIComponent(d.id) + '.';
  const copyBtn = el('button', { type: 'button', class: 'btn' }, 'Copy citation');
  copyBtn.addEventListener('click', () => copyText(cite, copyBtn));
  const citeBox = el('div', { class: 'cite-box' }, el('strong', null, 'Cite this record'), el('p', { class: 'cite-text' }, cite), copyBtn);

  const right = el('div', null, el('h1', { class: 'record-title' }, d.s), facts, note, citeBox);
  main.append(crumbs, el('article', { class: 'record' }, el('div', { class: 'record-grid' }, tpWrap, right)));

  // related: other disputations with the same praeses
  const pr = d.p.find(x => x[4] === 'P');
  if (pr) {
    const P = S.P.get(pr[0]);
    const others = P.items.filter(i => i.r === 'P' && i.d !== d).map(i => i.d).sort((a, b) => Math.abs(a.y - d.y) - Math.abs(b.y - d.y) || a.y - b.y).slice(0, 8);
    if (others.length) {
      main.append(el('section', { class: 'related' },
        el('h2', null, 'Other disputations under ' + natural(pr[1])),
        el('ol', { class: 'result-list' }, others.sort((a, b) => a.y - b.y).map(resultItem)),
        P.nP - 1 > others.length ? el('p', { class: 'more' }, el('a', { href: personHref(P.k) }, 'All ' + fmt(P.nP) + ' disputations under ' + natural(pr[1]))) : null));
    }
  }
  return d.s;
}

// ------------------------------------------------------------------ person view
function yearBars(items, width, height) {
  // compact per-year column chart of a person's appearances, stacked Wittenberg/Jena, over the years of the career
  // (at least twenty, within the years the database covers)
  const ys = items.map(i => i.d.y);
  let y0 = Math.min(...ys), y1 = Math.max(...ys);
  const pad = Math.max(2, Math.ceil((20 - (y1 - y0 + 1)) / 2));
  y0 = Math.max(YEAR_MIN, y0 - pad); y1 = Math.min(YEAR_MAX, y1 + pad);
  const years = [];
  for (let y = y0; y <= y1; y++) years.push({ y, W: 0, J: 0 });
  for (const i of items) years[i.d.y - y0][i.d.u]++;
  const step = years.length > 60 ? 10 : 5;
  const max = Math.max(1, ...years.map(o => o.W + o.J));
  const padL = 26, padB = 20, padT = 8, W = width, H = height;
  const pw = W - padL - 4, ph = H - padB - padT;
  const band = pw / years.length, bw = Math.min(14, band * 0.7);
  const svg = sv('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Appearances per year' });
  const yTicks = niceTicks(max, 3);
  const yScale = v => padT + ph - (v / yTicks[yTicks.length - 1]) * ph;
  for (const t of yTicks) {
    svg.append(sv('line', { class: t ? 'grid-line' : 'axis-line', x1: padL, x2: W - 4, y1: yScale(t), y2: yScale(t) }));
    svg.append(sv('text', { x: padL - 6, y: yScale(t) + 4, 'text-anchor': 'end' }, String(t)));
  }
  years.forEach((o, i) => {
    const x = padL + i * band + (band - bw) / 2;
    stackColumn(svg, x, bw, yScale, [['W', o.W], ['J', o.J]]);
    if (o.y % step === 0) svg.append(sv('text', { x: x + bw / 2, y: H - 5, 'text-anchor': 'middle' }, String(o.y)));
    const hit = sv('rect', { class: 'hit', x: padL + i * band, y: padT, width: band, height: ph, tabindex: -1 });
    hit.addEventListener('pointermove', e => tip.show(e, tipYear(o)));
    hit.addEventListener('pointerleave', () => tip.hide());
    svg.append(hit);
  });
  return el('div', { class: 'chart' }, svg);
}
function tipYear(o, title) {
  const box = el('div', null, el('div', { class: 'tt-title' }, title || String(o.y)));
  for (const u of ['W', 'J']) {
    if (o[u] == null) continue;
    box.append(el('div', { class: 'tt-row' }, el('span', { class: 'tt-key', style: `--c: var(--${u.toLowerCase()})` }), el('span', { class: 'v' }, fmt(o[u])), el('span', null, UNI[u])));
  }
  return box;
}
function niceTicks(max, n) {
  const raw = max / n;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map(s => s * mag).find(s => s >= raw) || raw;
  const top = Math.ceil(max / step) * step;
  const out = [];
  for (let v = 0; v <= top + 1e-9; v += step) out.push(Math.round(v * 100) / 100);
  return out;
}
function roundedTop(x, y, w, h, r) {
  r = Math.min(r, w / 2, h);
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
}
function stackColumn(svg, x, bw, yScale, segs) {
  // segments from the baseline up; 2px surface gap between segments; 4px rounded data end on the top segment only
  const g = sv('g', { class: 'col' });
  let base = 0;
  const live = segs.filter(s => s[1] > 0);
  live.forEach(([u, v], i) => {
    const y0 = yScale(base), y1 = yScale(base + v);
    let top = y1, h = y0 - y1;
    if (i > 0) h -= 2;                    // gap above the segment below
    if (h <= 0) { base += v; return; }
    const isTop = i === live.length - 1;
    if (isTop) g.append(sv('path', { class: 'bar-' + u, d: roundedTop(x, top, bw, h, 3) }));
    else g.append(sv('rect', { class: 'bar-' + u, x, y: top, width: bw, height: h }));
    base += v;
  });
  svg.append(g);
  return g;
}
function viewPerson(main, key) {
  const P = S.P.get(key);
  if (!P) { viewNotFound(main, 'No person with this identifier is recorded.'); return null; }
  const crumbs = el('nav', { class: 'crumbs', 'aria-label': 'Breadcrumb' }, el('a', { href: '#/people' }, 'People'), el('span', null, '›'), el('span', null, natural(P.n)));
  const asP = P.items.filter(i => i.r === 'P').sort((a, b) => a.d.y - b.d.y);
  const asR = P.items.filter(i => i.r === 'R').sort((a, b) => a.d.y - b.d.y);
  const other = P.items.filter(i => !'PR'.includes(i.r)).sort((a, b) => a.d.y - b.d.y);
  const span = (list) => {
    if (!list.length) return '';
    const u = [...new Set(list.map(i => i.d.u))].map(x => UNI[x]).join(' and ');
    const y0 = list[0].d.y, y1 = list[list.length - 1].d.y;
    return ' at ' + u + ', ' + (y0 === y1 ? y0 : y0 + '–' + y1);
  };
  const sentences = [];
  if (asP.length) sentences.push('Presided at ' + plural(asP.length, 'disputation', 'disputations') + span(asP) + '.');
  if (asR.length) sentences.push('Responded at ' + plural(asR.length, 'disputation', 'disputations') + span(asR) + '.');
  if (other.length) sentences.push('Named in ' + plural(other.length, 'further disputation', 'further disputations') + ' as dedicatee or contributor.');

  const head = el('header', { class: 'person-head' },
    el('h1', null, natural(P.n)),
    el('div', { class: 'sub' },
      P.dates ? el('span', null, lifeDates(P.dates)) : null,
      P.g ? el('a', { href: gndUrl(P.g), rel: 'noopener' }, 'GND ' + P.g) : el('span', null, 'No GND record linked'),
      el('span', { class: 'muted' }, 'Catalogue form: ' + P.n)));
  main.append(crumbs, head, el('p', { class: 'summary-line' }, sentences.join(' ')));
  main.append(el('h3', null, 'Appearances by year'), yearBars(P.items, 760, 120),
    el('div', { class: 'legend' }, el('span', { class: 'key' }, el('span', { class: 'sw', style: '--c: var(--w)' }), 'Wittenberg'), el('span', { class: 'key' }, el('span', { class: 'sw', style: '--c: var(--j)' }), 'Jena')));

  const table = (items, other) => el('div', { class: 'table-wrap' }, el('table', { class: 'data' },
    el('thead', null, el('tr', null, el('th', { class: 'n', scope: 'col' }, 'Year'), el('th', { scope: 'col' }, 'Disputation'), el('th', { scope: 'col' }, other), el('th', { scope: 'col' }, 'University'))),
    el('tbody', null, items.map(i => {
      const d = i.d;
      const counterpart = other === 'Praeses' ? d.p.filter(x => x[4] === 'P') : other === 'Respondents' ? d.p.filter(x => x[4] === 'R') : d.p.filter(x => x[4] === 'P');
      return el('tr', null,
        el('td', { class: 'n' }, String(d.y)),
        el('td', null, el('a', { class: 't', href: recHref(d) }, d.s), i.r !== 'P' && i.r !== 'R' ? el('span', { class: 'pill', style: 'margin-left:6px' }, ROLE[i.r].toLowerCase()) : null),
        el('td', null, counterpart.length ? counterpart.map((x, j) => [j ? ', ' : '', personLink(x)]) : el('span', { class: 'muted' }, '—')),
        el('td', null, uniTag(d.u), d.f ? el('span', { class: 'muted' }, ' · ' + FAC[d.f]) : null));
    }))));

  if (asP.length) main.append(el('h2', null, 'As praeses'), table(asP, 'Respondents'));
  if (asR.length) main.append(el('h2', null, 'As respondent'), table(asR, 'Praeses'));
  if (other.length) main.append(el('h2', null, 'Other appearances'), table(other, 'Praeses'));

  // connections
  const respondents = new Map(), praesides = new Map();
  for (const i of asP) for (const x of i.d.p) if (x[4] === 'R' && x[0] !== P.k) {
    const e = respondents.get(x[0]) || { x, n: 0, y: i.d.y }; e.n++; e.y = Math.min(e.y, i.d.y); respondents.set(x[0], e);
  }
  for (const i of asR) for (const x of i.d.p) if (x[4] === 'P' && x[0] !== P.k) {
    const e = praesides.get(x[0]) || { x, n: 0, y: i.d.y }; e.n++; praesides.set(x[0], e);
  }
  if (respondents.size || praesides.size) {
    main.append(el('h2', null, 'Connections'));
    const later = [...respondents.values()].filter(e => { const Q = S.P.get(e.x[0]); return Q && Q.firstP && Q.firstP > e.y; })
      .sort((a, b) => S.P.get(a.x[0]).firstP - S.P.get(b.x[0]).firstP);
    const cols = el('div', { class: 'two-col' });
    if (respondents.size) {
      cols.append(el('div', null,
        el('h3', null, 'Respondents under ' + natural(P.n) + ' (' + fmt(respondents.size) + ')'),
        later.length ? el('p', { class: 'note' }, fmt(later.length) + (later.length === 1 ? ' of them later presided' : ' of them later presided') + ' at disputations themselves: ',
          later.map((e, i) => [i ? ', ' : '', personLink(e.x), ' (from ' + S.P.get(e.x[0]).firstP + ')']), '.') : null,
        el('ul', { class: 'name-list' }, [...respondents.values()].sort((a, b) => b.n - a.n || a.y - b.y).map(e =>
          el('li', null, personLink(e.x), ' ', el('span', { class: 'count' }, e.n > 1 ? '×' + e.n : String(e.y)))))));
    }
    if (praesides.size) {
      cols.append(el('div', null,
        el('h3', null, 'Praesides under whom ' + natural(P.n) + ' responded'),
        el('ul', { class: 'name-list' }, [...praesides.values()].sort((a, b) => b.n - a.n).map(e =>
          el('li', null, personLink(e.x), ' ', el('span', { class: 'count' }, e.n > 1 ? '×' + e.n : ''))))));
    }
    main.append(cols);
    main.append(egoGraph(P, praesides, respondents));
  }
  return natural(P.n);
}
function egoGraph(P, praesides, respondents) {
  const W = 760, H = 380, cx = W / 2, cy = H / 2 + 6;
  const svg = sv('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Praeses–respondent connections of ' + natural(P.n) });
  const left = [...praesides.values()].sort((a, b) => b.n - a.n).slice(0, 24);
  const right = [...respondents.values()].sort((a, b) => a.y - b.y).slice(0, 60);
  const place = (list, side) => list.map((e, i) => {
    const t = list.length === 1 ? 0.5 : i / (list.length - 1);
    const ang = side === 'L' ? (Math.PI * (0.62 + 0.76 * t)) : (Math.PI * (-0.38 + 0.76 * t));
    const rx = 300, ry = 150;
    return { e, x: cx + rx * Math.cos(ang), y: cy + ry * Math.sin(ang), side };
  });
  const nodes = place(left, 'L').concat(place(right, 'R'));
  for (const n of nodes) svg.append(sv('line', { class: 'edge', x1: cx, y1: cy, x2: n.x, y2: n.y, 'stroke-width': Math.min(3, 0.8 + n.e.n * 0.4) }));
  const colorOf = k => { const Q = S.P.get(k); if (!Q) return 'var(--ink-3)'; return Q.W && Q.J ? 'var(--ink-2)' : Q.W ? 'var(--w)' : 'var(--j)'; };
  const labelEvery = Math.max(1, Math.ceil(right.length / 22));
  nodes.forEach((n, i) => {
    const Q = S.P.get(n.e.x[0]);
    const r = 4 + Math.min(6, Math.sqrt((Q ? Q.nP + Q.nR : 1)) * 1.1);
    const a = sv('a', { href: personHref(n.e.x[0]) });
    a.append(sv('circle', { cx: n.x, cy: n.y, r, fill: colorOf(n.e.x[0]), stroke: 'var(--raised)', 'stroke-width': 2 }));
    const idx = n.side === 'L' ? i : i - left.length;
    if (n.side === 'L' || idx % labelEvery === 0) {
      const sur = natural(n.e.x[1]).split(' ').slice(-1)[0];
      a.append(sv('text', { x: n.x + (n.side === 'L' ? -r - 4 : r + 4), y: n.y + 4, 'text-anchor': n.side === 'L' ? 'end' : 'start' }, sur));
    }
    const t = sv('title', null, natural(n.e.x[1]) + (n.side === 'L' ? ' — praeses' : ' — respondent') + (n.e.n > 1 ? ' (' + n.e.n + '×)' : ''));
    a.append(t);
    svg.append(a);
  });
  svg.append(sv('circle', { cx, cy, r: 9, fill: 'var(--ink)', stroke: 'var(--raised)', 'stroke-width': 2 }));
  svg.append(sv('text', { class: 'center-label', x: cx, y: cy - 16, 'text-anchor': 'middle' }, natural(P.n)));
  if (left.length) svg.append(sv('text', { x: 16, y: 18 }, 'Praesides →'));
  if (right.length) svg.append(sv('text', { x: W - 16, y: 18, 'text-anchor': 'end' }, '→ Respondents'));
  const extra = (praesides.size - left.length) + (respondents.size - right.length);
  return el('figure', { class: 'ego chart', style: 'margin:18px 0 0' }, svg,
    el('figcaption', { class: 'small muted' }, 'Lines join ' + natural(P.n) + ' to the praesides under whom he responded (left) and to his respondents (right). Circle colour gives the university of the other person’s disputations (grey: both).' + (extra > 0 ? ' ' + fmt(extra) + ' further connections are listed above.' : '')));
}

// ------------------------------------------------------------------ people index
function viewPeople(main, params) {
  const state = { q: params.get('q') || '', role: params.get('role') || '', sort: params.get('sort') || 'praeses', dir: params.get('dir') || '' };
  main.append(el('h1', null, 'People'),
    el('p', { class: 'lede' }, fmt(S.P.size) + ' people are named in the disputations, ' + fmt([...S.P.values()].filter(P => P.g).length) + ' of them linked to the Gemeinsame Normdatei (GND). Names follow the catalogue’s preferred forms.'));
  const q = el('input', { id: 'pq', type: 'search', value: state.q, placeholder: 'Filter by name', autocomplete: 'off' });
  const role = el('select', { id: 'prole' },
    el('option', { value: '' }, 'Everyone'), el('option', { value: 'P', selected: state.role === 'P' }, 'Praesides'),
    el('option', { value: 'R', selected: state.role === 'R' }, 'Respondents'), el('option', { value: 'O', selected: state.role === 'O' }, 'Dedicatees and others'));
  const count = el('p', { class: 'muted', style: 'font-family:var(--sans);margin:10px 0' });
  const bar = el('div', { class: 'net-controls' },
    el('div', { class: 'field grow' }, el('label', { for: 'pq' }, 'Name'), q),
    el('div', { class: 'field' }, el('label', { for: 'prole' }, 'Show'), role));
  const cols = [
    { id: 'name', label: 'Name', cmp: (a, b) => a.sort.localeCompare(b.sort) },
    { id: 'dates', label: 'Life dates' },
    { id: 'praeses', label: 'Praeses', n: true, cmp: (a, b) => b.nP - a.nP || b.nR - a.nR },
    { id: 'respondent', label: 'Respondent', n: true, cmp: (a, b) => b.nR - a.nR || b.nP - a.nP },
    { id: 'other', label: 'Other', n: true, cmp: (a, b) => b.nO - a.nO },
    { id: 'years', label: 'Years', cmp: (a, b) => a.y0 - b.y0 || a.y1 - b.y1 },
    { id: 'uni', label: 'University' },
  ];
  const thead = el('thead');
  const tbody = el('tbody');
  const more = el('div', { class: 'more' });
  main.append(bar, count, el('div', { class: 'table-wrap' }, el('table', { class: 'data' }, thead, tbody)), more);
  let shown = 150, rows = [];
  function renderHead() {
    thead.replaceChildren(el('tr', null, cols.map(c => {
      const th = el('th', { scope: 'col', class: c.n ? 'n' : null });
      if (c.cmp) {
        const b = el('button', { type: 'button', 'aria-sort': state.sort === c.id ? (state.dir === 'asc' ? 'ascending' : 'descending') : 'none' }, c.label);
        b.addEventListener('click', () => { state.dir = state.sort === c.id && state.dir !== 'asc' ? 'asc' : ''; state.sort = c.id; apply(); });
        th.append(b);
      } else th.append(c.label);
      return th;
    })));
  }
  function renderBody() {
    tbody.replaceChildren(...rows.slice(0, shown).map(P => el('tr', null,
      el('td', null, el('a', { href: personHref(P.k) }, P.n), P.g ? null : el('span', { class: 'muted small' }, ' (no GND)')),
      el('td', { class: 'dates' }, lifeDates(P.dates)),
      el('td', { class: 'n' }, P.nP ? fmt(P.nP) : ''),
      el('td', { class: 'n' }, P.nR ? fmt(P.nR) : ''),
      el('td', { class: 'n' }, P.nO ? fmt(P.nO) : ''),
      el('td', { class: 'num' }, P.y0 === P.y1 ? String(P.y0) : P.y0 + '–' + P.y1),
      el('td', null, [P.W ? uniTag('W') : null, P.W && P.J ? ' ' : null, P.J ? uniTag('J') : null]))));
    more.replaceChildren();
    if (rows.length > shown) more.append(el('button', { type: 'button', class: 'btn', onclick: () => { shown += 300; renderBody(); } }, 'Show more'), el('span', null, 'Showing ' + fmt(shown) + ' of ' + fmt(rows.length)));
  }
  function apply() {
    state.q = q.value.trim(); state.role = role.value;
    const toks = norm(state.q).split(' ').filter(Boolean);
    rows = [...S.P.values()].filter(P => {
      if (state.role === 'P' && !P.nP) return false;
      if (state.role === 'R' && !P.nR) return false;
      if (state.role === 'O' && !P.nO) return false;
      return toks.every(t => (' ' + P.nn).includes(' ' + t));
    });
    const col = cols.find(c => c.id === state.sort) || cols[2];
    rows.sort((a, b) => (col.cmp ? col.cmp(a, b) : 0) || a.sort.localeCompare(b.sort));
    if (state.dir === 'asc') rows.reverse();
    count.textContent = fmt(rows.length) + (rows.length === 1 ? ' person' : ' people');
    shown = 150;
    renderHead(); renderBody();
    const o = new URLSearchParams();
    if (state.q) o.set('q', state.q);
    if (state.role) o.set('role', state.role);
    if (state.sort !== 'praeses') o.set('sort', state.sort);
    if (state.dir) o.set('dir', state.dir);
    setHashQuiet('people', o);
  }
  let timer = null;
  q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(apply, 150); });
  role.addEventListener('change', apply);
  apply();
  return 'People';
}

// ------------------------------------------------------------------ network view
function viewNetwork(main, params) {
  const MINS = [1, 2, 3, 5, 10, 20];
  const CAP = 6000;      // people the praeses–respondent view will lay out in the browser
  const st = {
    mode: params.get('mode') === 'pr' ? 'pr' : 'lin',
    u: ['W', 'J'].includes(params.get('u')) ? params.get('u') : '',
    f: FAC_ORDER.includes(params.get('f')) ? params.get('f') : '',
    period: PERIODS.some(p => p.id === params.get('period')) ? params.get('period') : 'all',
    min: MINS.includes(+params.get('min')) ? +params.get('min') : 2,
    focus: params.get('focus') || '',
  };
  main.append(el('h1', null, 'Network'),
    el('p', { class: 'lede' }, 'Each circle is a person. The teacher–student view joins each praeses to those of his respondents who later presided themselves. The praeses–respondent view includes every respondent and is best read for a shorter period, one university or one faculty.'));
  const uSeg = el('div', { class: 'seg', role: 'radiogroup', 'aria-label': 'University' },
    ['', 'W', 'J'].map(u => [el('input', { type: 'radio', name: 'nu', id: 'nu-' + (u || 'all'), value: u, checked: st.u === u }), el('label', { for: 'nu-' + (u || 'all') }, u ? uniTag(u) : 'Both')]));
  const fSel = el('select', { id: 'nf' }, el('option', { value: '' }, 'All faculties'), FAC_ORDER.map(f => el('option', { value: f, selected: st.f === f }, FAC[f])));
  const vSel = el('select', { id: 'nv' },
    el('option', { value: 'lin', selected: st.mode === 'lin' }, 'Teacher and student: praesides only'),
    el('option', { value: 'pr', selected: st.mode === 'pr' }, 'Praeses and respondent: everyone'));
  const pSel = el('select', { id: 'np' }, PERIODS.filter(p => !p.sub).map(p => el('option', { value: p.id, selected: st.period === p.id }, p.label)),
    el('optgroup', { label: 'Within 1565–1600' }, PERIODS.filter(p => p.sub).map(p => el('option', { value: p.id, selected: st.period === p.id }, p.label))));
  const mSel = el('select', { id: 'nm' }, MINS.map(n => el('option', { value: n, selected: st.min === n }, n === 1 ? 'Every praeses' : n + ' or more disputations')));
  const find = el('input', { id: 'nfind', type: 'search', placeholder: 'Find a person', value: st.focus ? natural((S.P.get(st.focus) || {}).n || '') : '', list: 'net-names', autocomplete: 'off' });
  const names = el('datalist', { id: 'net-names' });
  const controls = el('div', { class: 'net-controls' },
    el('div', { class: 'field' }, el('label', { for: 'nv' }, 'View'), vSel),
    el('fieldset', { class: 'field' }, el('legend', null, 'University'), uSeg),
    el('div', { class: 'field' }, el('label', { for: 'nf' }, 'Faculty'), fSel),
    el('div', { class: 'field' }, el('label', { for: 'np' }, 'Period'), pSel),
    el('div', { class: 'field' }, el('label', { for: 'nm' }, 'Praesides shown'), mSel),
    el('div', { class: 'field grow' }, el('label', { for: 'nfind' }, 'Highlight'), find, names));
  const canvas = el('canvas', { 'aria-label': 'Network of praesides and respondents. A table of the praesides shown follows below.', role: 'img' });
  const lineKey = el('span', null, el('span', { class: 'line' }), '');
  const status = el('div', { class: 'net-status' });
  const zoomIn = el('button', { type: 'button', class: 'btn', 'aria-label': 'Zoom in' }, '+');
  const zoomOut = el('button', { type: 'button', class: 'btn', 'aria-label': 'Zoom out' }, '−');
  const zoomFit = el('button', { type: 'button', class: 'btn', 'aria-label': 'Fit to view', title: 'Fit to view' }, '⤢');
  const stage = el('div', { class: 'net-stage' }, canvas, status, el('div', { class: 'net-zoom' }, zoomIn, zoomOut, zoomFit));
  const legend = el('div', { class: 'net-legend' },
    el('span', null, el('span', { class: 'dot', style: '--c: var(--w)' }), 'Wittenberg'),
    el('span', null, el('span', { class: 'dot', style: '--c: var(--j)' }), 'Jena'),
    el('span', null, el('span', { class: 'dot both' }), 'Both universities'),
    lineKey,
    el('span', { class: 'muted' }, 'Scroll or pinch to zoom, drag to move, click a circle to open the person.'));
  const tableBox = el('div');
  main.append(controls, stage, legend, tableBox);

  if (typeof d3 === 'undefined') { status.textContent = 'The network library could not be loaded.'; return 'Network'; }

  const ctx = canvas.getContext('2d');
  let nodes = [], links = [], transform = d3.zoomIdentity, hover = null, focusId = st.focus, quad = null, W = 0, H = 0, dpr = 1;
  const colors = {};
  function readColors() { for (const k of ['--w', '--j', '--ink', '--ink-2', '--ink-3', '--raised', '--rule-2', '--paper']) colors[k] = cssVar(k); }
  let unlinked = 0;
  function build() {
    const per = PERIODS.find(p => p.id === st.period);
    const nm = new Map(), lm = new Map();
    const node = x => {
      let n = nm.get(x[0]);
      if (!n) { n = { id: x[0], name: x[1], nP: 0, nR: 0, W: 0, J: 0 }; nm.set(x[0], n); }
      return n;
    };
    const link = (a, b) => {
      const key = a + '>' + b;
      let l = lm.get(key);
      if (!l) { l = { source: a, target: b, n: 0 }; lm.set(key, l); }
      l.n++;
    };
    for (const d of S.D) {
      if (st.u && d.u !== st.u) continue;
      if (st.f && d.f !== st.f) continue;
      if (d.y < per.from || d.y > per.to) continue;
      const pr = d.p.filter(x => x[4] === 'P'), rs = d.p.filter(x => x[4] === 'R');
      if (st.mode === 'lin') {
        // praesides only: a line runs to a respondent who presided himself in this year or later
        for (const a of pr) { const n = node(a); n.nP++; n[d.u]++; }
        for (const a of pr) for (const b of rs) {
          const B = S.P.get(b[0]);
          if (a[0] === b[0] || !B || !B.firstP || B.firstP < d.y) continue;
          node(b); link(a[0], b[0]);
        }
      } else {
        for (const x of pr.concat(rs)) { const n = node(x); if (x[4] === 'P') n.nP++; else n.nR++; n[d.u]++; }
        for (const a of pr) for (const b of rs) if (a[0] !== b[0]) link(a[0], b[0]);
      }
    }
    const keep = new Set();
    for (const n of nm.values()) if (n.nP >= st.min) keep.add(n.id);
    for (const l of lm.values()) if (keep.has(l.source)) keep.add(l.target);
    if (st.mode === 'lin') {
      links = [...lm.values()].filter(l => keep.has(l.source) && keep.has(l.target)).map(l => ({ ...l }));
      const linked = new Set(links.flatMap(l => [l.source, l.target]));
      nodes = [...nm.values()].filter(n => linked.has(n.id));
      unlinked = [...nm.values()].filter(n => keep.has(n.id) && n.nP && !linked.has(n.id)).length;
      // size and colour from the whole career
      for (const n of nodes) { const P = S.P.get(n.id); n.nP = P.nP; n.nR = P.nR; n.W = P.W; n.J = P.J; n.r = 2 + Math.sqrt(P.nP) * 0.75; }
    } else {
      if (st.min === 1) for (const n of nm.values()) keep.add(n.id);
      nodes = [...nm.values()].filter(n => keep.has(n.id));
      links = [...lm.values()].filter(l => keep.has(l.source) && keep.has(l.target)).map(l => ({ ...l }));
      for (const n of nodes) n.r = 2.2 + Math.sqrt(n.nP + n.nR) * 1.9;
      unlinked = 0;
    }
    names.replaceChildren(...nodes.filter(n => n.nP).sort((a, b) => b.nP - a.nP).slice(0, 400).map(n => el('option', { value: natural(n.name) })));
  }
  function layout() {
    const n = nodes.length;
    // fewer, larger steps for large networks, so that the layout settles in a few seconds
    const ticks = n > 3000 ? 90 : n > 1500 ? 140 : Math.min(420, Math.max(160, Math.round(90000 / Math.max(1, n))));
    const sim = d3.forceSimulation(nodes)
      .force('link', d3.forceLink(links).id(d => d.id).distance(l => (st.mode === 'lin' ? 22 : 14) + (l.source.r || 3) + (l.target.r || 3)).strength(st.mode === 'lin' ? 0.4 : 0.55))
      .force('charge', d3.forceManyBody().strength(st.mode === 'lin' ? -34 : n > 900 ? -16 : n > 400 ? -24 : -40).distanceMax(st.mode === 'lin' ? 320 : 260).theta(n > 3000 ? 1.2 : 0.9))
      .force('collide', d3.forceCollide(d => d.r + 1.2).iterations(n > 3000 ? 1 : 2))
      .force('x', d3.forceX(0).strength(0.045))
      .force('y', d3.forceY(0).strength(0.045))
      .alphaDecay(1 - Math.pow(0.001, 1 / ticks))
      .stop();
    for (let i = 0; i < ticks; i++) sim.tick();
    quad = d3.quadtree(nodes, d => d.x, d => d.y);
  }
  function fit(animate) {
    if (!nodes.length) return;
    const xs = nodes.map(n => n.x), ys = nodes.map(n => n.y);
    const x0 = Math.min(...xs) - 20, x1 = Math.max(...xs) + 20, y0 = Math.min(...ys) - 20, y1 = Math.max(...ys) + 20;
    const k = Math.min(4, 0.94 * Math.min(W / (x1 - x0), H / (y1 - y0)));
    const t = d3.zoomIdentity.translate(W / 2, H / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
    d3.select(canvas).transition().duration(animate ? 450 : 0).call(zoom.transform, t);
  }
  function neighbours(id) {
    const s = new Set([id]);
    for (const l of links) { if (l.source.id === id) s.add(l.target.id); if (l.target.id === id) s.add(l.source.id); }
    return s;
  }
  function draw() {
    const w = W, h = H;
    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = colors['--raised']; ctx.fillRect(0, 0, w, h);
    ctx.translate(transform.x, transform.y); ctx.scale(transform.k, transform.k);
    const active = hover ? hover.id : focusId;
    const near = active ? neighbours(active) : null;
    ctx.lineWidth = 0.9 / transform.k;
    for (const l of links) {
      const on = near && (l.source.id === active || l.target.id === active);
      ctx.strokeStyle = on ? colors['--ink'] : colors['--ink-3'];
      ctx.globalAlpha = near ? (on ? 0.9 : 0.08) : 0.32;
      ctx.lineWidth = (on ? 1.4 : 0.8) / transform.k;
      ctx.beginPath(); ctx.moveTo(l.source.x, l.source.y); ctx.lineTo(l.target.x, l.target.y); ctx.stroke();
    }
    ctx.globalAlpha = 1;
    for (const n of nodes) {
      const dim = near && !near.has(n.id);
      ctx.globalAlpha = dim ? 0.18 : 1;
      ctx.beginPath(); ctx.arc(n.x, n.y, n.r + 1.4 / transform.k, 0, 2 * Math.PI); ctx.fillStyle = colors['--raised']; ctx.fill();
      if (n.W && n.J) {
        ctx.beginPath(); ctx.moveTo(n.x, n.y); ctx.arc(n.x, n.y, n.r, Math.PI / 2, Math.PI * 1.5); ctx.closePath(); ctx.fillStyle = colors['--w']; ctx.fill();
        ctx.beginPath(); ctx.moveTo(n.x, n.y); ctx.arc(n.x, n.y, n.r, -Math.PI / 2, Math.PI / 2); ctx.closePath(); ctx.fillStyle = colors['--j']; ctx.fill();
      } else {
        ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, 2 * Math.PI); ctx.fillStyle = n.W ? colors['--w'] : colors['--j']; ctx.fill();
      }
      if (n.id === active) { ctx.lineWidth = 2 / transform.k; ctx.strokeStyle = colors['--ink']; ctx.beginPath(); ctx.arc(n.x, n.y, n.r + 2.5 / transform.k, 0, 2 * Math.PI); ctx.stroke(); }
    }
    ctx.globalAlpha = 1;
    // labels: the busiest praesides, the hovered or highlighted person and their neighbours
    const fs = 12 / transform.k;
    ctx.font = `600 ${fs}px ${cssVar('--sans') || 'sans-serif'}`;
    ctx.textBaseline = 'middle';
    const labelled = new Set();
    const ranked = nodes.filter(n => n.nP).sort((a, b) => b.nP - a.nP);
    const quota = Math.round(Math.min(40, 8 + 14 * transform.k));
    ranked.slice(0, quota).forEach(n => labelled.add(n));
    if (near) for (const n of nodes) if (near.has(n.id)) labelled.add(n);
    for (const n of labelled) {
      if (near && !near.has(n.id)) continue;
      const label = n.id === active ? natural(n.name) : natural(n.name).split(' ').slice(-1)[0];
      const x = n.x + n.r + 3 / transform.k, y = n.y;
      ctx.lineWidth = 3 / transform.k; ctx.strokeStyle = colors['--raised']; ctx.lineJoin = 'round';
      ctx.strokeText(label, x, y);
      ctx.fillStyle = n.id === active ? colors['--ink'] : colors['--ink-2'];
      ctx.fillText(label, x, y);
    }
    ctx.restore();
  }
  function resize() {
    const r = stage.getBoundingClientRect();
    W = Math.max(200, r.width); H = Math.max(200, r.height);
    dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    draw();
  }
  const zoom = d3.zoom().scaleExtent([0.08, 12]).on('zoom', e => { transform = e.transform; draw(); })
    .on('start', () => canvas.classList.add('dragging')).on('end', () => canvas.classList.remove('dragging'));
  d3.select(canvas).call(zoom).on('dblclick.zoom', null);
  function pick(evt) {
    const r = canvas.getBoundingClientRect();
    const [x, y] = transform.invert([evt.clientX - r.left, evt.clientY - r.top]);
    if (!quad) return null;
    const n = quad.find(x, y, 24 / transform.k);
    if (!n) return null;
    const dist = Math.hypot(n.x - x, n.y - y);
    return dist <= n.r + 10 / transform.k ? n : null;
  }
  canvas.addEventListener('pointermove', e => {
    const n = pick(e);
    if (n !== hover) { hover = n; draw(); }
    canvas.style.cursor = n ? 'pointer' : 'grab';
    if (n) {
      tip.show(e, el('div', null, el('div', { class: 'tt-title' }, natural(n.name)),
        n.nP ? el('div', { class: 'tt-row' }, el('span', { class: 'v' }, fmt(n.nP)), el('span', null, 'as praeses' + (st.mode === 'lin' ? ', all years' : ''))) : null,
        n.nR ? el('div', { class: 'tt-row' }, el('span', { class: 'v' }, fmt(n.nR)), el('span', null, 'as respondent' + (st.mode === 'lin' ? ', all years' : ''))) : null,
        el('div', { class: 'small muted' }, [n.W ? 'Wittenberg' : null, n.J ? 'Jena' : null].filter(Boolean).join(' and '))));
    } else tip.hide();
  });
  canvas.addEventListener('pointerleave', () => { hover = null; tip.hide(); draw(); });
  canvas.addEventListener('click', e => { const n = pick(e); if (n) location.hash = personHref(n.id); });
  zoomIn.addEventListener('click', () => d3.select(canvas).transition().duration(250).call(zoom.scaleBy, 1.5));
  zoomOut.addEventListener('click', () => d3.select(canvas).transition().duration(250).call(zoom.scaleBy, 1 / 1.5));
  zoomFit.addEventListener('click', () => fit(true));

  function renderTable() {
    const resp = new Map();
    for (const l of links) { const id = l.source.id || l.source; resp.set(id, (resp.get(id) || 0) + 1); }
    const lin = st.mode === 'lin';
    const top = nodes.filter(n => n.nP).sort(lin ? (a, b) => (resp.get(b.id) || 0) - (resp.get(a.id) || 0) || b.nP - a.nP
                                                 : (a, b) => b.nP - a.nP || a.name.localeCompare(b.name));
    const rows = top.slice(0, 40).map(n => el('tr', null,
      el('td', null, el('a', { href: personHref(n.id) }, natural(n.name))),
      el('td', null, [n.W ? uniTag('W') : null, n.W && n.J ? ' ' : null, n.J ? uniTag('J') : null]),
      el('td', { class: 'n' }, fmt(n.nP)), el('td', { class: 'n' }, fmt(resp.get(n.id) || 0))));
    tableBox.replaceChildren(el('details', { class: 'table-view', open: true },
      el('summary', null, (lin ? 'Praesides in this view, by number of respondents who later presided' : 'Praesides in this view, by number of disputations') +
        (top.length > 40 ? ' (first 40 of ' + fmt(top.length) + ')' : '')),
      el('div', { class: 'table-wrap' }, el('table', { class: 'data' },
        el('thead', null, el('tr', null, el('th', { scope: 'col' }, 'Praeses'), el('th', { scope: 'col' }, 'University'),
          el('th', { scope: 'col', class: 'n' }, lin ? 'Disputations, all years' : 'Disputations'),
          el('th', { scope: 'col', class: 'n' }, lin ? 'Later praesides among respondents' : 'Respondents'))),
        el('tbody', null, rows)))));
  }
  function rebuild() {
    build();
    lineKey.lastChild.textContent = st.mode === 'lin' ? 'Praeses → a respondent of his who later presided' : 'Praeses → respondent';
    if (st.mode === 'pr' && nodes.length > CAP) {
      const big = nodes.length;
      nodes = []; links = []; quad = null; draw();
      status.textContent = 'This selection names ' + fmt(big) + ' people, too many to draw legibly. Choose a shorter period, one university or faculty, a higher threshold, or the teacher–student view.';
      tableBox.replaceChildren();
    } else {
      status.textContent = 'Laying out ' + fmt(nodes.length) + ' people…';
      requestAnimationFrame(() => setTimeout(() => {
        layout(); resize(); fit(false); renderTable();
        status.textContent = st.mode === 'lin'
          ? fmt(nodes.length) + ' praesides · ' + fmt(links.length) + ' teacher–student links' + (unlinked ? ' · ' + fmt(unlinked) + ' praesides without such a link are not shown' : '')
          : fmt(nodes.length) + ' people · ' + fmt(links.length) + ' praeses–respondent links';
      }, 30));
    }
    const o = new URLSearchParams();
    if (st.mode !== 'lin') o.set('mode', st.mode);
    if (st.u) o.set('u', st.u);
    if (st.f) o.set('f', st.f);
    if (st.period !== 'all') o.set('period', st.period);
    if (st.min !== 2) o.set('min', st.min);
    if (focusId) o.set('focus', focusId);
    setHashQuiet('network', o);
  }
  controls.addEventListener('change', e => {
    if (e.target === find) return;
    st.u = (controls.querySelector('input[name="nu"]:checked') || {}).value || '';
    st.f = fSel.value; st.period = pSel.value; st.min = +mSel.value; st.mode = vSel.value;
    rebuild();
  });
  find.addEventListener('change', () => {
    const t = norm(find.value);
    const n = t ? nodes.find(n => norm(natural(n.name)) === t) || nodes.find(n => (' ' + norm(n.name + ' ' + natural(n.name))).includes(' ' + t)) : null;
    focusId = n ? n.id : '';
    if (n) {
      const k = Math.max(transform.k, 1.6);
      d3.select(canvas).transition().duration(450).call(zoom.transform, d3.zoomIdentity.translate(W / 2, H / 2).scale(k).translate(-n.x, -n.y));
    }
    draw();
    const o = new URLSearchParams(parseHash().params);
    if (focusId) o.set('focus', focusId); else o.delete('focus');
    setHashQuiet('network', o);
  });
  const ro = new ResizeObserver(() => resize());
  ro.observe(stage);
  const mq = window.matchMedia('(prefers-color-scheme: dark)');
  const onScheme = () => { readColors(); draw(); };
  mq.addEventListener('change', onScheme);
  const mo = new MutationObserver(onScheme);
  mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  S.netCleanup = () => { ro.disconnect(); mq.removeEventListener('change', onScheme); mo.disconnect(); };
  readColors();
  rebuild();
  return 'Network';
}

// ------------------------------------------------------------------ chronology view
function yearCounts(filter) {
  const years = [];
  for (let y = YEAR_MIN; y <= YEAR_MAX; y++) years.push({ y, W: 0, J: 0 });
  for (const d of S.D) if (!filter || filter(d)) years[d.y - YEAR_MIN][d.u]++;
  return years;
}
function columnChart(years, opts) {
  const W = opts.width || 900, H = opts.height || 300;
  const padL = 40, padR = 8, padB = 26;
  const pw = W - padL - padR;
  const band = pw / years.length, bw = Math.min(24, band * 0.62);
  const xOf = yr => padL + (yr - years[0].y) * band + band / 2;
  // year labels at least 40px apart
  const step = [5, 10, 20, 25, 50].find(s => s * band >= 40) || 50;
  // event markers: numbered circles above the bars, in rows so that close dates do not overlap
  const evRow = [];
  if (opts.events) {
    const ends = [];
    EVENTS.forEach((e, i) => {
      const x = xOf(e.y);
      let r = ends.findIndex(end => x - end >= 19);
      if (r < 0) { r = ends.length; ends.push(-Infinity); }
      ends[r] = x; evRow[i] = r;
    });
  }
  const rows = evRow.length ? Math.max(...evRow) + 1 : 0;
  const padT = opts.events ? 10 + rows * 19 : opts.title ? 34 : 12;
  const ph = H - padT - padB;
  const max = opts.max || Math.max(1, ...years.map(o => o.W + o.J));
  const ticks = niceTicks(max, opts.tickCount || 4);
  const top = ticks[ticks.length - 1];
  const y = v => padT + ph - (v / top) * ph;
  const svg = sv('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': opts.label || 'Disputations per year' });
  if (opts.title) svg.append(sv('text', { class: 'panel-title', x: 0, y: 15 }, opts.title));
  for (const t of ticks) {
    svg.append(sv('line', { class: t ? 'grid-line' : 'axis-line', x1: padL, x2: W - padR, y1: y(t), y2: y(t) }));
    svg.append(sv('text', { x: padL - 8, y: y(t) + 4, 'text-anchor': 'end' }, fmt(t)));
  }
  if (opts.events) {
    EVENTS.forEach((e, i) => {
      const x = xOf(e.y), cy = padT - 12 - evRow[i] * 19;
      svg.append(sv('line', { class: 'event-line', x1: x, x2: x, y1: cy + 8, y2: padT + ph }));
      svg.append(sv('circle', { cx: x, cy, r: 8, fill: 'var(--raised)', stroke: 'var(--ink-3)', 'stroke-width': 1 }));
      svg.append(sv('text', { class: 'event-num', x, y: cy + 4, 'text-anchor': 'middle' }, String(i + 1)));
    });
  }
  const groups = years.map(o => {
    const x = xOf(o.y) - bw / 2;
    const g = stackColumn(svg, x, bw, y, [['W', o.W], ['J', o.J]]);
    if (o.y % step === 0) svg.append(sv('text', { x: xOf(o.y), y: H - 7, 'text-anchor': 'middle' }, String(o.y)));
    return g;
  });
  years.forEach((o, i) => {
    const hit = sv('rect', { class: 'hit', x: xOf(o.y) - band / 2, y: padT, width: band, height: ph, tabindex: 0, 'aria-label': `${o.y}: ${o.W} Wittenberg, ${o.J} Jena` });
    const show = e => {
      const ev = EVENTS.findIndex(ev => ev.y === o.y);
      const box = tipYear(o, String(o.y) + (opts.title ? ' · ' + opts.title : ''));
      box.append(el('div', { class: 'small muted' }, 'Total ' + fmt(o.W + o.J)));
      if (opts.events && ev >= 0) box.append(el('div', { class: 'small', style: 'margin-top:4px;max-width:260px' }, (ev + 1) + '. ' + EVENTS[ev].text));
      tip.show(e.clientX != null ? e : { clientX: hit.getBoundingClientRect().right, clientY: hit.getBoundingClientRect().top + 40 }, box);
    };
    const on = e => { groups[i].classList.add('hover'); show(e); };
    const off = () => { groups[i].classList.remove('hover'); tip.hide(); };
    hit.addEventListener('pointermove', on);
    hit.addEventListener('focus', on);
    hit.addEventListener('pointerleave', off);
    hit.addEventListener('blur', off);
    svg.append(hit);
  });
  return el('div', { class: 'chart' }, svg);
}
function countsTable(years, caption) {
  return el('details', { class: 'table-view' }, el('summary', null, 'Show the figures as a table'),
    el('div', { class: 'table-wrap' }, el('table', { class: 'data' },
      el('caption', { class: 'small muted', style: 'text-align:left;caption-side:top;padding-bottom:6px' }, caption),
      el('thead', null, el('tr', null, el('th', { class: 'n', scope: 'col' }, 'Year'), el('th', { class: 'n', scope: 'col' }, 'Wittenberg'), el('th', { class: 'n', scope: 'col' }, 'Jena'), el('th', { class: 'n', scope: 'col' }, 'Total'))),
      el('tbody', null, years.map(o => el('tr', null, el('td', { class: 'n' }, String(o.y)), el('td', { class: 'n' }, fmt(o.W)), el('td', { class: 'n' }, fmt(o.J)), el('td', { class: 'n' }, fmt(o.W + o.J))))))));
}
function uniLegend() {
  return el('div', { class: 'legend' },
    el('span', { class: 'key' }, el('span', { class: 'sw', style: '--c: var(--w)' }), 'Wittenberg'),
    el('span', { class: 'key' }, el('span', { class: 'sw', style: '--c: var(--j)' }), 'Jena'));
}
function viewChronology(main) {
  const all = yearCounts();
  const sum = (a, b) => all.filter(o => o.y >= a && o.y <= b).reduce((t, o) => t + o.W + o.J, 0);
  const peak = all.reduce((a, o) => (o.W + o.J > a.W + a.J ? o : a));
  main.append(el('h1', null, 'Chronology'),
    el('p', { class: 'lede' }, 'Printed disputations per year. Of the ' + fmt(S.D.length) + ' disputations, ' +
      fmt(sum(1565, 1600)) + ' date from 1565–1600, ' + fmt(sum(1601, 1700)) + ' from the seventeenth century and ' + fmt(sum(1701, 1785)) +
      ' from 1701–1785. The busiest year was ' + peak.y + ', with ' + fmt(peak.W + peak.J) + '. The counts depend on the survival and cataloguing of these prints as well as on the activity of the two universities. The numbers on the chart refer to the events listed below it.'),
    uniLegend(), columnChart(all, { events: true, width: 1000, height: 370, label: 'Printed disputations per year, Wittenberg and Jena, 1565–1785' }),
    el('ol', { class: 'events' }, EVENTS.map((e, i) => el('li', null, el('span', { class: 'n' }, String(i + 1)), el('span', { class: 'y' }, String(e.y)), el('span', null, e.text)))),
    countsTable(all, 'Printed disputations per year'));

  main.append(el('h2', null, 'By faculty'),
    el('p', { class: 'muted', style: 'max-width:72ch' }, 'The same count by faculty, on a common scale. Most printed disputations at Wittenberg came from the faculties of arts and theology; the largest group at Jena came from the faculty of law. ' +
      fmt(S.D.filter(d => !d.f).length) + ' disputations without a faculty are omitted.'));
  const facYears = FAC_ORDER.map(f => ({ f, years: yearCounts(d => d.f === f) }));
  const fmax = Math.max(...facYears.flatMap(o => o.years.map(v => v.W + v.J)));
  main.append(uniLegend(), el('div', { class: 'small-multiples' }, facYears.map(o => {
    const total = o.years.reduce((a, v) => a + v.W + v.J, 0);
    return el('div', null, columnChart(o.years, { title: FAC[o.f] + ' · ' + fmt(total), max: fmax, width: 520, height: 210, tickCount: 3, label: FAC[o.f] + ': disputations per year' }));
  })));

  // most active praesides
  main.append(el('h2', null, 'Most active praesides'));
  const cols = el('div', { class: 'two-col' });
  for (const u of ['W', 'J']) {
    const list = [...S.P.values()].map(P => ({ P, n: P.items.filter(i => i.r === 'P' && i.d.u === u).length }))
      .filter(o => o.n).sort((a, b) => b.n - a.n).slice(0, 12);
    cols.append(el('div', null, el('h3', null, UNI[u]), el('div', { class: 'table-wrap' }, el('table', { class: 'data' },
      el('thead', null, el('tr', null, el('th', { scope: 'col' }, 'Praeses'), el('th', { scope: 'col' }, 'Years'), el('th', { scope: 'col', class: 'n' }, 'Disputations'))),
      el('tbody', null, list.map(o => {
        const ys = o.P.items.filter(i => i.r === 'P' && i.d.u === u).map(i => i.d.y);
        const y0 = Math.min(...ys), y1 = Math.max(...ys);
        return el('tr', null, el('td', null, el('a', { href: personHref(o.P.k) }, natural(o.P.n))), el('td', { class: 'num' }, y0 === y1 ? String(y0) : y0 + '–' + y1), el('td', { class: 'n' }, fmt(o.n)));
    }))))));
  }
  main.append(cols);
  return 'Chronology';
}

// ------------------------------------------------------------------ about view
function viewAbout(main) {
  const m = S.meta || {};
  const cite = SITE.author + ', ' + SITE.title + ', ' + (SITE.release.charAt(0).toLowerCase() + SITE.release.slice(1)) + ', ' + siteUrl() + ' (accessed [date]).';
  const copyBtn = el('button', { type: 'button', class: 'btn' }, 'Copy citation');
  copyBtn.addEventListener('click', () => copyText(cite, copyBtn));
  const P = (...k) => el('p', null, ...k);
  const A = (href, text) => el('a', { href, rel: 'noopener' }, text);
  const nOf = f => fmt(S.D.filter(f).length);
  const prose = el('div', { class: 'prose' },
    el('h1', null, 'About the database'),
    el('p', { class: 'lede' }, 'This database records the academic disputations printed at Wittenberg and Jena between 1565 and 1785, with their praesides, respondents and faculties. It was compiled to answer prosopographical questions: who presided and who responded, how often, in which faculty, and under whom the later praesides had themselves disputed.'),
    el('h2', null, 'The records'),
    P('Each record describes one disputation: its year of printing (and, where the title page announces it, the day), university, faculty, praeses, respondents and others named, printer, extent, numbers in the bibliographies of German printing (VD16, VD17, VD18), the catalogue records used, and links to digitised copies. Titles are given as the cataloguers transcribed them. People are identified by their records in the Gemeinsame Normdatei (GND) where the catalogue supplies one, and appear under the catalogues’ German headings, so that “Abrahamo Calovio” appears as Abraham Calov.'),
    el('h2', null, 'Sources'),
    P('The records derive from the ', A('https://opac.k10plus.de/', 'K10plus'), ' union catalogue of the GBV and SWB library networks, which holds ', A('https://www.bsb-muenchen.de/kompetenzzentren-und-landesweite-dienste/kompetenzzentren/vd-16/', 'VD16'), ', ', A('http://www.vd17.de/', 'VD17'), ' and ', A('https://vd18.de/', 'VD18'), ' and publishes them as open data. All ' + fmt(m.harvest_records || 0) + ' records with Wittenberg or Jena as place of publication and a date between 1565 and 1785 were retrieved through the catalogue’s SRU interface on ' + longDate(m.harvested || '2026-12-11') + '. Of these, ' + fmt(m.k10plus_records || 0) + ' showed some sign of being a disputation and were examined further.'),
    el('h2', null, 'Method'),
    P('A record was counted as a disputation when the catalogue classes it as one, names a praeses or respondent, or transcribes a disputation formula from the title page (', el('em', null, 'praeside'), ', ', el('em', null, 'respondente'), ', ', el('em', null, 'defendet'), ', ', el('em', null, 'auctor et respondens'), '). Orations, the programmes with which deans and rectors announced disputations, promotion acts, occasional verse, collected volumes and disputations held at other universities were excluded. The ' + fmt(m.review || 0) + ' records that these rules could not decide are listed for review and not included.'),
    P('Records of one disputation were merged by VD number and, where they lack one, by year, title and persons, allowing for titles and names spelled differently, but not where they give different ordinal numbers or name different respondents. Editions and issues of the same theses count as one disputation, including an issue printed under the same VD number in a later year. Where the catalogue’s dissertation note dates the disputation five or more years before the printing, the record is placed in the year of the disputation and marked as a reprint (' + nOf(d => d.rp) + ' records).'),
    P('Roles were taken from the catalogue where it states them, otherwise from the title page (the person named after ', el('em', null, 'praeside'), ' being taken as praeses, and the person named with ', el('em', null, 'respondente'), ' or ', el('em', null, 'defendet'), ' as respondent), and failing both from the order of the catalogue’s entries, in which the praeses usually comes first. GND life dates were used to detect misdated records, reprints and namesakes. The faculty was taken from the catalogue where it gives one and otherwise inferred from the title or from the praeses’s other disputations. Record pages state the basis of each role and of each inferred faculty. The roles were then checked against the order of the catalogue’s entries, the ages of the men and their other disputations; the rules behind most discrepancies were corrected, and 112 records were corrected by hand from the title transcriptions (listed with the evidence in ', el('code', null, 'pipeline/corrections.tsv'), ').'),
    el('h2', null, 'Limits'),
    P('Coverage depends on the libraries that contribute to K10plus and on the survival of these small prints. Before the 1580s many theses were not printed separately. No respondent is named in ' + nOf(d => !d.p.some(x => x[4] === 'R')) + ' records, and no faculty in ' + nOf(d => !d.f) + '. A reprint that shares no VD number with the first printing and whose record lacks a dated dissertation note may still appear twice. Roles inferred from the title page or the order of entries will contain some errors, which the transcriptions and digitised copies allow the reader to check.'),
    P(AUDIT_NOTE),
    el('h2', null, 'Planned additions'),
    el('ul', null,
      el('li', null, 'Disputations held only in libraries outside the GBV and SWB networks, from the VD16, VD17 and VD18 databases.'),
      el('li', null, 'Links to the collected volumes and later editions in which disputations were reprinted.'),
      el('li', null, 'Respondents’ places of origin, from the title pages, and links to the matriculation registers.')),
    el('h2', null, 'Citation'),
    el('p', { class: 'cite-text' }, cite), copyBtn,
    P(el('span', { class: 'muted' }, 'Each record page gives a citation for that record.')),
    el('h2', null, 'Re-use'),
    P('The data can be downloaded as ', A('data/disputations.csv.zip', 'CSV'), ' (zipped) or as JSON, in files by period: ',
      (m.parts || []).map((x, i) => [i ? ', ' : '', A('data/' + x.file, x.from + '–' + x.to)]),
      '. They may be re-used with attribution under the ', A('https://creativecommons.org/licenses/by/4.0/', 'Creative Commons Attribution 4.0'), ' licence. The catalogue metadata from which they are drawn remain subject to the terms of the library networks that publish them.'),
    el('h2', null, 'Credits'),
    P('Compiled by ', el('strong', null, SITE.author), ', ' + SITE.affiliation + '. Corrections and additions are warmly welcomed' + (SITE.contact ? '' : '.'), SITE.contact ? [': ', el('a', { href: 'mailto:' + SITE.contact }, SITE.contact), '.'] : null),
  );
  const aside = el('aside', { class: 'about-aside', 'aria-label': 'Figures' },
    el('h3', { style: 'margin-top:0' }, 'Figures'),
    el('dl', null,
      el('dt', null, fmt(m.disputations || S.D.length)), el('dd', null, 'disputations'),
      el('dt', null, fmt(m.wittenberg || 0)), el('dd', null, 'Wittenberg'),
      el('dt', null, fmt(m.jena || 0)), el('dd', null, 'Jena'),
      el('dt', null, fmt(m.with_vd || 0)), el('dd', null, 'with VD numbers'),
      el('dt', null, fmt(m.digitised || 0)), el('dd', null, 'linked to digitised copies'),
      el('dt', null, fmt(m.people || S.P.size)), el('dd', null, 'people'),
      el('dt', null, fmt(m.people_gnd || 0)), el('dd', null, 'with GND records')),
    el('p', { class: 'small', style: 'margin-top:14px' }, 'Data compiled ' + longDate(m.built || '2026-12-11') + '.'));
  main.append(el('div', { class: 'about-grid' }, prose, aside));
  return 'About';
}

function viewNotFound(main, msg) {
  main.append(el('h1', null, 'Not found'), el('p', null, msg || 'There is no page at this address.'), el('p', null, el('a', { href: '#/' }, 'Return to the disputations')));
}

// ------------------------------------------------------------------ start
async function start() {
  const main = document.getElementById('main');
  try {
    await loadData();
    route();
  } catch (err) {
    console.error(err);
    main.replaceChildren(el('p', { class: 'empty' }, 'The data could not be loaded. ' + err.message));
  }
}
start();
})();
