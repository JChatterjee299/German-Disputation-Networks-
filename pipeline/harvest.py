"""Harvest candidate disputation records from the K10plus union catalogue (GBV/SWB), which holds the records of
VD16, VD17 and VD18.

    python pipeline/harvest.py            (Python 3.9+, standard library only)

Every record with Wittenberg or Jena as place of publication is requested through the catalogue's SRU interface,
one year at a time from 1565 to 1785. The raw MARCXML responses are kept (compressed) in pipeline/sru-cache/, so that
an interrupted harvest resumes where it stopped and the extraction can be re-run without new requests. The records
that show any sign of being an academic disputation are written, one JSON object per line, to
pipeline/k10plus_candidates-1.jsonl.gz, -2.jsonl.gz and so on (40,000 records to a file, so that each file stays
small enough to upload through a browser), which pipeline/process.py reads.
"""
import datetime, gzip, json, re, sys, time, unicodedata, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'sru-cache'
OUT = 'k10plus_candidates-{}.jsonl.gz'
PER_FILE = 40000
BASE = 'https://sru.k10plus.de/opac-de-627?version=1.1&operation=searchRetrieve&recordSchema=marcxml'
PLACES = ['Wittenberg', 'Jena']
YEARS = range(1565, 1786)
PAGE = 500
MARC = '{http://www.loc.gov/MARC21/slim}'


def fetch(query, start):
    """One page of results, from the cache if it has been fetched before."""
    key = re.sub(r'\W+', '_', query) + f'_{start}.xml.gz'
    path = CACHE / key
    if path.exists():
        return gzip.decompress(path.read_bytes()).decode('utf-8')
    url = f'{BASE}&maximumRecords={PAGE}&startRecord={start}&query=' + urllib.parse.quote(query)
    for attempt in range(6):
        try:
            with urllib.request.urlopen(url, timeout=120) as resp:
                text = resp.read().decode('utf-8')
            if '<zs:searchRetrieveResponse' not in text and 'searchRetrieveResponse' not in text:
                raise ValueError('unexpected response')
            path.write_bytes(gzip.compress(text.encode('utf-8')))
            return text
        except Exception as err:          # network hiccups and server errors: wait and retry
            wait = 5 * (attempt + 1)
            print(f'  retry {query} @{start} in {wait}s: {err}', file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f'harvest failed for {query} at record {start}')


def total_of(text):
    m = re.search(r'numberOfRecords>(\d+)<', text)
    return int(m.group(1)) if m else 0


def harvest_query(query):
    """All pages for one query; returns the list of page texts."""
    first = fetch(query, 1)
    pages, total = [first], total_of(first)
    for start in range(1 + PAGE, total + 1, PAGE):
        pages.append(fetch(query, start))
    return pages


# ------------------------------------------------------------------ extraction
def subs(df, code):
    return [(s.text or '').strip() for s in df.findall(MARC + 'subfield') if s.get('code') == code]


def allsubs(df):
    return [(s.text or '').strip() for s in df.findall(MARC + 'subfield')]


def extract(rec):
    cf, dfs = {}, []
    for el in rec:
        if el.tag == MARC + 'controlfield':
            cf.setdefault(el.get('tag'), []).append(el.text or '')
        elif el.tag == MARC + 'datafield':
            dfs.append(el)
    by = lambda *tags: [d for d in dfs if d.get('tag') in tags]
    o = {'p': (cf.get('001') or [''])[0], 'f8': (cf.get('008') or [''])[0], 'f7': '|'.join(cf.get('007') or [])}
    o['v'] = []
    for d in by('024'):
        src = (subs(d, '2') or [''])[0].lower()
        if src in ('vd16', 'vd17', 'vd18'):
            num = (subs(d, 'a') or [''])[0]
            if not num:
                continue
            if not num.upper().startswith(src.upper()):
                num = src.upper() + ' ' + num
            o['v'].append(num)
    t = (by('245') or [None])[0]
    o['t'] = ' ¶ '.join(x for c in 'abnp' for x in subs(t, c)) if t is not None else ''
    o['c'] = ' '.join(subs(t, 'c')) if t is not None else ''
    at = []
    for d in by('246'):
        s = (subs(d, 'i') or [''])[0] + '=' + (subs(d, 'a') or [''])[0] + (' : ' + ' '.join(subs(d, 'b')) if subs(d, 'b') else '')
        if re.search('Ansetzung', s, re.I):
            at.append(s.split('=', 1)[1])
    o['at'] = at
    o['pub'] = [[d.get('tag') + (d.get('ind2') or '').strip(), ' ; '.join(subs(d, 'a')), ' ; '.join(subs(d, 'b')), ' ; '.join(subs(d, 'c'))]
                for d in by('264') + by('260')]
    o['x'] = ' | '.join(' '.join(allsubs(d)) for d in by('300'))
    o['n'] = [' '.join(subs(d, 'a')) for d in by('500')]
    o['h'] = ' | '.join(' '.join(allsubs(d)) for d in by('502'))
    o['cit'] = [' '.join(subs(d, 'a')) for d in by('510')]
    o['g'] = [' '.join(subs(d, 'a')) + (' / ' + ' '.join(subs(d, 'x')) if subs(d, 'x') else '') for d in by('655')]
    o['pe'] = [[d.get('tag'), ' '.join(x for x in (' '.join(subs(d, 'a')), ' '.join(subs(d, 'b')), ' '.join(subs(d, 'c'))) if x),
                ' '.join(subs(d, 'd')), next((z[8:] for z in subs(d, '0') if z.startswith('(DE-588)')), ''),
                ','.join(subs(d, '4')), ','.join(subs(d, 'e'))] for d in by('100') + by('700')]
    o['k'] = [[' '.join(subs(d, 'a')) + ('. ' + '. '.join(subs(d, 'b')) if subs(d, 'b') else ''), ','.join(subs(d, '4')),
               next((z[8:] for z in subs(d, '0') if z.startswith('(DE-588)')), '')] for d in by('110') + by('710')]
    o['u'] = [[(subs(d, 'u') or [''])[0], ' ; '.join(subs(d, 'x') + subs(d, 'z') + subs(d, '3'))] for d in by('856')]
    o['r'] = [[d.get('tag'), ' '.join(subs(d, 'i')), ' '.join(subs(d, 'w'))] for d in by('776') + by('775') + by('787')]
    o['carr'] = '|'.join(' '.join(subs(d, 'a')) for d in by('337') + by('338'))
    lang = by('041')
    o['lang'] = ','.join(subs(lang[0], 'a')) if lang else ''
    return o


def year_of(o):
    d1 = (o['f8'] or '')[7:11]
    if re.fullmatch(r'\d{4}', d1):
        return int(d1)
    pub = next((p for p in o['pub'] if p[0].startswith('2641')), o['pub'][0] if o['pub'] else ['', '', '', ''])
    m = re.search(r'1[5-8]\d\d', pub[3] or '')
    return int(m.group(0)) if m else None


def nt(s):
    s = unicodedata.normalize('NFD', (s or '').lower())
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('æ', 'ae').replace('œ', 'oe')
    return re.sub(r'[-=|]+', '', s.replace('vv', 'w').replace('v', 'u').replace('j', 'i'))


TITLE_RE = re.compile(r'(disput|dissert|respond|praesid|presid|defend|tuebi|tueri|uentila|discut|excuti|propugna|these|thesi|propositio|'
                      r'positio|assertio|quaestio|questio|aphoris|problema|exercitatio|diatrib|themata|specimen|inaugural|pro gradu|'
                      r'pro licentia|examin|praes\.|resp\.)')


def is_candidate(o):
    if any(re.search(r'Dissertation|Hochschulschrift|Disputation', g, re.I) for g in o['g']):
        return True
    if o['h']:
        return True
    if any(re.search(r'(^|,)(pra|rsp)(,|$)', p[4]) or re.search(r'praes|präs|resp', p[5], re.I) for p in o['pe']):
        return True
    return bool(TITLE_RE.search(nt(' '.join([o['t'], o['c']] + o['at']))))


def ws(s):
    return re.sub(r'\s+', ' ', str(s if s is not None else '').replace(' ', ' ')).strip()


def to_json(o):
    online = (o['f7'] or '').startswith('cr') or bool(re.search('online', o['carr'] or '', re.I))
    q = 'WJ' if '|' in o['q'] else ('W' if o['q'] == 'Wittenberg' else 'J')
    links = [{'url': ws(u[0]), 'note': ws(u[1])} for u in o['u']]
    rel = [{'tag': ws(r[0]), 'label': ws(r[1]), 'ids': ws(r[2])} for r in o['r']]
    vd = [ws(v) for v in o['v'] if ws(v)]
    if online:
        return {'type': 'O', 'ppn': o['p'], 'q': q, 'inc': '', 'vd': vd, 'year': str(o['y']), 'f8': '', 'pub': [], 'extent': '',
                'title': ws(o['t'][:80]), 'resp': '', 'ansetz': [], 'genre': [], 'note502': '', 'notes': [], 'persons': [],
                'corps': [], 'links': links, 'rel': rel, 'cit': [], 'lang': ''}
    notes = [ws(n) for n in o['n'] if re.search(r'praes|präs|resp|beitr|def\.|disput|verfasser|autor', n, re.I)
             and not re.match('Vorlageform', n, re.I)]
    return {
        'type': 'P', 'ppn': o['p'], 'q': q, 'inc': '', 'vd': vd, 'year': str(o['y']), 'f8': ws((o['f8'] or '')[6:15]),
        'pub': [[ws(x) for x in p] for p in o['pub']], 'extent': ws(o['x']), 'title': ws(o['t'][:1500]), 'resp': ws(o['c'][:600]),
        'ansetz': [ws(a) for a in o['at'] if ws(a)], 'genre': [ws(g) for g in o['g'] if ws(g)], 'note502': ws(o['h']),
        'notes': [n for n in notes if n],
        'persons': [{'tag': ws(p[0]), 'name': ws(p[1]), 'dates': ws(p[2]), 'gnd': ws(p[3]), 'codes': ws(p[4]), 'roles': ws(p[5])} for p in o['pe']],
        'corps': [{'name': ws(k[0]), 'codes': ws(k[1]), 'gnd': ws(k[2])} for k in o['k']],
        'links': links, 'rel': rel, 'cit': [ws(c) for c in o['cit'] if ws(c)], 'lang': ws(o['lang']),
    }


def main():
    CACHE.mkdir(exist_ok=True)
    queries = [f'pica.vlo={place} and pica.jhr={y}' for place in PLACES for y in YEARS]
    recs, counts = {}, {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=3) as pool:
        for query, pages in zip(queries, pool.map(harvest_query, queries)):
            place = query.split('=')[1].split(' ')[0]
            n = 0
            for text in pages:
                root = ET.fromstring(text)
                for rec in root.iter(MARC + 'record'):
                    o = extract(rec)
                    n += 1
                    if o['p'] in recs:
                        if place not in recs[o['p']]['q']:
                            recs[o['p']]['q'] += '|' + place
                    else:
                        o['q'] = place
                        recs[o['p']] = o
            counts[query] = (total_of(pages[0]), n)
            if len(counts) % 20 == 0:
                print(f'{len(counts)}/{len(queries)} queries, {len(recs)} records, {time.time() - t0:.0f}s', flush=True)
    lines = []
    for o in recs.values():
        o['y'] = year_of(o)
        if o['y'] is None or not 1565 <= o['y'] <= 1785:
            continue
        if is_candidate(o):
            lines.append(json.dumps(to_json(o), ensure_ascii=False))
    lines.sort(key=lambda l: json.loads(l)['ppn'])
    for old in HERE.glob('k10plus_candidates*.jsonl.gz'):
        old.unlink()
    for i in range(0, len(lines), PER_FILE):
        with gzip.open(HERE / OUT.format(i // PER_FILE + 1), 'wt', encoding='utf-8') as fh:
            fh.write('\n'.join(lines[i:i + PER_FILE]) + '\n')
    short = [q for q, (total, got) in counts.items() if got < total]
    json.dump({'records': len(recs), 'candidates': len(lines), 'harvested': datetime.date.today().isoformat(),
               'by_query': counts, 'incomplete': short},
              open(HERE / 'harvest_counts.json', 'w'), indent=0)
    print(f'{len(recs)} records harvested; {len(lines)} candidate records written to {OUT.format("*")}; incomplete queries: {short}')


if __name__ == '__main__':
    main()
