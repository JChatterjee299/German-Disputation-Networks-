"""Build the disputations dataset (data/disputations-*.json, disputations.csv.zip, meta.json) from the K10plus
candidate records written by harvest.py.

Run from anywhere:  python pipeline/process.py   (Python 3.9+, standard library only; about three minutes)

Pipeline
  1. load the candidate records (print 'P' and online-reproduction 'O' records)
  2. cluster records describing one edition: shared VD16, VD17 or VD18 number, 776 links, then attachment of
     records without a VD number (same year, similar title, shared GND persons), refused where the records
     give different ordinal numbers or name different respondents
  3. decide, per edition, whether it is an academic disputation (not a programme, oration, poem or collection)
  4. merge the edition's records; assign university, faculty and roles; join editions and issues of one disputation
  5. write data/*.json, a CSV export, and pipeline/review.tsv

Set DISP_DEBUG=<file> to write every decision with its evidence to that file.
"""
import collections, csv, difflib, json, re, sys, unicodedata
import gzip, io, os, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent          # pipeline/
ROOT = HERE.parent                              # repository root (the web site)

def norm_vd(v):
    """VD numbers as the catalogue gives them, normalised: 'VD17: 12:143285M', 'VD17-12:136114N', 'VD17 VD 17 12:162146Q',
    'VD17 547:716367L]', 'VD17 32:654834x' and 'VD17 3:009871T (Verf.-Angabe: Auctor)' are mistyped forms of the
    numbers; 'VD18 10301240-ddd' is a second library's record of the numbered edition. A number that does not have
    the series' form after this ('VD17 3:0118116L') is left out."""
    v = re.sub(r'\s*\((?:Verf|Aerf)\.-Angabe:[^)]*\)|\]$', '', v.strip())
    if v.startswith('VD16'):
        return v
    m = re.match(r'VD\s*(1[78])\s*[-:]?\s*(?:[VB]D\s*1?7\s+)?(.*)$', v)
    if not m:
        return None
    series, rest = m.group(1), re.sub(r'-ddd$', '', m.group(2).strip())
    if series == '17' and re.fullmatch(r'\d{1,4}:\d{6}[\dA-Za-z]', rest):
        return 'VD17 ' + rest.upper()
    if series == '18' and re.fullmatch(r'\d{7}[\dXx](-\d{3})?', rest):
        return 'VD18 ' + rest.upper()
    return None

def load():
    """Candidate records harvested from K10plus (see harvest.py), one JSON object per line, in one or more files."""
    files = sorted(HERE.glob('k10plus_candidates*.jsonl')) or sorted(HERE.glob('k10plus_candidates*.jsonl.gz'))
    if not files:
        raise SystemExit('No candidate records: run pipeline/harvest.py first.')
    recs = {}
    for path in files:
        with (gzip.open(path, 'rt', encoding='utf-8') if path.suffix == '.gz' else open(path, encoding='utf-8')) as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    r['vd'] = r.get('vd', [])                    # VD16, VD17 and VD18 numbers
                    r['vd'] = list(dict.fromkeys(n for n in map(norm_vd, r['vd']) if n))
                    recs[r['ppn']] = r
    return {k: recs[k] for k in sorted(recs)}, {}

RECS, BAD = load()
assert not BAD, BAD
YEAR_FROM, YEAR_TO = 1565, 1785
HARVESTED = ''
try:
    HARVESTED = json.load(open(HERE / 'harvest_counts.json')).get('harvested', HARVESTED)
    HARVEST_RECORDS = json.load(open(HERE / 'harvest_counts.json'))['records']
except (OSError, ValueError, KeyError):
    HARVEST_RECORDS = 0                # no harvest summary: run harvest.py

# ------------------------------------------------------------------ text helpers
def strip_acc(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')

GREEK = str.maketrans({'ē': 'e', 'ō': 'o', 'ā': 'a', 'ī': 'i', 'ū': 'u'})

def ntext(s):
    """Normalise early-modern print for matching: lower case, u=v, i=j, w=vv, no ligatures or punctuation."""
    s = (s or '').translate(GREEK).replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue').replace('Ä', 'Ae').replace('Ö', 'Oe').replace('Ü', 'Ue')
    s = strip_acc(s).lower()
    s = s.replace('æ', 'ae').replace('œ', 'oe').replace('ß', 'ss').replace('ſ', 's')
    s = re.sub(r'(\w)\|\|(\w)', r'\1\2', s)          # a word continued on the next line without a hyphen
    s = re.sub(r'\s*\|\|\s*', ' ', s)
    s = re.sub(r'(\w)[-=⸗]\s+(\w)', r'\1\2', s)     # words broken across title-page lines
    s = s.replace('vv', 'w').replace('v', 'u').replace('j', 'i').replace('y', 'i')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def note_year(r):
    ys = re.findall(r'\b(1[4-7]\d\d)\b', r['note502'])
    return int(ys[-1]) if ys else None

def year(r):
    try:
        return int(r['year'])
    except ValueError:
        return None

def rel_ppns(r):
    out = []
    for x in r['rel']:
        out += re.findall(r'\(DE-627\)(\w+)', x['ids'])
    return out

def gnd_ok(g):
    """GND identifiers carry a mod-11 check character."""
    if not g or not re.fullmatch(r'\d{7,10}[\dX]', g):
        return False
    body, check = g[:-1], g[-1]
    s = sum(int(d) * w for d, w in zip(reversed(body), range(2, 2 + len(body))))
    c = (11 - s % 11) % 11
    return check == ('X' if c == 10 else str(c))

# name forms
def mnorm(w):
    """Spelling-tolerant form for matching names across German and Latinised spellings."""
    w = w.replace('ck', 'k').replace('c', 'k').replace('ph', 'f').replace('th', 't').replace('dt', 't')
    w = w.replace('tz', 's').replace('z', 's').replace('ae', 'a').replace('oe', 'o').replace('ue', 'u')
    w = re.sub(r'(?<=[aeiou])h', '', w)
    return re.sub(r'(.)\1+', r'\1', w)

LATIN_END = re.compile(r'(ius|ium|ii|io|us|um|is|es|ae|i|o|e|a)$')

def surname(name):
    s = name.split(',')[0]
    s = re.sub(r'\b(von|van|de|der|zu|a|ab)\b', ' ', s, flags=re.I)
    parts = [p for p in ntext(s).split() if len(p) > 2]
    return max(parts, key=len) if parts else ''

def forename(name):
    if ',' not in name:
        return ''
    parts = [p for p in ntext(name.split(',', 1)[1]).split() if len(p) > 2 and p not in ('von', 'der', 'den', 'iunior', 'senior')]
    return parts[0] if parts else ''

# German and Latin forms of one forename: Heinrich / Henricus, Ulrich / Udalricus, Lorenz / Laurentius, Hans / Iohannes
FORE_EQ = {'hein': 'henr', 'hinr': 'henr', 'ulri': 'udal', 'huld': 'udal', 'lore': 'laur', 'ueit': 'uitu', 'egid': 'agid',
           'gilg': 'agid', 'hans': 'ioha', 'iost': 'iodo', 'iobs': 'iodo', 'mert': 'mart', 'klau': 'niko', 'iorg': 'geor', 'iurg': 'geor',
           'sieg': 'sigf', 'sige': 'sigf', 'godo': 'gotf', 'goto': 'gotf', 'gode': 'gotf', 'godf': 'gotf', 'gotl': 'gotl', 'mori': 'maur'}

def fcanon(word):
    f = mnorm(ntext(word)).replace('w', 'u')
    return FORE_EQ.get(f[:4], f[:4])

def name_prefixes(name):
    st = mnorm(surname(name))
    base = LATIN_END.sub('', st) if len(LATIN_END.sub('', st)) >= 3 else st
    k = len(base) if len(base) <= 5 else max(5, min(7, len(base) - 2))
    fn = fcanon(forename(name)) if forename(name) else ''
    return base[:k], fn

# respondents' names printed on the title page
FORENAME_LIST = """Iohannes Ioannes Johannes Iohann Hans Georgius Christophorus Christianus Andreas Martinus Paulus Petrus Iacobus Jacobus
Michael Matthaeus Mattheus Matthias Nicolaus Nicolas Henricus Heinricus Fridericus Fredericus Casparus Gasparus Melchior Balthasar Daniel
David Samuel Tobias Zacharias Elias Abrahamus Abraham Gregorius Wolfgangus Wolffgangus Volfgangus Valentinus Conradus Cunradus Laurentius
Bartholomaeus Thomas Simon Stephanus Sebastianus Hieronymus Ioachimus Joachimus Iosephus Leonhardus Leonhartus Leonardus Ludovicus Lodovicus
Sigismundus Sigefridus Sigfridus Gerhardus Gerardus Ericus Ernestus Adamus Adam Albertus Antonius Augustinus Benedictus Bernhardus Carolus
Clemens Cornelius Esaias Isaias Eustachius Franciscus Gabriel Gothofredus Godofredus Gotofredus Gotthardus Gothardus Hermannus Hartmannus
Huldricus Ulricus Udalricus Iodocus Jodocus Iustus Lucas Marcus Mauritius Philippus Polycarpus Reinerus Rudolphus Rodolphus Salomon Theodorus
Theodoricus Timotheus Vitus Wilhelmus Guilielmus Gulielmus Otto Otho Iulius Ambrosius Aegidius Egidius Albinus Blasius Burchardus Cyriacus
Dionysius Eberhardus Erasmus Fabianus Hector Isaacus Israel Lampertus Lambertus Levinus Maximilianus Moses Oswaldus Quirinus Rupertus
Severinus Theophilus Urbanus Volcmarus Volckmarus Wendelinus Iosua Ionas Gallus Marcellus Anselmus Arnoldus Bruno Damianus
Emanuel Eusebius Felix Florianus Gottfridus Hilarius Ignatius Iustinus Leopoldus Lucius Magnus Nathanael Pancratius
Pantaleon Raphael Sixtus Titus Tilemannus Vincentius Wernerus Iosias Jonas Ananias Achatius Alexander
Andronicus Ascanius Casimirus Elisaeus Ezechiel Iustinianus Ludolphus Simeon Sylvester Tiburtius Wigandus""".split()
FORENAME_PREF = {mnorm(ntext(n))[:4] for n in FORENAME_LIST}
TP_MARK = re.compile(r'\b(respondente|respondens|respondentibus|respondebit|respondebunt|respondere conabitur|defendente|defendens|defendet|'
                     r'defendit|defendunt|defendent|defendere conabitur|defendere conabuntur|defendere studebit|defendendam suscepit|'
                     r'defendendas suscepit|defendendam suscipiet|defendendas suscipiet|defendendam suscipit|defendendas suscipit|tuebitur|'
                     r'tueri conabitur|tuebuntur|propugnabit|propugnare conabitur|proponit|proponet|propono|proponunt|exhibet|sustinebit|'
                     r'defensionem subibit|subibit|defendere tentabit|propugnare studebit|tueri studebit|respondere studebit|'
                     r'adfero atque offero|affero atque offero|offero)\b'.replace(' ', r'\s+'))
TP_WEAK = {'proponit', 'proponet', 'propono', 'proponunt', 'exhibet', 'offero', 'adfero atque offero', 'affero atque offero'}
# verbs whose subject may be printed before them: 'M. ANDREAS GODEKEN respondebit'
TP_BACK = {'respondebit', 'respondere conabitur', 'defendet', 'defendit', 'defendere conabitur', 'defendere studebit', 'tuebitur',
           'tueri conabitur', 'propugnabit', 'propugnare conabitur', 'sustinebit', 'defendendam suscipiet', 'defendendas suscipiet'}
TP_PLURAL = {'respondentibus', 'respondebunt', 'defendent', 'defendere conabuntur', 'tuebuntur', 'proponunt'}
TP_ABL = {'respondente', 'defendente', 'respondentibus'}
TP_FILLER = set(('ad diem die hora horis loco et tempore consuetis solitis consueto solito publice pro uiribus uirili ingenii '
                 'ingenioli ingenij exercitii exercitij gratia priuatim in auditorio collegio maiori maiore noui m mag magister dn dni d dominus '
                 'nobilis nobilissimus generosus iuuenis ornatissimus doctissimus humanissimus honestissimus clarissimus eruditus '
                 'cal calend calendas non nonas id idus iun iul iunii iulii febr febru mart mai aug sept octob nouemb decemb ian ianuarii '
                 'hac anno huius mensis eiusdem horis antemeridianis pomeridianis matutinis a ab publico priuato studiosus stud '
                 'artium liberalium philosophiae candidatus baccalaureus deo christo duce iuuante fauente dante uolente auspice '
                 'auxiliante adiuuante annuente clementia diuina diuino numine opt max optimo maximo '
                 'reuerendi reuerendus reuerendo uiri uir uiro domini domino praestantissimi eruditissimi ornatissimi doctissimi '
                 'humanissimi nobilissimi generosi clarissimi honestissimi iuuenes ornatissimo doctissimo '
                 'licentia licentiam theologia consequenda consequendo gradu gradum doctoris doctorum accipiendi summum').split())
PARTICLES = ('a', 'ab', 'de', 'von', 'van', 'zu')

REGION = {'saxo', 'saxonus', 'misnicus', 'misnensis', 'silesius', 'sil', 'lusatius', 'lusatus', 'pomeranus', 'pomer', 'marchicus', 'marchiacus',
          'borussus', 'hassus', 'thuringus', 'tyrigeta', 'variscus', 'voitlandus', 'palatinus', 'austriacus', 'bohemus', 'ungarus', 'pannonius',
          'transyluanus', 'liuonus', 'danus', 'suecus', 'holsatus', 'westphalus', 'francus', 'sueuus', 'bauarus', 'boius', 'noricus',
          'rhetus', 'heluetius', 'anglus', 'scotus', 'belga', 'batauus', 'frisius', 'saxonicus', 'eques', 'nobilis'}
ORIGIN_END = re.compile(r'(ensis|ensi|ense|enses|ensem|anus|ano|inus|ino|icus|ico|iacus|iaco|ates)$')

def is_origin(tok):
    w = ntext(tok.strip('.,'))
    if w in REGION:
        return True
    if mnorm(w)[:4] in FORENAME_PREF:
        return False                 # 'Iohannes Christophorus Fridericus': a surname, not 'from ...'
    return len(w) > 6 and bool(ORIGIN_END.search(w))

def printed_name(tok):
    t = tok.strip('.,;:')
    if t.isupper() or re.match(r'^[A-ZÄÖÜ]{2,}', t):
        t = t[:1] + t[1:].lower()
    t = re.sub(r'^V[vV]', 'W', t)
    if re.match(r'^V[^aeiouyAEIOUY]', t):
        t = 'U' + t[1:]
    t = t[:1] + re.sub(r'vv|vu(?=[aeiouy])', 'w', t[1:])            # Husvvedelius -> Huswedelius, Nostvuicz -> Nostwicz
    t = t[:1] + re.sub(r'(?<=[^aeiouylr])v|v(?=[^aeiouy]|$)', 'u', t)[1:]   # Paulus, Ursinus, Guetermannus; but Silvius
    return t[:1].upper() + t[1:]

def nominative(tok):
    if tok.endswith('one'):
        return tok[:-1]                      # Salomone -> Salomon, Simone -> Simon
    if tok.endswith('ente'):
        return tok[:-3] + 's'                # Clemente -> Clemens
    if tok.endswith('o'):
        return tok[:-1] + 'us'               # Paulo -> Paulus, Mochio -> Mochius
    if tok in ('Ioanne', 'Iohanne', 'Johanne', 'Joanne'):
        return tok + 's'
    if re.search(r'(ari|dre|om|tthi|li|bi|ai|on)a$', tok):
        return tok + 's'                     # Zacharia -> Zacharias, Andrea -> Andreas
    return tok

def tp_name(fores, sur, abl):
    fn = [nominative(printed_name(x)) if abl else printed_name(x) for x in fores]
    sn = [(x.strip('.,').lower() if ntext(x) in PARTICLES else (nominative(printed_name(x)) if abl else printed_name(x))) for x in sur]
    if len(sn) == 3:           # 'Casparus Belvicius à Nostvuicz': surname with territorial name
        return ' '.join(sn) + ', ' + ' '.join(fn)
    if len(sn) == 2:           # 'Ioachimus a Loss'
        return sn[0] + ', ' + ' '.join(fn + [sn[1]])
    return sn[0] + (', ' + ' '.join(fn) if fn else '')

def origin_word(tok):
    w = ntext(tok.strip('.,'))
    return w in REGION or (len(w) > 6 and bool(re.search(r'(ensis|ensi|ense|enses|ensem)$', w)))

def tp_before(toks, is_praeses):
    """The respondent printed before the verb: 'M. ANDREAS GODEKEN respondebit'."""
    j, skipped = len(toks) - 1, 0
    while j >= 0 and (toks[j] in (',', ';', ':') or not ntext(toks[j]) or ntext(toks[j]) in TP_FILLER or origin_word(toks[j])
                      or re.fullmatch(r'[\divxlcdm]+', ntext(toks[j]))):
        j -= 1; skipped += 1
        if skipped > 6:
            return None
    if j < 1 or not toks[j][:1].isupper():
        return None
    sur = toks[j]
    fores, k = [], j - 1
    while k >= 0 and len(fores) < 2 and mnorm(ntext(toks[k]))[:4] in FORENAME_PREF and not toks[k].endswith(','):
        fores.insert(0, toks[k]); k -= 1
    sname = ntext(sur.strip('.,'))
    if not fores or len(sname) < 3 or sname in TP_FILLER or sname in REGION or is_praeses(sname, fores):
        return None
    return tp_name(fores, [sur], False)

def tp_respondents(raw, praesides, with_marks=False):
    """Respondents' names printed after (or before) the respondent formulae of a title page."""
    r1 = re.sub(r'(\w)[-=⸗]\s*\|\|\s*(\w)', r'\1\2', raw)
    r1 = re.sub(r'(\w)\|\|(\w)', r'\1\2', r1)                   # 'VVOLFGANGO CRIBRA||RIO'
    r1 = re.sub(r'\[[^\]]*\]', lambda m: ' ' * len(m.group(0)), r1).replace('||', '  ').replace('|', ' ')
    m_txt = ''.join((c.lower() if len(c.lower()) == 1 else c) for c in r1)
    m_txt = m_txt.replace('v', 'u').replace('j', 'i')
    if len(m_txt) != len(r1):
        return []
    pr_names = [name_prefixes(n) for n in praesides]
    def is_praeses(sname, fores):
        fn = fcanon(fores[0]) if fores else ''
        return any(name_prefixes(sname + ', x')[0] == pp and (not fn or not pf or fn[:3] == pf[:3]) for pp, pf in pr_names)
    found, names = [], []
    for m in TP_MARK.finditer(m_txt):
        mark = re.sub(r'\s+', ' ', m.group(1))
        plural = mark in TP_PLURAL
        abl = mark in TP_ABL
        toks = [t.group(0) for t in re.finditer(r"[^\s,;:()]+|[,;:]", r1[m.end():m.end() + 300])]
        i, skipped, after_gap = 0, 0, False
        while i < len(toks) and len(found) < (6 if plural else 1):
            w = toks[i]
            wn = ntext(w)
            if w in (',', ';', ':') or not wn or wn in TP_FILLER or re.fullmatch(r'[\divxlcdm]+', wn) or len(wn) <= 1:
                after_gap = w in ('...', '…')
                i += 1; skipped += 1
                if skipped > 12:
                    break
                continue
            if mnorm(wn)[:4] not in FORENAME_PREF:
                # '... PÖCKELIVS RATISBONENSIS': the cataloguer left out the forename
                if (after_gap and w[:1].isupper() and len(wn) >= 4 and i + 1 < len(toks) and origin_word(toks[i + 1])
                        and wn not in REGION and not is_praeses(wn, [])):
                    found.append(tp_name([], [w], abl))
                break
            fores, j = [w], i + 1
            while (j < len(toks) and len(fores) < 2 and not fores[-1].endswith(('.', ','))
                   and mnorm(ntext(toks[j]))[:4] in FORENAME_PREF):
                fores.append(toks[j]); j += 1
            if j >= len(toks) or toks[j] in (',', ';', ':') or fores[-1].endswith(('.', ',')):
                break
            if len(fores) == 2 and is_origin(toks[j]):
                sur, k = [fores.pop()], j          # 'Martinus Francus Vtenbachensis': Francus is the surname
            elif ntext(toks[j]) in PARTICLES and j + 1 < len(toks) and toks[j + 1][:1].isupper() and toks[j + 1] not in (',', ';', ':'):
                sur, k = [toks[j + 1], toks[j]], j + 2   # 'Ioachimus a Loss' -> 'Loss, Ioachimus a'
            else:
                sur, k = [toks[j]], j + 1
            if (k + 1 < len(toks) and ntext(toks[k]) in PARTICLES and not sur[0].endswith(('.', ','))
                    and toks[k + 1] not in (',', ';', ':')):
                sur += [toks[k], toks[k + 1]]; k += 2
            sname = ntext(sur[0].strip('.,'))
            if len(sname) < 3 or sname in TP_FILLER or is_praeses(sname, fores) or ntext(sur[0]) in REGION:
                break
            found.append(tp_name(fores, sur, abl))
            if not plural:
                break
            # the next respondent: 'M. IOANNES STREITPERGERVS Curio Variscus ... M. MARTINVS MIRVS VVeidensis ...'
            i, gap = k, 0
            while i < len(toks) and gap < 8 and mnorm(ntext(toks[i]))[:4] not in FORENAME_PREF:
                i += 1; gap += 1
        if not found and mark in TP_BACK:
            before = [t.group(0) for t in re.finditer(r"[^\s,;:()]+|[,;:]", r1[max(0, m.start() - 150):m.start()])]
            nm = tp_before(before, is_praeses)
            if nm:
                found.append(nm)
        for nm in found:
            if all(ntext(nm) != ntext(x) for x, _ in names):
                names.append((nm, mark))
        found = []
    return [nm for nm, mark in names] if not with_marks else names

# ------------------------------------------------------------------ record features
STRONG = re.compile(r'(?<!de )\b(sub praesidio|praeside|praesidente|praesidentis|praes|praeses|(?!de\b)\w+ praesidio|respondente|respondens|respondebit|respondebunt|respondentibus|respondere|resp|disputab\w*|disputand\w*|disputatur|disputaturus|'
                    r'defendere|defendet|defendent\w*|defendend\w*|defendens|def|tuebi\w*|tueri|uentila\w*|discutiend\w*|excutiend\w*|'
                    r'propugna\w*|examinand\w*|conabitur|conabuntur|moderat\w*|exercitii gratia|in auditorio|'
                    r'horis (consuetis|solitis|matutinis|antemeridianis|pomeridianis)|loco et (tempore|horis)|tempore et loco|'
                    r'pro gradu|pro licentia|pro loco|pro summo|pro consequend\w*)\b')
WEAK = re.compile(r'\b(disput\w*|dissertat\w*|disceptat\w*|disquisit\w*|these\w*|thesi\w*|proposition\w*|position\w*|assertion\w*|quaestio\w*|questio\w*|aphoris\w*|'
                  r'problema\w*|exercitatio\w*|diatrib\w*|themata)\b')
HARD_T = re.compile(r'^\W*(oratio|orationes|invitatio|inuitatio|programma|carmen|carmina|epicedi\w*|odae|elegia|epithalam\w*|'
                    r'propempticon|propemptic\w*|propemtic\w*|gratulatio\w*|rector et senat\w*|rector academiae|hymnus|hymenaeus|'
                    r'epigrammat\w*|epigr|idyll\w*|ecloga(?! euangelica)|threnod\w*|oda|in nuptias|syncharistic\w*|syncharistik\w*|confessio fidei)\b')
HARD_G = re.compile(r'Rede|Gedicht|Lyrik|Einblattdruck|Gelegenheitsschrift|Epikedeion|Predigt|Programm|Kalender|Gebet', re.I)
COLL_T = re.compile(r'^\W*(disputationes|disputationum (theologicarum |iuridicarum |physicarum |medicarum |ethicarum |logicarum )?'
                    r'(uolumen|pars|tomus|liber|decas|centuria)|uolumen|syntagma|collegium|corpus|scriptorum publice)\b')
OTHER_UNI = re.compile(r'\b(academia|academiae|uniuersitate|uniuersitatis|gymnasio|lyceo|lycaeo|schola)\s+(\w+\s+){0,2}?'
                       r'(ingolstad\w*|lipsi\w*|helmsta\w*|helmesta\w*|rostoch\w*|francofor\w*|marpurg\w*|tubing\w*|heidelberg\w*|'
                       r'regiomont\w*|altorf\w*|argentin\w*|basil\w*|erford\w*|gryphisw\w*|giess\w*|herborn\w*|uienn\w*|cracou\w*|'
                       r'pragen\w*|lugdun\w*|patau\w*|bonon\w*|monaster\w*|halens\w*|hallens\w*|fridericiana\w*|gotting\w*|'
                       r'kilon\w*|kiliens\w*|rintel\w*|dorpat\w*|upsal\w*|aboens\w*|lundens\w*|erlang\w*|duisburg\w*|'
                       r'harderuic\w*|franeker\w*|groning\w*|ultraiect\w*|argentorat\w*|stetin\w*|gedan\w*|thorun\w*|'
                       r'coburg\w*|casimirian\w*|gothan\w*|zerbst\w*|anhaltin\w*|hamburg\w*|lubec\w*|bremens\w*|elbing\w*|'
                       r'gorlic\w*|zittau\w*|zuiccau\w*|cygne\w*|schulpfort\w*|portens\w*|grimm\w*|misen\w*)')
OWN_UNI = re.compile(r'\b(witeberg\w*|wittenberg\w*|uiteberg\w*|uuiteberg\w*|leucore\w*|leucorea\w*|albiorum|ienens\w*|ihenens\w*|'
                     r'iena\w*|ihena\w*|salan\w*)\b')
W_RE = re.compile(r'\b(witeberg\w*|wittenberg\w*|uiteberg\w*|leucore\w*|albiorum)\b')
J_RE = re.compile(r'\b(ienens\w*|ihenens\w*|ienae|iena|ihenae|salan\w*)\b')

PROG_G = re.compile(r'Universitätsprogramm|Hochschulprogramm|Schulprogramm|^Programm|Einladung|Rede\b|Leichenpredigt|Predigt')
POEM_G = re.compile(r'Gedicht|Lyrik|Glückwunsch|Gelegenheitsschrift:(Tod|Hochzeit|Abschied|Amtsantritt|Geburtstag|Namenstag|Einweihung)')
DISS_502 = re.compile(r'\b(diss\w*|disp\w*|thes\w*|lizenz\w*|licent\w*|habil\w*|inaug\w*|promotion\w*)\b')
PROG_502 = re.compile(r'\b(progr\w*|hochschulprogr\w*|einladung\w*|\w*rede|programm\w*|gedicht\w*|intimation\w*)\b')
PROG_W = re.compile(r'(?<!\bde )\b(programm\w*|propemptic\w*|propemtic\w*|prolusio\w*|inuitatio|inuitat|inuitant|inuitare|'
                    r'intimat|intimant|intimatio|lectori beneuolo|lectoribus beneuolis|beneuolo lectori|lectori s|ciuibus academicis|l s d|s p d|'
                    r's d p|indicit|indicunt)\b')
PROG_OR = re.compile(r'(?<!\bde )\b(gratulat\w*|epicedi\w*|carmen|carmina|ode|oratio|epistola gratulatoria)\b')
OFFICE = re.compile(r'^\W*(?:[a-z0-9]+\s+){0,12}?(?:(?:h t|p t|hoc tempore|hodie|iam|ex|pro|senior (?:et|ac))\s+)?'
                    r'(decanus|prodecanus|prorector|procancellarius|rector (?:academiae|uniuersitatis|magnificus)(?! magnificentissim))\b')
DISP_N = re.compile(r'\b(disputatio|disputationem|disputatione|dissertatio|dissertationem|dissertatione|exercitatio|exercitationem|'
                    r'theses|thesium|positiones|positionum|assertiones|assertionum|quaestio|quaestiones|aphorismi|problema|problemata|'
                    r'diatribe|diatriben|themata|disquisitio|disquisitionem|disceptatio|disceptationem|decas|manipulus|'
                    r'sub praesidio|praeside|praesidente|praes|praeses|resp|respondente|respondens|moderatore|moderante|'
                    r'defendet|defendent|tuebitur|tuebuntur|submittit|submittet|subiiciet|subiicit|uentilabit|disputabit|disputabunt)\b')
INVOC = (r'(?:(?:[a-z]{1,2}|deo|christo|iesu|iehoua|ieoua|duce|auspice|auspicio|iuuante|fauente|adiuuante|annuente|clementer|'
         r'optimo|maximo|ter|in nomine|sanctissimae|trinitatis|bonis|faustis|auibus|feliciter) )*')
DISP_HEAD = re.compile(r'^' + INVOC + r'(?:[a-z0-9]+ ){0,2}?(disputatio\w*|dissertatio\w*|exercitatio\w*|theses|thesis|positiones|'
                       r'propositio\w*|conclusio\w*|assertio\w*|positio\w*|quaestio\w*|aphorism\w*|problema\w*|diatrib\w*|themata|disquisitio\w*|'
                       r'disceptatio\w*|decas|decades|manipulus|centuria|specimen|de|an|num|utrum|sub|praeside|praesidente|'
                       r'praes|praeses|respondente)\b')
SINGLE_HEAD = re.compile(r'^' + INVOC + r'(disputatio|dissertatio|exercitatio|diatribe|disquisitio|disceptatio|theses|positiones|'
                         r'assertiones|conclusiones|propositiones|problema|quaestio)\b')
# an oration or programme with the disputed theses printed after it: 'Subiectae sunt propositiones & quaestiones'
APPENDED = re.compile(r'\b(subiect\w*|adiect\w*|annex\w*|accesser\w*|accedunt|accessit|additae|addita|adiunct\w*)\b.{0,40}'
                      r'\b(proposition\w*|thes\w*|quaestion\w*|disputat\w*|conclusion\w*|position\w*|assertion\w*)')

def features(r):
    f = {}
    f['txt'] = ntext(' '.join([r['title'], r['resp']] + r['ansetz']))
    f['head'] = ntext(r['title'])[:80]
    f['dissG'] = any(g.startswith('Dissertation') and 'sammlung' not in g for g in r['genre'])
    f['collG'] = any('sammlung' in g.lower() for g in r['genre'])
    f['hs'] = any('Hochschulschrift' in g for g in r['genre'])
    n502 = ntext(r['note502'])
    # 'Jena, Univ., Diss., 1709' names a dissertation; 'Jena, Univ., Progr., 1709' and 'Jena, Univ., Univ.-Schr., 1719'
    # (any university publication) do not
    f['h502'] = bool(DISS_502.search(n502)) and not PROG_502.search(n502)
    f['role'] = any(re.search(r'\b(pra|rsp)\b', p['codes']) or re.search(r'pr(ä|ae|æ)s|resp', p['roles'], re.I) for p in r['persons'])
    f['strong'] = bool(STRONG.search(f['txt']))
    f['weak'] = bool(WEAK.search(f['txt']))
    f['hard'] = (bool(HARD_T.search(f['head'])) or any(HARD_G.search(g) for g in r['genre'])
                 or bool(re.search(r'\[(?:Gedicht|Abschiedsgedicht|Hochzeitsgedicht|Glückwunsch|Leichenpredigt|Epicedi)', r['title'])))
    f['coll'] = f['collG'] or bool(COLL_T.search(f['head']))
    f['naut'] = sum(1 for p in r['persons'] if 'aut' in p['codes'].split(','))
    f['other_uni'] = bool(OTHER_UNI.search(f['txt'])) and not OWN_UNI.search(f['txt'])
    # programmes, invitations and occasional verse: the dean's or rector's announcement of a disputation is not the
    # disputation. A programme word or the office-holder's formula before any disputation word decides it; otherwise
    # the catalogue's genre or note decides it unless the title opens as a disputation and names one.
    t5 = f['txt'][:500]
    pw, dn = PROG_W.search(t5), DISP_N.search(t5)
    po = PROG_OR.search(t5) if not (f['dissG'] or f['role']) else None     # 'Oratio Iesu Christi' may be the subject
    of = OFFICE.search(t5[:200])
    pp = min([m.start() for m in (pw, po) if m] + [of.start(1) if of else 9999, 9999])
    dp = dn.start() if dn else 9999
    f['prog_title'] = pp < dp and not APPENDED.search(t5)
    f['prog_cat'] = (any(PROG_G.search(g) for g in r['genre']) or bool(PROG_502.search(n502))
                     or (any(POEM_G.search(g) for g in r['genre']) and not f['dissG'] and not f['role']))
    f['programme'] = f['prog_title'] or (f['prog_cat'] and not (dp < 9999 and DISP_HEAD.match(f['txt'])))
    return f

NOTE_OWN = re.compile(r'\b(wittenberg\w*|witteberg\w*|witeberg\w*|uitemberg\w*|uiteberg\w*|uittemberg\w*|wittemberg\w*|'
                      r'iena|ienae|ihena\w*|ienens\w*)\b')
NOTE_OTHER = re.compile(r'\b(leipzig|lipsiae|strassburg|strasburg|argentorat\w*|frankfurt|francofurt\w*|erfurt\w*|rostock|rostoch\w*|'
                        r'altdorf\w*|halle|halae|giessen|gissae|helmstedt|helmstadt|helmaestad\w*|tuebingen|tubing\w*|rinteln|'
                        r'koenigsberg|regiomont\w*|marburg|greifswald|gripesw\w*|kiel|kilon\w*|heidelberg|goettingen|gottingen|'
                        r'danzig|gedan\w*|basel|basileae|uppsala|upsala|dorpat|leiden|lugduni|utrecht|franeker|groningen|harderwi\w*|'
                        r'duisburg|erlangen|ingolstadt|wien|prag|koeln|mainz|wuersburg|freiburg|dillingen|herborn|zerbst|coburg|'
                        r'gotha|thorn|elbing|zittau|goerlitz|stettin|hamburg|luebeck|bremen|breslau|abo|lund|kopenhagen|hafniae|'
                        r'bremae|lubecae|gothae|altenburg|weissenfels|zeitz|merseburg|naumburg|schulpforta|grimma|meissen)\b')

def note_uni(r):
    """The university that the catalogue's dissertation note names: 'own' (Wittenberg or Jena), 'other', or None."""
    n = ntext(r['note502'])
    if not n:
        return None
    if NOTE_OWN.search(n):
        return 'own'
    return 'other' if NOTE_OTHER.search(n) else None

YEAR_FIXED, REPRINTS = [], []
for r in RECS.values():
    if r['type'] == 'P':
        r['f'] = features(r)
        hy = note_year(r)
        single = len(set(re.findall(r'\b1[5-7]\d\d\b', r['note502']))) == 1
        if hy and year(r) and 1565 <= hy <= 1785 and hy - year(r) >= 5 and single:
            YEAR_FIXED.append((r['ppn'], r['year'], hy))
            r['year'] = str(hy)     # a disputation is not printed years before it is held: the catalogue's date is wrong
        elif hy and year(r) and 1565 <= hy <= 1785 and year(r) - hy >= 5 and single and note_uni(r) != 'other':
            # a later reprint: 'Wittenberg, Univ., Diss., 1685' on an edition of 1760. The disputation belongs to its year.
            REPRINTS.append((r['ppn'], r['year'], hy))
            r['printed'] = year(r)
            r['year'] = str(hy)

# ------------------------------------------------------------------ clustering
parent = {}
def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra

by_vd = collections.defaultdict(list)
for ppn, r in RECS.items():
    find(ppn)
    for v in r['vd']:
        by_vd[v].append(ppn)
for ppns in by_vd.values():
    for p in ppns[1:]:
        union(ppns[0], p)
for ppn, r in RECS.items():
    for q in rel_ppns(r):
        if q in RECS:
            union(ppn, q)

def person_keys(r):
    return {p['gnd'] for p in r['persons'] if p['gnd'] and 'prt' not in p['codes']}

def tkey(r):
    return ntext(r['title'])[:70]

# Evidence that two records with similar titles describe different disputations: different ordinal numbers
# ('Disputatio quinta' / 'Disputatio nona', 'partis quartae' / 'partis sextae'), or different respondents.
ORD_STEM = {'prim': 1, 'secund': 2, 'secun': 2, 'terti': 3, 'quart': 4, 'quint': 5, 'sext': 6, 'septim': 7, 'octau': 8, 'non': 9, 'decim': 10,
            'undecim': 11, 'duodecim': 12, 'uicesim': 20, 'uigesim': 20, 'tricesim': 30, 'trigesim': 30,
            'ultim': 999, 'postrem': 999, 'nouissim': 999}     # 'Disputatio ultima' is not 'Disputatio XVI'
ORD_STEMS = sorted(ORD_STEM, key=len, reverse=True)
ORD_TENS = r'(?:decim|uicesim|uigesim|tricesim|trigesim)(?:a|ae|am|us|i|o)'
ORD_ANY = r'(?:' + '|'.join(ORD_STEMS) + r')(?:a|ae|am|us|i|o)'
ORD_WORD = r'(?:' + ORD_TENS + r'\s*' + ORD_ANY + r'|' + ORD_ANY + r'\s*' + ORD_TENS + r'|' + ORD_ANY + r')'   # 'decima quinta', 'quinta decima'
ORD_KEYWORD = r'(disputatio|disputationis|disputationem|disputationum|disputat|disput|disp|dissertatio|dissertationis|dissertationem|' \
              r'dissertatione|dissertationum|dissert|diss|exercitatio|exercitationis|exercitationum|exetasis|partis|pars|parte|libri|lib|liber|libro|' \
              r'decas|decadis|decade|centuria|centuriae|dom|domin|dominica|dominicae|missus)'
ORD_NUM = r'(\d{1,3}|[iuxlc]{1,7}|' + ORD_WORD + r')'
ORD_AFTER = re.compile(r'\b' + ORD_KEYWORD + r'\s+(?:(?!' + ORD_TENS + r'|' + ORD_ANY + r'|de\b|ex\b|in\b|ad\b|pro\b|super\b|quae\b|qua\b|cum\b|et\b)[a-z]{4,}\s+(?=(?:' + ORD_WORD + r'|[iuxlc]{1,7}|\d{1,3})\b))?'
                       + ORD_NUM + r'(?:\s+(?:et\s+)?(?=ultim|postrem|nouissim)' + ORD_NUM
                       + r'|\s+et\s+' + ORD_NUM + r')?\b')     # 'Disputatio XVI et ultima', 'Disputatio XXIIII & ultima'
ORD_BEFORE = re.compile(r'\b(' + ORD_WORD + r')(?:\s+et\s+(' + ORD_WORD + r'))?\s+' + ORD_KEYWORD + r'\b')  # 'Tertia et ultima disputatio'
ORD_KEY = {'partis': 'p', 'pars': 'p', 'parte': 'p', 'libri': 'l', 'lib': 'l', 'liber': 'l', 'libro': 'l',
           'decas': 'x', 'decadis': 'x', 'decade': 'x', 'centuria': 'y', 'centuriae': 'y',
           'dom': 'g', 'domin': 'g', 'dominica': 'g', 'dominicae': 'g'}     # 'Decas tertia', 'Evangelium Dom. XXII. post Trinit.'
ORD_KEYS = ('d', 'p', 'l', 'e', 'n', 'x', 'y', 'g')

def roman(s):
    v = {'i': 1, 'u': 5, 'x': 10, 'l': 50, 'c': 100, 'd': 500, 'm': 1000}
    vals = [v[c] for c in s]
    total = i = 0
    while i < len(vals):
        j = i
        while j < len(vals) and vals[j] == vals[i]:
            j += 1
        total += (-1 if j < len(vals) and vals[j] > vals[i] else 1) * vals[i] * (j - i)   # IIX = 8
        i = j
    return total

def ordinal_value(s):
    if s.isdigit():
        return int(s) if int(s) <= 80 else None
    if re.fullmatch(r'[iuxlc]+', s):
        return roman(s) if 0 < roman(s) <= 80 else None
    words = re.findall(r'(?:' + '|'.join(ORD_STEMS) + r')(?:a|ae|am|us|i|o)', s)
    return sum(ORD_STEM[next(k for k in ORD_STEMS if w.startswith(k))] for w in words) or None

EPISTLE = re.compile(r'\b(prior|priori|prioris|priorem|posterior|posteriori|posterioris|posteriorem)\b')

PART_NO = re.compile(r'¶\s*(?:dis\w*\.?\s*)?\[?(\d{1,3}(?:\s*,\s*\d{1,3})?)\]?\s*¶')

def ordinals(title):
    t = ntext(title)[:200]
    out = collections.defaultdict(set)
    for m in PART_NO.finditer(title):
        out['n'].add(re.sub(r'\s+', '', m.group(1)))
    for m in EPISTLE.finditer(t):          # 'ex epistola Pauli ad Corinthios priori' / 'posteriori'
        out['e'].add(1 if m.group(1).startswith('prior') else 2)
    for m in ORD_AFTER.finditer(t):
        for g in m.groups()[1:]:
            n = ordinal_value(g) if g else None
            if n:
                out[ORD_KEY.get(m.group(1), 'd')].add(n)
    for m in ORD_BEFORE.finditer(t):
        if m.group(3) in ('partis', 'libri') and not re.search(r'(ae|i)$', m.group(1)):
            continue                    # 'Disputatio decimaquinta partis sextae': the ordinal belongs to the disputation
        for g in (m.group(1), m.group(2)):
            n = ordinal_value(g) if g else None
            if n:
                out[ORD_KEY.get(m.group(3), 'd')].add(n)
    return out

def pkey(p):
    st = mnorm(surname(p['name']))
    stem = LATIN_END.sub('', st) if len(LATIN_END.sub('', st)) >= 3 else st      # 'Hagius' / 'Hagen', 'Richelmius' / 'Reichhelm'
    return (p['gnd'] if gnd_ok(p['gnd']) else '', stem, fcanon(forename(p['name']))[:3] if forename(p['name']) else '')

def same_name(x, y):
    if x[0] and x[0] == y[0]:
        return True
    if len(x[1]) < 3 or len(y[1]) < 3:
        return False
    if x[2] and y[2] and x[2] != y[2]:
        return False                                   # David Runge and Johannes Runge
    r = difflib.SequenceMatcher(None, x[1], y[1]).ratio()
    return r >= 0.85 or (r >= 0.6 and x[2] != '' and x[2] == y[2])

def cluster_info(ppns):
    allp, sec, main, oth = [], [], [], []
    ords = collections.defaultdict(set)
    for m in ppns:
        r = RECS[m]
        if r['type'] != 'P':
            continue
        for k, v in ordinals(r['title']).items():
            ords[k] |= v
        for nm, mark in tp_respondents(r['title'] + ' ; ' + r['resp'], [p['name'] for p in r['persons'] if p['tag'] == '100'], True):
            if mark in TP_WEAK:
                continue
            x = pkey({'gnd': '', 'name': nm})
            allp.append(x); sec.append(x)
        for p in r['persons']:
            if 'prt' in p['codes'].split(','):
                continue
            x = pkey(p)
            allp.append(x)
            if not p['codes'] or re.search(r'\b(aut|pra|rsp)\b', p['codes']):
                (main if p['tag'] == '100' else sec).append(x)
            elif 'oth' in p['codes'].split(',') and not re.search(r'Heilige|Apostel|Prophet|Evangelist|Kaiser|König|Herzog|Kurfürst', p['name']):
                oth.append(x)
    return allp, sec, main, ords, oth

def conflict(A, B):
    """True when two groups of catalogue records evidently describe different disputations."""
    a_all, a_sec, a_main, a_ord, a_oth = A
    b_all, b_sec, b_main, b_ord, b_oth = B
    if any(a_ord.get(k) and b_ord.get(k) and not (a_ord[k] & b_ord[k]) for k in ORD_KEYS):
        return True
    # a part number ('¶ [2] ¶') against a disputation number ('Themata disputationis primae')
    for x_ord, y_ord in ((a_ord, b_ord), (b_ord, a_ord)):
        nums = {int(n) for n in x_ord.get('n', ()) if n.isdigit()}
        if nums and not x_ord.get('d') and y_ord.get('d') and not y_ord.get('n') and not (nums & y_ord['d']):
            return True
    if any(same_name(x, y) for x in a_sec for y in b_sec):
        return False                                   # a shared respondent: the same disputation
    a_un = [x for x in a_sec + a_oth if not any(same_name(x, y) for y in b_all)]
    b_un = [x for x in b_sec + b_oth if not any(same_name(x, y) for y in a_all)]
    if a_un and b_un:
        return True                                    # each names a respondent the other lacks
    return bool(a_main and b_main and not any(same_name(x, y) for x in a_main for y in b_all)
                and not any(same_name(x, y) for x in b_main for y in a_all))

clusters = collections.defaultdict(list)
for ppn in RECS:
    clusters[find(ppn)].append(ppn)
members_of = {root: list(m) for root, m in clusters.items()}
info = {}
def info_of(root):
    root = find(root)
    if root not in info:
        info[root] = cluster_info(members_of[root])
    return info[root]
def merge(a, b):
    ra, rb = find(a), find(b)
    if ra == rb:
        return
    union(ra, rb)
    members_of[ra] = members_of.get(ra, []) + members_of.pop(rb, [])
    info.pop(ra, None); info.pop(rb, None)

with_vd = {root: m for root, m in clusters.items() if any(RECS[x]['vd'] for x in m)}

# Candidate pairs are limited to records of the same year that share a GND person or a word of the title that is rare in
# that year; pairs outside these could not reach the similarity thresholds below.
def title_words(tk):
    return {w for w in tk[:50].split() if len(w) > 3}

class YearIndex:
    def __init__(self, entries):
        self.entries = entries                     # (root, tkey, GND persons)
        self.by_gnd, self.by_word = collections.defaultdict(list), collections.defaultdict(list)
        for i, (root, tk, pk) in enumerate(entries):
            for g in pk:
                self.by_gnd[g].append(i)
            for w in title_words(tk):
                self.by_word[w].append(i)
    def candidates(self, tk, pk, rare=50):
        found = set()
        for g in pk:
            found.update(self.by_gnd.get(g, ()))
        for w in title_words(tk):
            hits = self.by_word.get(w, ())
            if len(hits) <= rare:
                found.update(hits)
        return sorted(found)

index = collections.defaultdict(list)
for root, members in with_vd.items():
    for m in members:
        r = RECS[m]
        if year(r):
            index[year(r)].append((root, tkey(r), person_keys(r)))
year_index = {y: YearIndex(entries) for y, entries in index.items()}

attached = blocked = 0
for root, members in list(clusters.items()):
    if root in with_vd:
        continue
    r = next((RECS[m] for m in members if RECS[m]['type'] == 'P'), RECS[members[0]])
    y = year(r)
    if not y or y not in year_index:
        continue
    tk, pk = tkey(r), person_keys(r)
    yi = year_index[y]
    cands = []
    for i in yi.candidates(tk, pk):
        root2, tk2, pk2 = yi.entries[i]
        ratio = difflib.SequenceMatcher(None, tk[:50], tk2[:50]).ratio()
        shared = len(pk & pk2)
        score = 0
        if shared and ratio >= 0.55:
            score = ratio + 0.2 * shared
        elif ratio >= 0.88 and len(tk) >= 25:
            score = ratio
        if score:
            cands.append((score, i, root2))
    for n, (score, i, root2) in enumerate(sorted(cands, key=lambda c: (-c[0], c[1]))):
        if conflict(info_of(root), info_of(root2)):
            blocked += (n == 0)
            continue
        merge(root2, root)
        attached += 1
        break

# records without a VD number that describe the same edition as each other
clusters = collections.defaultdict(list)
for ppn in RECS:
    clusters[find(ppn)].append(ppn)
novd = [root for root, m in clusters.items() if not any(RECS[x]['vd'] for x in m)]
by_year = collections.defaultdict(list)
for root in novd:
    ps = [RECS[x] for x in clusters[root] if RECS[x]['type'] == 'P']
    if not ps:
        continue
    r = ps[0]
    by_year[r['year']].append((root, tkey(r), person_keys(r)))
for y, items in by_year.items():
    yi = YearIndex(items)
    for i, (ra, ta, pa) in enumerate(items):
        for j in yi.candidates(ta, pa):
            if j <= i:
                continue
            rb, tb, pb = items[j]
            ratio = difflib.SequenceMatcher(None, ta[:50], tb[:50]).ratio()
            if ((ratio >= 0.9 and (pa & pb or not pa or not pb)) or (ratio >= 0.7 and len(pa & pb) >= 2)) \
                    and not conflict(info_of(ra), info_of(rb)):
                merge(ra, rb)

clusters = collections.defaultdict(list)
for ppn in RECS:
    clusters[find(ppn)].append(ppn)
print('records', len(RECS), 'editions', len(clusters), 'fuzzy-attached', attached, '; best match refused as a different disputation', blocked)

# ------------------------------------------------------------------ inclusion
# Hand decisions for editions that the rules leave undecided (keyed by any PPN in the edition).
MANUAL = {
    # include: disputation theses, collation theses, promotion quaestiones
    '1700750321': 'yes', '1113169362': 'yes', '1102278122': 'yes', '567322521': 'yes', '65505913X': 'yes',
    '568192419': 'yes', '149971524': 'yes', '1927979420': 'yes', '56777399X': 'yes', '745506933': 'yes',
    '1120048362': 'yes', '1113399864': 'yes', '568244001': 'yes', '111339904X': 'yes', '1113397578': 'yes',
    # exclude: collections, treatises, textbooks, polemics, disputations held elsewhere
    '745488013': 'no', '734332181': 'no', '655049819': 'no', '1106428323': 'no', '687537207': 'no',
    '745498558': 'no', '1751418014': 'no', '665442831': 'no', '1652204415': 'no', '1099581362': 'no',
    '1096263610': 'no', '680541802': 'no', '1151825123': 'no', '796419485': 'no',
    '567190226': 'yes', '568133560': 'yes', '595094805': 'yes', '728630230': 'yes', '56821661X': 'yes', '1108922554': 'yes',
    '1355929199': 'no', '567188531': 'no', '610000411': 'no',
    '567574296': 'no',   # Forster, Dissertatio apologetica pro iure Iustinianeo (1598): a treatise
    '1103070886': 'no',  # Aristotle, Topics book VIII (1593): a text edition
    '728620057': 'no',   # Sagittarius, Exercitationes physicae ... disputatae et ventilatae: a collected volume
    '567729486': 'no',   # Confessio fidei ... Carolo V. exhibita (1598): the Augsburg Confession
    '568064453': 'no',   # De peccato originis scripta quaedam contra Manichaeorum delirium (1571): polemical writings
    '567677419': 'no',   # In nuptias ... Abeli Strasburgi (1579): wedding verse
    '1148209875': 'no', '536287090': 'no',   # Meisner, Tractatus de descensu Christi ad inferos (1663): a treatise
    '147140439': 'no',   # Arumaeus, De Romani teuton. imperii vicariatu (1619), reprinted in a collected edition of 1733
    '591721104': 'no',   # Wernsdorf, Disputationes academicae, vol. I (1736): a collected volume
    '1120923700': 'no',  # Michael Walther, Demonstratio quod religio Lutherana sit vera (1750), edited by Biehler: a text edition
}
ORATION = re.compile(r'\b(oratio|orationes|actus|actu|declamatio|panegyric\w*|carmen|carmina|elegia|epiced\w*|epithalam\w*|hymnus|ecloga|idyll\w*|propempticon|poema\w*|historia)\b')
OR_GENRE = re.compile(r'(?<!\bde )(?<!\bex )\b(oratio|orationes|actus|declamatio|panegyric\w*|panegyris|carmen|carmina|elegia|'
                      r'epiced\w*|epithalam\w*|hymnus|idyll\w*|propempticon|poema\w*)\b')
EXPLICIT = re.compile(r'\b(praes|praeses|praeside|praesidio|praesidente|resp|respondens|respondente|moderatore|moderante)\b')
DISP_WORD = re.compile(r'\b(disput\w*|dissertat\w*|disceptat\w*|disquisit\w*|these\w*|thesi\w*|proposition\w*|position\w*|assertion\w*|quaestio\w*|themata)\b')

COLL_NUM = re.compile(r'\b(disputationes|exercitationes)\s+(tres|quatuor|quattuor|quinque|sex|septem|octo|nouem|decem|undecim|duodecim|'
                      r'tredecim|quatuordecim|quattuordecim|quindecim|sedecim|septendecim|octodecim|nouendecim|uiginti|triginta|[xui]{3,})\b'
                      r'|\bselectarum disputationum\b|\bdisputationum\b.{0,60}\buolumen\b')
PART = re.compile(r'¶\s*(?:dis\w*\.?\s*(?:\[?\d{1,2}\]?|[IVXL]{1,6}\.?|\w+)|\[?\d{1,2}\]?|[IVXL]{1,6}\.)\s*¶', re.I)

def is_part(r):
    """A catalogue record for one disputation within a collection: 'Disputationes octodecim ... ¶ Disputatio 2 ¶ ...'."""
    return bool(PART.search(r['title']))

ANNO = re.compile(r'\banno\s+(?:domini\s+|salutis\s+|christi\s+|a christo nato\s+|aerae christianae\s+)?'
                  r'(1[5-7]\d\d|m\s*d\s*[dclxui ]{0,14}|\d\d)\b')

def title_year(title, printed=None):
    """'Anno M D XCII', 'Anno M DC LXXX', 'Anno 1592', 'Anno 91' in a title transcription; a two-figure year is read
    in the century that puts it nearest before the year of printing."""
    m = ANNO.search(ntext(title))
    if not m:
        return None
    g = m.group(1).replace(' ', '')
    if g.isdigit():
        n = int(g)
        if n > 1000:
            return n
        options = [c + n for c in (1500, 1600, 1700) if not printed or c + n <= printed]
        return max(options) if options else None
    n = roman(g)
    return n if 1500 <= n <= 1800 else None


def decide(members):
    for m in members:
        if m in MANUAL:
            return MANUAL[m], 'editor'
    ps = [RECS[m] for m in members if RECS[m]['type'] == 'P']
    if not ps:
        return 'no', 'online record only'
    for r in ps:
        hy = note_year(r)
        if hy and year(r) and (hy > 1785 or hy < 1560) and abs(hy - year(r)) >= 5:
            return 'no', ('reprint of a disputation held in %d' if hy < year(r) else 'misdated: the dissertation note gives %d') % hy
    F = [r['f'] for r in ps]
    anyf = lambda k: any(f[k] for f in F)
    if anyf('other_uni'):
        return 'no', 'held at another university'
    if any(note_uni(r) == 'other' for r in ps) and not any(note_uni(r) == 'own' for r in ps):
        return 'no', 'held at another university'       # 'Ursprüngl.: Leipzig, Univ., Diss., 1697', reprinted at Jena
    if any(COLL_NUM.search(f['txt'][:300]) for f in F) and not any(is_part(r) for r in ps):
        return 'no', 'collected volume'
    if anyf('coll') and not anyf('role'):
        return 'no', 'collected volume'
    if all(f['programme'] for f in F):
        return 'no', 'programme, oration or occasional verse'
    heads = [f['txt'][:160] for f in F]
    if any(ORATION.search(h) for h in heads) and not any(DISP_WORD.search(f['txt'][:220]) for f in F):
        # 'De actu et potentia', 'Ecloga evangelica ... praeside Mayero': a topic, not an oration, when the catalogue
        # or the title names a praeses or respondent and the title does not open with 'Oratio', 'Carmen' and the like
        # 'Oratio', 'Actus promotionis', 'Panegyris actus doctorei' name what the print is, whoever presided
        if any(OR_GENRE.search(h) for h in heads) or not (anyf('role') or any(EXPLICIT.search(f['txt']) for f in F)):
            return 'no', 'oration or academic act'
    cat = anyf('dissG') or anyf('role') or anyf('h502')
    explicit = anyf('role') or any(re.search(r'\b(praes|resp|praeside|praesidio|respondente)\b', f['txt']) for f in F)
    hard = all(f['hard'] for f in F)
    if cat and not hard:
        return 'yes', 'catalogue'
    if cat and hard:
        return ('yes', 'catalogue') if explicit else ('no', 'oration/programme/poem')
    if anyf('strong'):
        if hard and not explicit:
            return 'no', 'oration/programme/poem'
        return 'yes', 'title'
    if anyf('hs') and max(f['naut'] for f in F) >= 2 and not hard:
        return 'yes', 'academic print with two authors'
    if anyf('weak') and not hard and (anyf('hs') or max(f['naut'] for f in F) >= 2):
        # a university print whose title opens with the name of one disputation ('Disputatio de causa morali'),
        # not with its author's name or a plural ('Disputationes isagogicae', 'Dissertationum ... pentas')
        if any(SINGLE_HEAD.match(f['txt']) and not re.search(r'\bepistolic\w*', f['txt'][:120]) for f in F):
            return 'yes', 'title'
        return 'review', 'weak'
    return 'no', 'no disputation evidence'

decisions = {root: decide(m) for root, m in clusters.items()}

# a programme catalogued twice, once without the words that mark it ('De cyprino monstroso rostrato', Hamberger's
# propempticon of 1748, entered once as 'Jena, Med. Diss.'): same year, same single author, same subject words
def subject_set(r):
    return {w for w in ntext(r['title']).split() if len(w) > 4}
programmes = collections.defaultdict(list)
for root, m in clusters.items():
    if decisions[root][1].startswith('programme'):
        for x in m:
            r = RECS[x]
            if r['type'] == 'P' and r['persons']:
                programmes[(r['year'], ntext(r['persons'][0]['name']))].append(subject_set(r))
for root, m in clusters.items():
    if decisions[root][0] != 'yes':
        continue
    ps = [RECS[x] for x in m if RECS[x]['type'] == 'P']
    if any(re.search(r'\b(pra|rsp)\b', p['codes']) for r in ps for p in r['persons']):
        continue
    auts = {ntext(p['name']) for r in ps for p in r['persons'] if 'aut' in p['codes'].split(',')}
    if len(auts) != 1:
        continue
    a = next(iter(auts))
    for r in ps:
        w = subject_set(r)
        if len(w) >= 2 and any(len(w & pw) / len(w) >= 0.75 for pw in programmes.get((r['year'], a), [])):
            decisions[root] = ('no', 'programme, oration or occasional verse')
            break
print(collections.Counter(d[0] for d in decisions.values()))
print(collections.Counter(d[1] for d in decisions.values()).most_common())

if os.environ.get('DISP_DEBUG'):          # every decision with its evidence, for auditing (not published)
    with open(os.environ['DISP_DEBUG'], 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, delimiter='\t')
        w.writerow(['decision', 'reason', 'flags', 'ppns', 'year', 'title', 'resp', 'genre', 'persons'])
        for root, m in clusters.items():
            ps = [RECS[x] for x in m if RECS[x]['type'] == 'P'] or [RECS[x] for x in m]
            r = ps[0]
            fl = ','.join(k for k in ('dissG', 'role', 'h502', 'hs', 'hard', 'strong', 'weak', 'coll')
                          if any(p.get('f', {}).get(k) for p in ps))
            w.writerow([decisions[root][0], decisions[root][1], fl, ' '.join(m), r.get('year', ''),
                        r['title'][:300], r['resp'][:200], '; '.join(sorted({g for p in ps for g in p['genre']}))[:200],
                        '; '.join('%s[%s]' % (p['name'], p['codes']) for p in r['persons'])[:300]])

# ------------------------------------------------------------------ merging
def best_print(ps):
    def score(r):
        return (bool(r['vd']), r['f']['role'], '||' in r['title'], len(r['persons']), len(r['title']) + len(r['resp']))
    return max(ps, key=score)

UNI_NAME = {'W': 'Wittenberg', 'J': 'Jena'}

def university(ps):
    for r in ps:
        h = ntext(r['note502'])
        if re.search(r'\bwittenberg|\bwiteberg', h):
            return 'W', 'catalogue'
        if re.search(r'\biena\b|\bienae\b|\bihenae\b|\bienens', h):
            return 'J', 'catalogue'
    txt = ' '.join(r['f']['txt'] for r in ps)
    w, j = bool(W_RE.search(txt)), bool(J_RE.search(txt))
    if w and not j:
        return 'W', 'title'
    if j and not w:
        return 'J', 'title'
    qs = [r['q'] for r in ps if r['q'] in ('W', 'J')]
    return (collections.Counter(qs).most_common(1)[0][0] if qs else 'W'), 'place of printing'

FAC_LABEL = {'theol': 'Theology', 'jur': 'Law', 'med': 'Medicine', 'phil': 'Arts and philosophy'}
FAC_KW = {
    'theol': r'theolog\w*|ecclesi\w*|sacrament\w*|baptism\w*|coena\w*|eucharist\w*|iustificat\w*|peccat\w*|trinitat\w*|'
             r'spiritu sancto|spiritus sancti|euangeli\w*|scriptur\w*|apostol\w*|symbol\w*|catechis\w*|resurrection\w*|'
             r'praedestinat\w*|decalog\w*|angel\w*|diabol\w*|missa\w*|papatu|pontifici\w*|iesuit\w*|caluin\w*|zwingl\w*|'
             r'ubiquit\w*|idiomatum|filio dei|de deo|diuinit\w*|poenitent\w*|absolution\w*|libero arbitrio|bonis operibus|'
             r'incarnation\w*|antichrist\w*|purgatori\w*|inuocation\w*|imagine dei|ecclesiastic\w*|christologi\w*|'
             r'persona christi|christi mediatoris|coniugio|redemption\w*|regeneration\w*|electione|praedestinatione|'
             r'sanctorum|fide iustificante|lege et euangelio|coena domini|coenae dominicae',
    'jur': r'iuris|iure ciuili|iure canonico|iurid\w*|pandect\w*|institution\w*|digest\w*|feud\w*|actione\w*|actionibus|'
           r'contract\w*|obligation\w*|tutel\w*|curator\w*|seruitut\w*|dotibus|dote|testament\w*|haered\w*|hered\w*|'
           r'usucapion\w*|praescription\w*|iniuri\w*|delict\w*|criminibus|sponsal\w*|emption\w*|locatione|mandat\w*|pact\w*|'
           r'stipulation\w*|possession\w*|iurisdiction\w*|appellation\w*|fideicommiss\w*|usufruct\w*|emphyteus\w*|'
           r'pignor\w*|hypothec\w*|compensation\w*|interesse|usur\w*|legat\w*|codicill\w*|donation\w*|restitution\w*|'
           r'iuramento|iurisiurandi|exception\w*|executione|litis|processu iudiciario|conditione indebiti|regul\w* iuris|'
           r'iustitia et iure|iustitia ac iure|action\w*|inst|instit|emphyteutic\w*|solution\w*|acceptilation\w*|furto|rapina|'
           r'nuptiis|dotium|pandectarum|codicis|nouell\w*',
    'med': r'medic\w*|morb\w*|febr\w*|temperament\w*|epilep\w*|apoplex\w*|uertig\w*|paralys\w*|conuulsion\w*|hydrop\w*|'
           r'podagr\w*|pestilent\w*|peste|curation\w*|pharmac\w*|anatom\w*|humor\w*|sanguin\w*|pulsu\w*|urin\w*|uenen\w*|'
           r'phlebotom\w*|chirurg\w*|melanchol\w*|catarrh\w*|pleurit\w*|dysenteri\w*|hippocrat\w*|galen\w*|sanitat\w*|'
           r'medend\w*|cephalalgi\w*|dolore capitis|ictero|calculo renum|lue uenerea|scorbut\w*',
    'phil': r'logic\w*|dialectic\w*|physic\w*|physiolog\w*|ethic\w*|politic\w*|metaphysic\w*|rhetoric\w*|grammatic\w*|'
            r'mathemat\w*|astronom\w*|geograph\w*|optic\w*|musica\w*|sensu\w*|motu|caelo|coelo|meteor\w*|element\w*|'
            r'syllogism\w*|demonstration\w*|categori\w*|praedicabil\w*|uirtut\w*|fortitudin\w*|temperanti\w*|prudenti\w*|'
            r'felicitat\w*|magistratu\w*|republica|principatu|tyrann\w*|oeconomi\w*|aristotel\w*|philosoph\w*|uacuo|'
            r'infinito|fato|fortuna|mixtione|generatione et corruptione|anima rationali|animae facultat\w*|'
            r'ebraea lingua|hebraea lingua|lingua\w*|historia\w*|poetic\w*',
}
FAC_RE = {k: re.compile(r'\b(' + v + r')\b') for k, v in FAC_KW.items()}
FAC_STRONG = {k: re.compile(r'\b(' + v + r')\b') for k, v in {
    'theol': r'theologic\w*|theologi\w*',
    'jur': r'iuridic\w*|iuris ciuilis|iuris canonici|iuris feudalis|pandect\w*',
    'med': r'medic\w*|practicina',
    'phil': r'ethic\w*|logic\w*|physic\w*|metaphysic\w*|dialectic\w*|politic\w*|mathemat\w*|rhetoric\w*|philosophic\w*'}.items()}
SUBJECT_END = re.compile(r'\b(quam|quas|quod|quae|de quibus|sub praesidio|praeside|respondente|publice|in academia|'
                         r'in illustri|in inclyta|in celeberrima|in florentissima|in alma|in inclita|in celeberrimo)\b')

FAC_NAMED = re.compile(r'\b(?:facultat\w*|ordin\w*|collegi\w*|senat\w*)\s+(?:\w+\s+){0,2}?(philosoph|theolog|iurid|medic)\w*'
                       r'|\b(philosoph|theolog|iurid|medic)\w*\s+(?:facultat|ordin|collegi|senat)\w*')
FAC_OF = {'philosoph': 'phil', 'theolog': 'theol', 'iurid': 'jur', 'medic': 'med'}

def faculty(ps):
    named = set()
    for r in ps:
        for m in FAC_NAMED.finditer(r['f']['txt'][:700]):
            named.add(FAC_OF[m.group(1) or m.group(2)])
    named = named.pop() if len(named) == 1 else ''
    cat = catalogue_faculty(ps)
    if cat and named and named != cat:
        FAC_OVERRIDES.append((ps[0]['ppn'], cat, named))
        return named, 'title'           # the title names another faculty: 'pro loco in facultate philosophica'
    if cat:
        return cat, 'catalogue'
    if named:
        return named, 'title'
    r = best_print(ps)
    return faculty_from_subject(r['f']['txt'])

FAC_OVERRIDES = []

def catalogue_faculty(ps):
    for r in ps:
        for g in r['genre']:
            m = re.match(r'Dissertation:(theol|jur|med|phil)', g)
            if m:
                return m.group(1)
    for r in ps:
        h = ntext(r['note502'])
        for k, pat in (('theol', r'\btheol'), ('jur', r'\bi?iur|\bjur|\bjuristische|\biuristische'),
                       ('med', r'\bmed'), ('phil', r'\bphil')):
            if re.search(pat, h):
                return k
    return ''

def faculty_from_subject(t):
    m = SUBJECT_END.search(t, 12)
    subj = t[:m.start()] if m else t[:220]
    strong = {k for k, rx in FAC_STRONG.items() if rx.search(subj)}
    if len(strong) == 1:
        return strong.pop(), 'title'
    hits = {k for k, rx in FAC_RE.items() if rx.search(subj)}
    if len(hits) == 1:
        return hits.pop(), 'title'
    if not hits:
        hits = {k for k, rx in FAC_RE.items() if rx.search(t[:400])}
        if len(hits) == 1:
            return hits.pop(), 'title'
    if not hits and re.search(r'\b(u i d|i u d|ictorum|icti|ictus|iurisconsult\w*|iureconsult\w*|iuris utriusque)\b', t[:700]):
        return 'jur', 'title'           # a doctor of both laws presiding, 'in acroasi ICtorum'
    return '', ''

# ------------------------------------------------------------------ roles
PR_MARK = re.compile(r'\b(praeside|praesidio|praesidente|praesidis|praeses|praes|praesidium|sub moderamine|moderamine|moderatore|moderante|'
                     r'sub umbone|sub tutela|sub tutamine|'
                     r'sub auspiciis|sub directione|directore|assidente|adsidente)\b')
RS_PREFIX = re.compile(r'\b(respondentis partes|partes respondentis|respondente|respondens|resp|defendente|defendens|responsurus|'
                       r'defensurus|a et r|a r(?! s\b))\b')
SUBIECTA = re.compile(r'\bsubiect(?:a|ae|as|um|us|i)\s+ab?\b')     # 'publico examini subiecta a Iosepho Bergmann'
# a doctorate or a chair after the name: 'Medicinae Doctor', 'I. U. D.', 'SS. Theol. D.', 'Prof. Publ.'
GRADUATE = re.compile(r'\b(doctor|doct|licentiatus|licentiat|lic|professor|prof|adiunctus|adiunct)\b'
                      r'|\b(i\s*u|u\s*i|theol|med|medic|iur)\s+d\b')
RS_PLURAL = re.compile(r'\b(respondentibus|respondentes|respondebunt|defendent|tuebuntur|defensuri|responsuri|edituri|conabuntur|'
                       r'studebunt)\b')
RS_PRESENT = re.compile(r'\b(defendit|defendunt|respondit|tuetur|tuentur|propugnat|suscipit|adfero|affero|offero|defendo)\b')
RS_VERB = re.compile(r'\b(respondebit|respondere|defendet|defendere|defendendam|defendendas|defendendum|defendendo|tuendo|tuebitur|tueri|conabitur|'
                     r'conabuntur|propugnabit|propugnando|sustinebit|suscepit|examinandas|examinandam|disputandas|disputandam|uentilandas|'
                     r'uentilandam|discutiendas|discutiendam|excutiendam|excutiendas|defendit|defendunt|respondit|tuetur|tuentur|'
                     r'propugnat|studebit|suscipiet|suscipit|adfero|affero|offero|defendo|subibit|tentabit|'
                     r'subiiciet|subiicit|subicit|subiciet|submittet|submittit|exponet|exponit|sistet|sistit|recensebit|'
                     r'edisseret|uindicabit|asseret|ostendet|demonstrabit|explicabit|uentilabit)\b')
DISPUTANT = re.compile(r'\b(disputabit|disputabunt)\b')    # the respondent after 'praeside ...', otherwise the one disputant
DEDICATOR = re.compile(r'\b(dedicat|dedicabat|dedicauit|dedicant|consecrat|consecrabat|consecrauit|inscribit|inscripsit)\b')
PROPOSER = re.compile(r'\b(proponit|proponet|proponunt|proposita|propositae|propositi|propositas|exhibet)\b')
BR_PRE = re.compile(r'\[\s*(Präs(?:es)?|Praes(?:es)?|Resp|Def)\.?\s*(?::\s*\]|\]\s*:)\s*((?:(?!\b(?:Resp|Präs|Praes|Def)\b)[^\[\];])+)')
BR_POST = re.compile(r'([^\[\].;]+?)\s*\[\s*(Präs(?:es)?|Praes(?:es)?|Resp)\.?\s*\](?!\s*:)')

def skeleton(w):
    return re.sub(r'(.)\1+', r'\1', re.sub(r'[aeiou]', '', w))

def positions(name, text):
    """Character offsets in normalised title text where this person's surname appears (Latin case endings tolerated)."""
    pref, fn = name_prefixes(name)
    if len(pref) < 3:
        return []
    toks = [(m.start(), mnorm(m.group(0)), m.group(0)) for m in re.finditer(r'\b\w+', text)]
    def fore_ok(t):
        c = fcanon(t)
        # 'Ioh.' for Johann, 'Chr.' for Christoph, 'Jac.' for Jacob: an abbreviated forename agrees in its first letters
        return c[:3] == fn[:3] or (len(t) <= 4 and len(c) >= 2 and fn.startswith(c[:2]))
    forename_before = lambda i: fn and any(fore_ok(t) for _, t, _ in toks[max(0, i - 3):i])
    out = []
    for i, (pos, w, _) in enumerate(toks):
        # 'Strvvii' reads as 'strwii' once 'vv' is taken for 'w' ('VVittebergensis'): try it as 'struuii' as well
        if not (w.startswith(pref) or ('w' in w and w.replace('w', 'uu').startswith(pref))):
            continue
        if len(pref) >= 5 or forename_before(i):
            out.append(pos)
    if out or ',' not in name or re.search(r'<|Heilige|Apostel|Prophet|Evangelist|Kirchenvater|Kaiser|König|Herzog|Kurfürst|Papst', name):
        return out          # no fallback for 'Paulus Apostel, Heiliger' and other names without a surname
    # Latin forms that the spelling-tolerant prefix misses: 'Godofredo Svevo' for Suevus (whose 'ue' the umlaut rule
    # folds), 'Johanne Hulsmanno' for Hülsemann (the same consonants)
    sur = surname(name)
    raw = LATIN_END.sub('', sur) if len(LATIN_END.sub('', sur)) >= 4 else sur
    sk = skeleton(LATIN_END.sub('', mnorm(sur)))
    for i, (pos, w, rw) in enumerate(toks):
        hit = (len(raw) >= 4 and rw.startswith(raw[:6])) or (len(sk) >= 4 and len(rw) >= 5 and skeleton(LATIN_END.sub('', w)) == sk)
        if hit and (len(raw) >= 5 or forename_before(i)):
            out.append(pos)
        elif len(sk) == 3 and len(rw) >= 5 and skeleton(LATIN_END.sub('', w)) == sk and forename_before(i):
            out.append(pos)         # 'Policarpo Lysero' for Leyser, with the forename to confirm it
    return out

def match_person(namestr, people):
    toks = [mnorm(t) for t in ntext(namestr).split()]
    hits = []
    for i, e in enumerate(people):
        pref, fn = name_prefixes(e['name'])
        if len(pref) < 3:
            continue
        if any(t.startswith(pref) for t in toks):
            fore = bool(fn) and any(fcanon(t)[:3] == fn[:3] for t in toks)
            if len(pref) >= 5 or not fn or fore:
                hits.append((i, pref, fore))
    if not hits:
        return None
    namesakes = [h for h in hits if h[1] == hits[0][1]]
    if len(namesakes) > 1:
        # two men of one surname ('[Praes.]: Jacob Welsen. [Resp.]: Israel Welsen'): the forename decides
        fore = [h[0] for h in namesakes if h[2]]
        return fore[0] if len(fore) == 1 else None
    return hits[0][0]

def bracket_roles(raw, people):
    """Role statements that cataloguers add in square brackets: '[Präs.:] N.N.', 'N.N. [Resp.]'."""
    out = {}
    for m in BR_PRE.finditer(raw):
        i = match_person(m.group(2), people)
        if i is not None:
            out[i] = 'praeses' if m.group(1).lower().startswith('pr') else 'respondent'
    for m in BR_POST.finditer(raw):
        i = match_person(m.group(1), people)
        if i is not None and i not in out:
            out[i] = 'praeses' if m.group(2).lower().startswith('pr') else 'respondent'
    for m in re.finditer(r'\bdef\.\s*([A-ZÄÖÜ][^\[\].;]+)', raw):
        i = match_person(m.group(1), people)
        if i is not None and i not in out:
            out[i] = 'respondent'
    return out

def title_votes(people, text):
    """Votes from the title-page formula: the name nearest after 'praeside', after or before 'respondente', 'defendere conabitur' etc."""
    occ = {i: positions(e['name'], text) for i, e in enumerate(people)}
    # two people of one surname ('Nicolai Reusneri' and 'Bartholomeo Reusnero'): a position counts for the one whose
    # forename stands before it, where either's does
    toks = [(m.start(), m.group(0)) for m in re.finditer(r'\b\w+', text)]
    def fore_ok(t, fn):
        c = fcanon(t)
        return c[:3] == fn[:3] or (len(t) <= 4 and len(c) >= 2 and fn.startswith(c[:2]))     # 'Io. Friderico'
    def fore_at(i, pos):
        fn = name_prefixes(people[i]['name'])[1]
        k = next((j for j, (p, _) in enumerate(toks) if p == pos), None)
        return bool(fn) and k is not None and any(fore_ok(t, fn) for _, t in toks[max(0, k - 3):k])
    shared = collections.Counter(p for ps in occ.values() for p in set(ps))
    for i in occ:
        keep = [p for p in occ[i] if shared[p] < 2 or fore_at(i, p) or not any(fore_at(j, p) for j in occ if j != i and p in occ[j])]
        occ[i] = keep
    votes = collections.defaultdict(set)
    # a name that a respondent formula governs ('respondente Martino Nordano') is not the praeses, and the praeses is
    # not looked for beyond the next respondent formula ('praeside Ioh. Andr. Danzio publice sistit Iacobus Velten').
    # 'A. R.' follows the name it belongs to, and 'de a. r. d.' is a citation of the Digest title
    rs_prefix = [m for m in RS_PREFIX.finditer(text) if m.group(0) not in ('a r', 'a et r')]
    rs_marks = sorted([m.start() for m in rs_prefix] + [m.start() for m in RS_PLURAL.finditer(text)]
                      + [m.start() for m in RS_VERB.finditer(text)])
    # a forename in the genitive that is also a man's surname ('sub praesidio Dn. M. Caspari Posneri ... exponit
    # Iohannes Iacobus Caspari'): the position belongs to the praeses's forename, not to the respondent Caspari
    for j in occ:
        fnj = name_prefixes(people[j]['name'])[1]
        for q in (occ[j] if fnj else []):
            k = next((x for x, (p, _) in enumerate(toks) if p == q), None)
            for p, t in (toks[max(0, k - 2):k] if k is not None else []):
                if fcanon(t)[:3] == fnj[:3]:
                    for i in occ:
                        if i != j and p in occ[i]:
                            occ[i] = [x for x in occ[i] if x != p]
    def first_after(pos, window):
        """The man named next after a formula; none where two of one surname share the place and no forename decides."""
        best = None
        for i, ps in occ.items():
            for p in ps:
                if 0 <= p - pos <= window and (best is None or p - pos < best[1]):
                    best = (i, p - pos)
        if best is None:
            return None
        at = pos + best[1]
        holders = [i for i, ps in occ.items() if at in ps]
        if len(holders) > 1:
            by_fore = [i for i in holders if fore_at(i, at)]
            return by_fore[0] if len(by_fore) == 1 else None
        return best[0]
    pr_before = lambda pos: any(m.start() < pos for m in PR_MARK.finditer(text))
    rs_after = lambda pos: any(m.start() > pos for m in rs_prefix)
    rs_governed = set()
    for m in rs_prefix:
        i = first_after(m.end(), 60)        # the man the formula names: 'respondente Martino Nordano'
        if i is not None:
            rs_governed.add(i)
    # 'a' or 'ab' with a man's forename and name, after another man presides, names the author and respondent ('...
    # adiuncto, a Luca de Linda, N. P. A. R.'); not 'D. O. M. A. sub praesidio Iohannis Scharffii'
    allowed = ('m', 'mag', 'dn', 'd', 'de', 'von', 'van', 'a', 'ab', 'io', 'ioh', 'joh')
    # not the man a praeses formula names ('praeside Davide Rungio defendet Thomas Wegelinus, a Davide Rungio')
    pr_named = {first_after(m.end(), 60) for m in PR_MARK.finditer(text)} - {None}
    for i, ps in occ.items():
        if i in pr_named:
            continue
        fni = name_prefixes(people[i]['name'])[1]
        for p in ps:
            mm = re.search(r'\b(a|ab)\s+((?:\w+\s+){1,3})$', text[max(0, p - 30):p])
            words = mm.group(2).split() if mm else []
            if fni and any(fore_ok(t, fni) for t in words) and pr_before(p) and not rs_after(p) \
               and all(fore_ok(t, fni) or t in allowed or mnorm(t)[:4] in FORENAME_PREF for t in words):
                rs_governed.add(i)
                votes[i] |= {'respondent', 'named-respondent'}
    # 'publico examini subiecta a Iosepho Bergmann' after 'sub praesidio ...' names the respondent; 'syzetesei subiecta
    # a M. Zacharia Sommero ... respondente Michaele Crowelio', with the respondent named after it, the praeses
    sub_praeses = []
    for m in SUBIECTA.finditer(text):
        i = first_after(m.end(), 80)
        if i is None:
            continue
        if rs_after(m.end()):
            sub_praeses.append(i)
        elif pr_before(m.start()):
            rs_governed.add(i)
            votes[i] |= {'respondent', 'named-respondent'}
    def stop_after(pos):
        nxt = next((s for s in rs_marks if s >= pos), None)
        return 130 if nxt is None else max(0, min(130, nxt - pos))
    def nearest(pos, window, after=True, exclude=()):
        best = None
        for i, ps in occ.items():
            if i in exclude:
                continue
            for p in ps:
                d = (p - pos) if after else (pos - p)
                if 0 <= d <= window and (best is None or d < best[1]):
                    best = (i, d)
        return best[0] if best else None
    for m in PR_MARK.finditer(text):
        w = m.group(0)
        sub_before = text[max(0, m.start() - 6):m.start()].strip().endswith('sub')
        following = text[m.end():m.end() + 8].split()[:1]
        preceding = text[max(0, m.start() - 8):m.start()].split()[-1:]
        if (preceding and preceding[0] in ('ipso', 'eodem', 'eiusdem')) or (following and following[0] in ('ipso', 'eodem')):
            continue        # 'quem ipso praeside', 'praeside eodem', 'sub eiusdem praesidio': the author named at the head presides
        if w == 'praeses' and following and following[0] in ('et', 'ac', 'atque'):
            i = nearest(m.start(), 90, after=False)       # 'M. Michael Christianus Tieroff, Praeses, et ...'
            if i is not None:
                votes[i].add('praeses')
                continue
        if w == 'praeses':
            # 'M. Iacobus Christophorus Roth praeses, Ioachimus Hildebrandus respondens Sulisburgo-Palatinus': both
            # words follow the names, so the praeses is the man before the word
            nxt = RS_PREFIX.search(text, m.end())
            if nxt and nxt.group(0) == 'respondens' and nxt.start() - m.end() < 90 and first_after(nxt.end(), 40) is None \
                    and first_after(m.end(), nxt.start() - m.end()) is not None:
                # not 'Respondens M. Simon Fridericus Frenzelius, Praeses Iohannes Deutschmann, et Respondens proponent'
                i = nearest(m.start(), 90, after=False, exclude=rs_governed)
                if i is not None:
                    votes[i].add('praeses')
                    continue
        after = nearest(m.end(), stop_after(m.end()), exclude=rs_governed)
        before = nearest(m.start(), 50, after=False, exclude=rs_governed)
        if w in ('praesidio', 'praesidis', 'praesidium') and not sub_before:
            # 'D. Ludovici Person praesidio', 'Dn. Ioannis Stromeri IC. P.P. et Facultatis Iuridicae Ordinarii
            # digniss. praesidio': the genitive, with the praeses's titles, before the noun
            before = nearest(m.start(), 90, after=False, exclude=rs_governed)
        if w == 'praesidente' and nearest(m.end(), 30) is not None:
            i = nearest(m.end(), 30)       # 'praesidente Leopoldo Hakelmanno'
        elif w in ('praesidio', 'praesidente', 'praesidis', 'praesidium') and not sub_before and before is not None:
            i = before            # 'Ludovico Person praesidente'
        elif after is None and before is not None and w != 'praesidio':
            i = before            # 'Hunnio praeside'
        else:
            i = after             # 'praeside Aegidio Hunnio', 'sub praesidio Ioannis Iessenii'
        if i is not None:
            votes[i].add('praeses')
    if not any('praeses' in v for v in votes.values()):
        for i in sub_praeses:
            if i not in rs_governed:
                votes[i].add('praeses')
                break
    pr = {i for i, v in votes.items() if 'praeses' in v}
    # 'publica ventilatione examinandam sistunt M. Georgius Ieremias Hoffmannus Altorff. Nor., Andreas Heinsius Plau.
    # Marchicus': where no formula names the praeses, a master named first after the verb, with a student after him
    # (his forename, and nothing else, between), presides, and the student responds. Not where a praeses formula stands
    # with the name left out ('Praeside ... tueri conabuntur M. Iohannes Huckenshafen & Nicolaus Dethlevus'), nor after
    # 'a respondentibus', nor where a respondent formula names another man
    if not pr and not any(m.group(0) != 'sub auspiciis' for m in PR_MARK.finditer(text)):
        triggers = [m for m in list(RS_VERB.finditer(text)) + list(RS_PLURAL.finditer(text)) + list(PROPOSER.finditer(text))
                    if m.group(0) not in ('respondentibus', 'respondentes')]
        for m in sorted(triggers, key=lambda m: m.start()):
            x = first_after(m.end(), 60)
            if x is None or x in rs_governed:
                continue
            px = min(p for p in occ[x] if p >= m.end())
            lead = text[m.end():px].split()
            if len(lead) > 6 or not any(t in ('m', 'mag', 'magister') for t in lead):
                continue
            nxt = [(p, j) for j, ps in occ.items() if j != x for p in ps if 0 < p - px <= 90]
            if not nxt:
                continue
            py, y_ = min(nxt)
            gap = text[px:py].split()[1:]
            fny = name_prefixes(people[y_]['name'])[1]
            if len(gap) > 8 or not fny or not any(fore_ok(t, fny) for t in gap[-3:]) \
               or any(t in ('m', 'mag', 'magister', 'd', 'dn', 'dno', 'domino', 'patrono', 'praeses', 'praeside', 'resp',
                            'respondens', 'respondente', 'auctor', 'autor') for t in gap):
                continue
            if any(r.start() > py and not (r.group(0) == 'respondens' and r.start() - py <= 60) for r in rs_prefix):
                continue
            votes[x].add('praeses')
            votes[y_] |= {'respondent', 'named-respondent'}
            pr.add(x)
            break
    for m in RS_PREFIX.finditer(text):
        following = text[m.end():m.end() + 10].split()[:1]
        i = nearest(m.end(), 80, exclude=pr)
        if m.group(0) == 'respondens' and (i is None or (following and following[0] in ('ad', 'die', 'anno', 'horis', 'd', 'in', 'a', 'mense', 'loco'))):
            i = nearest(m.start(), 90, after=False, exclude=pr)      # 'Christophorus Schaper, LL. Stud., Respondens'
        if i is not None:
            votes[i].add('respondent')
            votes[i].add('named-respondent')
    for m in RS_PLURAL.finditer(text):
        for i, ps in occ.items():
            if i not in pr and any(0 <= p - m.end() <= 450 for p in ps):
                votes[i].add('respondent')
                votes[i].add('plural-respondent')
    for m in RS_VERB.finditer(text):
        i = nearest(m.end(), 60, exclude=pr)
        if i is None:
            i = nearest(m.start(), 110, after=False, exclude=pr)
        if i is not None:
            votes[i].add('respondent')
            votes[i].add('present-respondent' if RS_PRESENT.fullmatch(m.group(0)) else 'future-respondent')
    for m in PROPOSER.finditer(text):
        i = nearest(m.end(), 60, exclude=pr)
        if i is None:
            i = nearest(m.start(), 110, after=False, exclude=pr)
        if i is not None:
            votes[i].add('proposer')
    for m in DISPUTANT.finditer(text):
        i = nearest(m.end(), 60, exclude=pr)
        if i is not None:
            votes[i].add('disputant')
    for m in DEDICATOR.finditer(text):
        i = nearest(m.end(), 60, exclude=pr)       # '... dedicabat M. Elias Fridericus Volckenant'
        if i is None:
            i = nearest(m.start(), 40, after=False, exclude=pr)
        if i is not None:
            votes[i].add('dedicator')
    return votes

EXCLUDE_CODES = {'prt', 'pbl', 'dst', 'bsl'}

def explicit_role(codes, roles):
    c = set(codes.split(','))
    if 'aut' in c:
        c.discard('oth')            # one library's 'author' outweighs another's unspecific 'other person'
        if 'dte' in c and not c & {'pra', 'rsp'}:
            # an author also entered as dedicatee: a father and son of one name under one GND record, as a rule
            c.discard('dte')
            roles = re.sub(r'widm\w*', '', roles, flags=re.I)
    if 'pra' in c or re.search(r'pr(ä|ae|æ)s', roles, re.I):
        return 'praeses'
    if 'rsp' in c or re.search(r'resp', roles, re.I):
        return 'respondent'
    if 'dte' in c or re.search(r'widm', roles, re.I):
        return 'dedicatee'
    if c & {'edt', 'adp', 'cmm', 'trl'} or re.search(r'bearb|hrsg|komment', roles, re.I):
        return 'editor'
    if c & {'hnr'} or re.search(r'gefeiert|erwähnt|verstorb', roles, re.I):
        return 'honoured or mentioned'
    if c & {'ctb', 'oth', 'wst', 'wat', 'cns'} or re.search(r'beitr|sonstige|mitwirk|zusatz|ergänz', roles, re.I):
        return 'contributor'
    return None   # 'aut' without a stated function

def merge_persons(ps):
    people = collections.OrderedDict()
    for r in sorted(ps, key=lambda r: (not r['vd'], -len(r['persons']))):
        for p in r['persons']:
            if set(p['codes'].split(',')) & EXCLUDE_CODES and not re.search(r'aut|pra|rsp', p['codes']):
                continue
            if re.search(r'verlag|druck', p['roles'], re.I) and not re.search(r'aut|pra|rsp', p['codes']):
                continue
            g = p['gnd'] if gnd_ok(p['gnd']) else ''
            key = 'g' + g if g else 'n' + ntext(p['name'])
            e = people.get(key)
            if not e:
                e = people[key] = {'key': key, 'name': p['name'], 'dates': p['dates'], 'gnd': g, 'tags': set(), 'codes': set(), 'roles': set(),
                                   'src': set()}
            e['src'].add(r['ppn'])
            e['tags'].add(p['tag'])
            e['codes'].update(x for x in p['codes'].split(',') if x)
            e['roles'].update(x for x in p['roles'].split(',') if x)
            if not e['dates'] and p['dates']:
                e['dates'] = p['dates']
    # merge duplicate entries for one person (one record with a GND link, another without; two GND records; variant
    # name forms). Entries listed separately within one record are two people unless the names are nearly identical
    # ('Loß, Christoph von' and 'Loss, Christophorus <Sen.>' are son and father).
    vals = list(people.values())
    def nk(e):
        fore = ntext(e['name'].split(',', 1)[1]).split() if ',' in e['name'] else []
        return name_prefixes(e['name'])[0], fcanon(fore[0])[:3] if fore else ''    # 'Hessus, David' / 'Heß, David'
    QUAL = re.compile(r'<?\b(sen|jun|senior|iunior|junior)\b\.?>?|der (ältere|jüngere)', re.I)
    kind = lambda x: 'aut' if (x['codes'] & {'aut', 'pra', 'rsp'} or not x['codes']) else 'other'
    def score(e, m):
        same = ntext(e['name']) == ntext(m['name'])
        if e['src'] & m['src']:
            if e['gnd'] and m['gnd'] and e['gnd'] != m['gnd']:
                return 0            # the cataloguer distinguished two namesakes
            if not same and (QUAL.search(e['name']) or QUAL.search(m['name'])
                             or not same_name(pkey({'gnd': '', 'name': e['name']}), pkey({'gnd': '', 'name': m['name']}))):
                return 0
        if e['gnd'] and m['gnd'] and e['gnd'] != m['gnd']:
            pa, pb = name_prefixes(e['name']), name_prefixes(m['name'])
            ka, kb = pkey({'gnd': '', 'name': e['name']}), pkey({'gnd': '', 'name': m['name']})
            close = ka[2] and ka[2] == kb[2] and difflib.SequenceMatcher(None, ka[1], kb[1]).ratio() >= 0.75
            if not (same or close or (len(pa[0]) >= 5 and pa[0] == pb[0] and len(pa[1]) >= 3 and pa[1] == pb[1])):
                return 0            # 'Conrad, Martin' / 'Konrad, Martin', 'Stieglitz, Georg' / 'Stiglicius, Georg'
            base = 3
        else:
            a, b = nk(e), nk(m)
            if not ((len(a[0]) >= 3 and a[0] == b[0] and (not a[1] or not b[1] or a[1].startswith(b[1]) or b[1].startswith(a[1])))
                    or same_name(pkey({'gnd': '', 'name': e['name']}), pkey({'gnd': '', 'name': m['name']}))):
                return 0            # also 'Eberstorfer, Andreas' / 'Ebersdorfer, Andreas'
            base = 2
        return base + (kind(e) == kind(m)) + same
    merged = []
    for e in vals:
        tgt, best = None, 0
        for m in merged:
            sc = score(e, m)
            if sc > best:
                tgt, best = m, sc
        if tgt:
            if not tgt['gnd'] and e['gnd']:
                tgt['gnd'], tgt['key'], tgt['name'], tgt['dates'] = e['gnd'], e['key'], e['name'], e['dates'] or tgt['dates']
            elif not tgt['dates'] and not tgt['gnd']:
                tgt['dates'] = e['dates']       # never another GND record's dates (a namesake's) on this identity
            tgt['tags'] |= e['tags']; tgt['codes'] |= e['codes']; tgt['roles'] |= e['roles']; tgt['src'] |= e['src']
        else:
            merged.append(e)
    return merged

def assign_roles(people, raw, raws=()):
    for e in people:
        e['role'] = explicit_role(','.join(sorted(e['codes'])), ','.join(sorted(e['roles'])))
        e['basis'] = 'catalogue' if e['role'] else ''
    open_ = lambda e: e['role'] in (None, 'contributor')
    # 1. cataloguers' bracketed role statements ('[Präs.:] N.N.', 'N.N. [Resp.]')
    for i, role in bracket_roles(raw, people).items():
        if open_(people[i]):
            people[i]['role'], people[i]['basis'] = role, 'catalogue'
    # 2. the title-page formula: 'praeside N.', 'respondente M.', 'defendet M.'
    text = ntext(re.sub(r'\[[^\]]*\]', ' ', raw))
    votes = title_votes(people, text)
    has_pr = any(e['role'] == 'praeses' for e in people)
    named = {i for i, v in votes.items() if 'named-respondent' in v}
    cat_rs = any(e['role'] == 'respondent' and e['basis'] == 'catalogue' for e in people)
    if not has_pr and named and not any('praeses' in v for v in votes.values()):
        # 'theses ... proponit N., respondente M.': the proposer presides
        for i, v in sorted(votes.items()):
            if 'proposer' in v and i not in named and open_(people[i]) and 'praeses' not in v:
                people[i]['role'], people[i]['basis'] = 'praeses', 'title'
                has_pr = True
                break
    pr_voted = any('praeses' in v for v in votes.values())
    pro_loco = re.search(r'\bpro loco\b', text)
    for i, v in sorted(votes.items()):
        e = people[i]
        v = v - {'named-respondent', 'plural-respondent', 'present-respondent', 'future-respondent', 'dedicator', 'disputant'}
        if not open_(e):
            continue
        if v == {'praeses'} and not has_pr:
            e['role'], e['basis'] = 'praeses', 'title'
            has_pr = True
        elif 'respondent' in v and 'praeses' not in v:
            graduate = any(GRADUATE.search(text[p:p + 70]) for p in positions(e['name'], text))
            if (pro_loco or graduate) and not pr_voted and not has_pr and i not in named and 'plural-respondent' not in votes[i] \
                    and (named or len(votes) == 1):
                # 'pro loco in eodem rite obtinendo publice defendet Io. Fridericus Cotta ... respondente Matth.
                # Friderico Degmaiero': the man who disputes for his place in the faculty presides; so does a doctor
                # or master who submits his own dissertation ('examini submittit Ernestus Antonius Nicolai Medicinae
                # Doctor')
                e['role'], e['basis'] = 'praeses', 'title'
                has_pr = True
                continue
            if cat_rs and not votes[i] & {'named-respondent', 'plural-respondent', 'future-respondent'}:
                continue
            if named and i not in named and 'plural-respondent' not in votes[i]:
                continue        # 'quam Georgius Keithus propugnat': a verb alone, where another is named respondent
            e['role'], e['basis'] = 'respondent', 'title'
            e['named'] = i in named          # 'respondente N.', 'A. et R. N.'
    # 'quem ipso praeside', 'sub eiusdem praesidio': the author named at the head of the record presides
    if not has_pr and re.search(r'\b(ipso|eodem|eiusdem)\s+praesid\w*|\bpraesid\w*\s+(ipso|eodem)\b', text):
        for e in people:
            if '100' in e['tags'] and open_(e):
                e['role'], e['basis'] = 'praeses', 'title'
                has_pr = True
                break
    # 3. bracketed statements in the edition's other records ('[Praes.:] Johann Arn. Friderici. [Resp.:] J. W. Eichhorn')
    for other in raws[1:]:
        br = bracket_roles(other, people)
        if sum(1 for role in br.values() if role == 'praeses') > 1:
            continue
        has_rs = any(e['role'] == 'respondent' for e in people)
        for i, role in br.items():
            if people[i]['role'] is None and not (role == 'praeses' and has_pr) and not (role == 'respondent' and has_rs):
                people[i]['role'], people[i]['basis'] = role, 'catalogue'
                has_pr = has_pr or role == 'praeses'
    # 4. weaker title-page evidence
    for i, v in sorted(votes.items()):
        e = people[i]
        if open_(e) and v - {'named-respondent', 'plural-respondent', 'present-respondent', 'future-respondent', 'dedicator', 'disputant'} == {'proposer'}:
            if not has_pr:
                e['role'], e['basis'] = 'praeses', 'title'
                has_pr = True
            elif named and i not in named:
                # 'Moderatore N. ... proponit M. Martinus Conradus, Respondente Alberto Wichgrevio':
                # the proposer is neither praeses nor respondent
                e['role'], e['basis'] = 'contributor', 'title'
            elif e['role'] is None or (e['role'] == 'contributor' and not any(p['role'] == 'respondent' for p in people)):
                e['role'], e['basis'] = 'respondent', 'title'
    # 'Praeside Salomone Alberto ... disputabit M. Michael Henig': with a praeses named, the disputant responds
    if any(e['role'] == 'praeses' for e in people) and not any(e['role'] == 'respondent' for e in people):
        for i, v in sorted(votes.items()):
            e = people[i]
            if 'disputant' in v and open_(e) and 'praeses' not in v:
                e['role'], e['basis'] = 'respondent', 'title'
    # a student who dedicates the theses, where no respondent is otherwise named, is the respondent
    if not any(e['role'] == 'respondent' for e in people):
        for i, v in sorted(votes.items()):
            e = people[i]
            if 'dedicator' in v and open_(e) and 'praeses' not in v:
                e['role'], e['basis'] = 'respondent', 'title'
                break
    # 5. cataloguing convention for authors without a stated function:
    #    main entry = praeses, further author entries = respondents; but once the respondent is
    #    established from the record or the title page, further unexplained author entries are
    #    treated as other contributors (authors of appended verses, opponents)
    has_rs = any(e['role'] == 'respondent' for e in people)
    for e in sorted(people, key=lambda e: '100' not in e['tags']):
        if e['role'] is not None:
            continue
        if not has_pr:
            e['role'], e['basis'] = 'praeses', 'entry'
            has_pr = True
        elif has_rs:
            e['role'], e['basis'] = 'contributor', 'entry'
        else:
            e['role'], e['basis'] = 'respondent', 'entry'
    return people

# ------------------------------------------------------------------ build editions
LINK_HOSTS = [
    ('mdz-nbn-resolving.de', 'Bayerische Staatsbibliothek'), ('bsb', 'Bayerische Staatsbibliothek'),
    ('resolver.staatsbibliothek-berlin.de', 'Staatsbibliothek zu Berlin'), ('25673', 'ULB Sachsen-Anhalt, Halle'),
    ('gbv:3:', 'ULB Sachsen-Anhalt, Halle'), ('uni-halle', 'ULB Sachsen-Anhalt, Halle'), ('diglib.hab.de', 'Herzog August Bibliothek'),
    ('gbv:23', 'Herzog August Bibliothek'), ('onb.ac.at', 'Österreichische Nationalbibliothek'), ('thulb', 'ThULB Jena'),
    ('gbv:27', 'ThULB Jena'), ('db-thueringen', 'ThULB Jena'), ('slub-dresden', 'SLUB Dresden'), ('bsz:14', 'SLUB Dresden'),
    ('uni-heidelberg', 'UB Heidelberg'), ('11588', 'UB Heidelberg'), ('uni-freiburg', 'UB Freiburg'), ('e-rara', 'e-rara'),
    ('gbv:7', 'SUB Göttingen'), ('sub.uni-goettingen', 'SUB Göttingen'), ('proquest', None), ('gso.gbv', None),
]
def link_holder(url, note):
    for k, v in LINK_HOSTS:
        if k in url or k in note:
            return v
    m = re.search(r'Exemplar (?:der|des) ([^,;]+?)(?: mit| Signatur|,|;)', note)
    return m.group(1).strip() if m else 'Digital copy'

def clean_url(u):
    u = u.strip()
    if u.startswith('http://dx.doi.org/'):
        u = 'https://doi.org/' + u[len('http://dx.doi.org/'):]
    return u

MOTTO = re.compile(r'^\W*(?:(?:syn the[oō]|s[yi]n the[oō]|(?:[a-z]\s?\.\s?){2,6}|agath[eē]i? tych[eē]i?|agathē tychē|deo duce|deo iuuante|'
                   r'deo uolente|christo duce|duce christo|trino uno aspirante|auspice deo(?: opt\.? max\.?)?|deo\.? opt\.? max\.?(?: aux\.?)?|in nomine (?:iesu|domini|sanctae et indiuiduae trinitatis)|'
                   r'iesu iuua|iesus|jesus|emanuel|immanuel|feliciter)[\s.;,:!|]*)+', re.I)
ROMAN_NUM = re.compile(r'^(?=[MDCLXVI])M*(C[MD]|D?C{0,3})(X[CL]|L?X{0,3})(I[XV]|V?I{0,4})$')

def smart_case(s):
    out = []
    for w in s.split(' '):
        core = re.sub(r'[^\w]', '', w)
        mixed = re.match(r'^[A-ZÄÖÜÆŒ]{2,}[a-zäöüæœß]+$', core)
        if ROMAN_NUM.match(core) or len(core) <= 1 or (not core.isupper() and not mixed):
            out.append(w)
        else:
            i = next((k for k, ch in enumerate(w) if ch.isalpha()), 0)
            out.append(w[:i + 1] + w[i + 1:].lower())
    return ' '.join(out)

FORMULA = re.compile(r'\b(?:quam|quas|de quibus|de qua|ad quas|ad quam|ad qu[oa]rum|ad cu[ij]us|cu[ij]us|sub praesidio|sub praesidio|'
                     r'praeside|praesidente|respondente|defendente|publice|publicè|in (?:illustri|inclyta|inclita|celeberrima|celeberrimo|'
                     r'florentissima|florentißima|alma|academia)|eas|auspice|permissu|ex decreto|consensu|autore|authore|proposit[ae]|'
                     r'deo (?:opt|optimo|iuuante|iuvante|volente|uolente|duce|fauente|favente|adiuuante|adjuvante))\b', re.I)

def short_title(r):
    if r['ansetz']:
        s = r['ansetz'][0]
    else:
        s = r['title']
        s = re.sub(r'(\w)[-=⸗]\s*\|\|\s*(\w)', r'\1\2', s)          # re-join words broken across lines
        s = re.sub(r'(\w)\|\|(\w)', r'\1\2', s)
        s = re.sub(r'\s*\|\|\s*', ' ', s).replace(' ¶ ', ' : ')
        s = re.sub(r'\[Sp\.\s*\d+:?\]\s*', '', s)
        s = re.sub(r'#\[([^\]]+)\]', r'\1', s)
        s = s.replace('...', '…')
        s = MOTTO.sub('', s).strip()
        norm_s = s.replace('V', 'U').replace('v', 'u')
        m = FORMULA.search(norm_s, 20)
        if m:
            s = s[:m.start()]
        s = smart_case(s)
    s = re.sub(r'\s+', ' ', s).strip(' .,:;/…')
    if len(s) > 150:
        s = s[:150].rsplit(' ', 1)[0].rstrip(',;:') + ' …'
    return s[:1].upper() + s[1:]

def printer_of(ps):
    for r in sorted(ps, key=lambda r: not r['vd']):
        for p in r['pub']:
            if p[0].startswith('264') and len(p) > 2 and p[2] and not re.search(r'ermittelbar|s\.n\.', p[2]):
                return p[2]
        for p in r['pub']:
            if len(p) > 2 and p[2] and not re.search(r'ermittelbar|s\.n\.', p[2]):
                return p[2]
    return ''

def vd_sort(v):
    """VD16 before VD17 before VD18; within VD16 the lettered series, then ZV; then by number."""
    m = re.match(r'VD(1[678]) (.*)$', v)
    series, rest = (int(m.group(1)), m.group(2)) if m else (99, v)
    m16 = re.match(r'(ZV )?([A-Z]*) ?(\d+)', rest) if series == 16 else None
    if m16:
        return (series, bool(m16.group(1)), m16.group(2), int(m16.group(3)), rest)
    return (series, False, '', 0, rest)

def vd_base(v):
    """VD18 numbers one edition's issues and variant states: 'VD18 11150629-003' is a state of 'VD18 11150629'."""
    return re.sub(r'-\d{3}$', '', v) if v.startswith('VD18 ') else v

def vd_id(v):
    """Identifier used in the site's addresses: 'VD16 ZV 12845' -> 'ZV-12845',
    'VD17 23:620654X' -> 'VD17-23-620654X', 'VD18 10014152' -> 'VD18-10014152'."""
    if v.startswith('VD16 '):
        return v[5:].replace(' ', '-')
    return re.sub(r'[\s:]+', '-', v.strip())

editions, review_rows = [], []
for root, members in clusters.items():
    decision, why = decisions[root]
    ps = [RECS[m] for m in members if RECS[m]['type'] == 'P']
    os_ = [RECS[m] for m in members if RECS[m]['type'] == 'O']
    if decision != 'yes':
        if ps:
            r = best_print(ps)
            review_rows.append([decision, why, r['ppn'], ';'.join(sorted({v for x in ps for v in x['vd']})), r['year'], r['q'],
                                r['title'][:200], r['resp'][:80], '; '.join(p['name'] + '[' + p['codes'] + ']' for p in r['persons'])[:160]])
        continue
    r = best_print(ps)
    text = ' '.join(x['f']['txt'] for x in ps)
    people = assign_roles(merge_persons(ps), r['title'] + ' ' + r['resp'],
                          [x['title'] + ' ' + x['resp'] for x in sorted(ps, key=lambda x: x is not r)])
    uni, uni_basis = university(ps)
    fac, fac_basis = faculty(ps)
    vd = sorted({v for x in ps + os_ for v in x['vd']}, key=vd_sort)
    vd_ppn = {}
    for x in sorted(ps, key=lambda x: x['ppn']) + sorted(os_, key=lambda x: x['ppn']):
        for v in x['vd']:
            vd_ppn.setdefault(v, x['ppn'])     # the catalogue record that carries the number
    links, seen = [], set()
    for x in ps + os_:
        for l in x['links']:
            u = clean_url(l['url'])
            if not u or u in seen or 'proquest' in u or 'gso.gbv.de' in u:
                continue
            seen.add(u)
            h = link_holder(u, l['note'])
            if h:
                links.append({'u': u, 'h': h})
    ys = collections.Counter(year(x) for x in ps if year(x))
    y = ys.most_common(1)[0][0]
    held = collections.Counter(h for h in (note_year(x) for x in ps) if h and 1 <= y - h <= 4)
    if not held:
        held = collections.Counter(h for h in (title_year(x['title'] + ' ' + x['resp'], y) for x in ps) if h and 1 <= y - h <= 4)
    extent = next((x['extent'] for x in sorted(ps, key=lambda x: not x['vd']) if x['extent']), '')
    ed = {
        'id': vd_id(vd[0]) if vd else 'K' + r['ppn'],
        'vp': vd_ppn,
        # editions, for counting: a VD16 edition may carry several numbers (one per author), a VD18 edition's issues
        # carry the edition's number with a suffix
        'ek': {vd_base(min(vd, key=vd_sort))} if vd else {'K' + r['ppn']},
        'vd': vd,
        'ppn': [x['ppn'] for x in sorted(ps, key=lambda x: (not x['vd'], x['ppn']))],
        'u': uni, 'ub': uni_basis,
        'y': y,
        'fac': fac, 'fb': fac_basis,
        't': r['title'], 'c': r['resp'], 'st': short_title(r),
        'pr': printer_of(ps), 'x': extent,
        'why': why,
        'h': held.most_common(1)[0][0] if held else None,
        'rp': min(x['printed'] for x in ps) if all(x.get('printed') for x in ps) else None,
        'ny': {note_year(x) for x in ps if note_year(x)},       # years given by the dissertation notes
        'p': [{'k': e['key'], 'n': e['name'], 'd': e['dates'], 'g': e['gnd'], 'r': e['role'], 'b': e['basis'], 'o': len(editions),
               'nr': e.get('named', False)} for e in people],
        'l': links[:6],
    }
    editions.append(ed)

def life(dates):
    m = re.match(r'^(v?\d{2,4})?-(v?\d{2,4})?$', dates or '')
    if not m:
        return None, None
    yr = lambda g: (-int(g[1:]) if g.startswith('v') else int(g)) if g else None
    return yr(m.group(1)), yr(m.group(2))

def fits_life(dates, y, role):
    born, died = life(dates)
    min_age = 18 if role == 'praeses' else 11
    max_age = 50 if role == 'respondent' else 999        # a respondent of over fifty is a namesake, as a rule
    return (born is None or y - max_age <= born <= y - min_age) and (died is None or died >= y - 1)

# unify people across editions: a name-only entry takes the GND identity of the one GND person with the same name
def fore_tokens(name):
    if ',' not in name:
        return []
    return [fcanon(t) for t in ntext(name.split(',', 1)[1]).split()
            if len(t) > 2 and t not in ('von', 'der', 'den', 'iunior', 'senior')]

def fores_agree(a, b):
    """'Chuno, Johann Jacob Julius' is not 'Khun, Johann Caspar': second forenames, where both have one, agree."""
    return len(a) < 2 or len(b) < 2 or a[1][:3] == b[1][:3]

gnd_by_name = collections.defaultdict(set)
gnd_by_pref = collections.defaultdict(set)
gnd_name = {}
for e in editions:
    for p in e['p']:
        if p['g']:
            gnd_by_name[ntext(p['n'])].add(p['k'])
            gnd_by_pref[name_prefixes(p['n'])].add(p['k'])
            gnd_name[p['k']] = (p['n'], p['d'], p['g'])
unified = 0
for e in editions:
    for p in e['p']:
        if p['g']:
            continue
        cands = {k for k in gnd_by_name.get(ntext(p['n'])) or set() if fits_life(gnd_name[k][1], e['y'], p['r'])}
        if len(cands) != 1:
            pf = name_prefixes(p['n'])
            cands = gnd_by_pref.get(pf, set()) if len(pf[0]) >= 4 and len(pf[1]) >= 3 else set()
            fa = fore_tokens(p['n'])
            cands = {k for k in cands if fits_life(gnd_name[k][1], e['y'], p['r']) and fores_agree(fa, fore_tokens(gnd_name[k][0]))}
        if len(cands) == 1:
            k = next(iter(cands))
            p['k'] = k
            p['n'], p['d'], p['g'] = gnd_name[k]
            unified += 1
    # the same person twice in one edition after unification
    seen = {}
    keep = []
    for p in e['p']:
        if p['k'] in seen:
            q = seen[p['k']]
            order = ['praeses', 'respondent', 'dedicatee', 'contributor', 'editor', 'honoured or mentioned']
            if order.index(p['r']) < order.index(q['r']):
                q['r'], q['b'] = p['r'], p['b']
            continue
        seen[p['k']] = p
        keep.append(p)
    e['p'] = keep
print('name-only entries unified with GND persons', unified)

# career consistency: someone who already presides (on catalogue or title evidence) is not a respondent
# on weaker evidence in a later year; swap with the weakly inferred praeses of that edition
first_presiding = {}
for e in editions:
    for p in e['p']:
        if p['r'] == 'praeses' and p['b'] in ('catalogue', 'title'):
            first_presiding[p['k']] = min(first_presiding.get(p['k'], 9999), e['y'])
swapped = 0
for e in editions:
    for p in e['p']:
        if p['r'] == 'respondent' and p['b'] in ('entry', 'title') and e['y'] > first_presiding.get(p['k'], 9999):
            others = [q for q in e['p'] if q['r'] == 'praeses' and q is not p]
            promotion = sum(1 for q in e['p'] if q['r'] == 'respondent') >= 3 or re.search(r'\bpro (licentia|gradu)\b|\binaugural', ntext(e['t'] + ' ' + e['c']))
            if p.get('nr') or (not others and p['b'] != 'entry' and 'inaugural' in ntext(e['t'] + ' ' + e['c'])):
                continue        # 'respondente Adamo Friderico Glafeyo': the title page names him respondent
            if not promotion and all(q['b'] in ('entry', 'title') for q in others) and not any(first_presiding.get(q['k'], 9999) <= e['y'] for q in others):
                for q in others:
                    q['r'], q['b'] = 'respondent', 'career'
                p['r'], p['b'] = 'praeses', 'career'
                swapped += 1
                break
print('roles corrected from career evidence', swapped)

# plausibility against GND life dates
dropped_records, dropped_links, demoted = [], 0, 0
kept = []
for e in editions:
    y = e['y']
    reject = None
    for p in e['p']:
        born, died = life(p['d'])
        if y in e['ny'] and p['r'] == 'praeses' and died and died < y - 1 and not (born and born > y):
            # the catalogue's note confirms the year: the GND link names a namesake ('Roth, Heinrich, 1620-1668'
            # for the Heinrich Roth who presided at Wittenberg in 1709)
            p['k'] = 'n' + ntext(p['n']); p['g'] = ''; p['d'] = ''
            dropped_links += 1
            continue
        if p['r'] == 'praeses' and born and born > y:
            reject = 'praeses born after the date given (misdated record)'
        if p['r'] == 'praeses' and died and died < y - 1:
            reject = 'praeses already dead (reprint or posthumous edition)'
    if reject:
        dropped_records.append((e['id'], y, reject, e['st'][:70]))
        continue
    promotion = re.search(r'\bpro (licentia|gradu)\b|\binaugural|\bdoctora', ntext(e['t'] + ' ' + e['c']))
    for p in e['p']:
        born, died = life(p['d'])
        young = born and ((p['r'] == 'respondent' and born > y - 11) or (p['r'] == 'praeses' and born > y - 18))
        # a respondent of over fifty (over sixty for a doctorate) is a namesake of the man the GND link names
        old = born and p['r'] == 'respondent' and p['b'] in ('catalogue', 'title', 'printed') and born < y - (60 if promotion else 50)
        dead = died and died < y - 1 and p['r'] in ('praeses', 'respondent')
        if young or dead or old:
            if p['r'] == 'respondent' and dead and p['b'] in ('entry', 'career'):
                p['r'], p['b'] = 'honoured or mentioned', 'catalogue'
                demoted += 1
            else:
                # the catalogue's GND link points to a namesake; keep the name without it
                p['k'] = 'n' + ntext(p['n']); p['g'] = ''; p['d'] = ''
                dropped_links += 1
    kept.append(e)
editions = kept
print('records dropped on life-date evidence', len(dropped_records))
for x in dropped_records: print('   ', x)
print('GND links dropped as namesakes', dropped_links, '; dead persons demoted from respondent', demoted)

def psig(p):
    """A participant by name, whether or not his record carries a GND link ('Strauch, Carl Gustav' in two records)."""
    a, b = name_prefixes(p['n'])
    return (a, b[:3])

def resolve_roles(head, others):
    """Where the records of one disputation disagree on who presided, the stronger evidence decides: the catalogue's
    statement of the roles, then the title-page formula, then the order of the catalogue's entries."""
    rank = ['catalogue', 'title', 'printed', 'career', 'entry', '']
    best = {}
    for e in [head] + others:
        for p in e['p']:
            if p['r'] in ('praeses', 'respondent'):
                b = rank.index(p['b']) if p['b'] in rank else len(rank)
                if psig(p) not in best or b < best[psig(p)][0]:
                    best[psig(p)] = (b, p['r'], p['b'])
    for p in head['p']:
        if psig(p) in best and p['r'] in ('praeses', 'respondent'):
            p['r'], p['b'] = best[psig(p)][1], best[psig(p)][2]

# one disputation printed in several editions or issues (distinct VD16 numbers, same year, title and participants)
def ed_key(e):
    parts = tuple(sorted(psig(p) for p in e['p'] if p['r'] in ('praeses', 'respondent')))
    return (e['y'], ntext(e['st'])[:60], parts) if parts else None
groups = collections.defaultdict(list)
for e in editions:
    k = ed_key(e)
    if k:
        groups[k].append(e)
def parts_differ(a, b):
    """Two parts of one numbered series ('dissertatio 1', 'dissertatio 2'), whatever else they share."""
    oa, ob = ordinals(a['t']), ordinals(b['t'])
    return any(oa.get(k) and ob.get(k) and not (oa[k] & ob[k]) for k in ORD_KEYS)
merged_away = set()
clusters = []
for k, grp in groups.items():
    if len(grp) < 2:
        continue
    grp.sort(key=lambda e: (not e['vd'], -len(e['p']), -len(e['t'])))
    by_part = []
    for e in grp:
        c = next((c for c in by_part if not any(parts_differ(x, e) for x in c)), None)
        if c is None:
            by_part.append([e])
        else:
            c.append(e)
    clusters += [c for c in by_part if len(c) > 1]
for grp in clusters:
    head = grp[0]
    for e in grp[1:]:
        head['vd'] = sorted(set(head['vd']) | set(e['vd']), key=vd_sort)
        head['vp'] = {**e['vp'], **head['vp']}
        head['rp'] = min(head['rp'], e['rp']) if head['rp'] and e['rp'] else None    # an original edition is known
        head['ppn'] += [x for x in e['ppn'] if x not in head['ppn']]
        have = {l['u'] for l in head['l']}
        head['l'] += [l for l in e['l'] if l['u'] not in have]
        keys = {p['k'] for p in head['p']}
        head['p'] += [p for p in e['p'] if p['k'] not in keys]
        if e['pr'] and head['pr'] and e['pr'] != head['pr'] and e['pr'] not in head['pr']:
            head['pr'] += ' / ' + e['pr']
        head['ek'] |= e['ek']
        merged_away.add(id(e))
    resolve_roles(head, grp[1:])
editions = [e for e in editions if id(e) not in merged_away]
# promotion disputations with many respondents, whose editions name them a little differently ('Langenvoit',
# 'Langvoit'): same year, title and praeses, and nearly the same respondents
groups = collections.defaultdict(list)
for e in editions:
    rs = {p['k'] for p in e['p'] if p['r'] == 'respondent'}
    if len(rs) >= 3:
        groups[(e['y'], ntext(e['st'])[:60], tuple(sorted(p['k'] for p in e['p'] if p['r'] == 'praeses')))].append((e, rs))
for grp in groups.values():
    if len(grp) < 2:
        continue
    grp.sort(key=lambda x: (not x[0]['vd'], -len(x[0]['p'])))
    head, hrs = grp[0]
    for e, rs in grp[1:]:
        if id(e) in merged_away or len(hrs & rs) / len(hrs | rs) < 0.8:
            continue
        head['vd'] = sorted(set(head['vd']) | set(e['vd']), key=vd_sort)
        head['vp'] = {**e['vp'], **head['vp']}
        head['rp'] = min(head['rp'], e['rp']) if head['rp'] and e['rp'] else None
        head['ppn'] += [x for x in e['ppn'] if x not in head['ppn']]
        have = {l['u'] for l in head['l']}
        head['l'] += [l for l in e['l'] if l['u'] not in have]
        keys = {p['k'] for p in head['p']}
        for p in e['p']:
            if p['k'] not in keys:
                head['p'].append(p)
            else:
                q = next(q for q in head['p'] if q['k'] == p['k'])
                if p['r'] == 'respondent' and q['r'] != 'respondent':
                    q['r'], q['b'] = p['r'], p['b']
        head['ek'] |= e['ek']
        merged_away.add(id(e))
editions = [e for e in editions if id(e) not in merged_away]
print('editions merged into multi-edition disputations', len(merged_away))

# the same disputation catalogued twice under titles too different for the clustering above ('De baptismo' /
# 'Theses de baptismo contra Danielem Tossanum'): same year, praeses and respondent, and the subject words of the
# shorter title all found in the longer. Several disputations of one respondent under one praeses in a year are
# common in the law collegia, so the titles must agree and their ordinal numbers must not differ.
GENERIC = set('''theses thesium thesibus disputatio disputationis disputationes disputationum themata theoremata positiones
    propositiones assertiones assertio conclusiones quaestiones quaestio axiomata aphorismi problema exercitatio sequentes
    quas quam quae quibus eius eorum earum eiusque earumque item atque deque sive seu contra aduersus iuxta secundum
    praeside respondente publice collegio academia disputandas disputandum propositae
    dissertatio dissertationem dissertatione dissertationis inauguralis inauguralem inaugurali iuridica iuridicam iuridico
    theologica theologicam medica medicam philosophica philosophicam historica historicam politica politicam academica
    academicam solennis solemnis publica publicam exercitationem disquisitio disquisitionem'''.split())
def subject_words(t):
    return {w for w in ntext(t).split() if len(w) > 3 and w not in GENERIC and not re.fullmatch(r'[iuxlc]+|\d+', w)}
groups = collections.defaultdict(list)
for e in editions:
    pr = tuple(sorted(p['k'] for p in e['p'] if p['r'] == 'praeses'))
    rs = tuple(sorted(p['k'] for p in e['p'] if p['r'] == 'respondent'))
    if pr and rs:
        # the same two men, whichever way round one record reads their roles, and with or without a GND link
        groups[(e['y'], tuple(sorted(psig(p) for p in e['p'] if p['r'] in ('praeses', 'respondent'))))].append(e)
dup_away = set()
for grp in groups.values():
    if len(grp) < 2:
        continue
    grp.sort(key=lambda e: (not e['vd'], -len(e['p']), -len(e['t'])))
    for i, a in enumerate(grp):
        if id(a) in dup_away:
            continue
        for b in grp[i + 1:]:
            if id(b) in dup_away:
                continue
            oa, ob = ordinals(a['t']), ordinals(b['t'])
            if any(oa.get(k) and ob.get(k) and not (oa[k] & ob[k]) for k in ORD_KEYS):
                continue
            wa, wb = subject_words(a['st']), subject_words(b['st'])
            small = min(wa, wb, key=len)
            if not small:
                continue
            cont = len(wa & wb) / len(small)
            if a['vd'] and b['vd']:
                ok = len(small) >= 3 and cont >= 0.9
            else:
                ok = cont == 1 or (len(small) >= 2 and cont >= 0.75)
            if not ok:
                continue
            a['vd'] = sorted(set(a['vd']) | set(b['vd']), key=vd_sort)
            a['vp'] = {**b['vp'], **a['vp']}
            a['rp'] = min(a['rp'], b['rp']) if a['rp'] and b['rp'] else None
            a['ppn'] += [x for x in b['ppn'] if x not in a['ppn']]
            have = {l['u'] for l in a['l']}
            a['l'] += [l for l in b['l'] if l['u'] not in have]
            keys = {p['k'] for p in a['p']}
            a['p'] += [p for p in b['p'] if p['k'] not in keys]
            if not a['fac'] and b['fac']:
                a['fac'], a['fb'] = b['fac'], b['fb']
            if b['vd']:
                a['ek'] |= b['ek']
            resolve_roles(a, [b])
            dup_away.add(id(b))
editions = [e for e in editions if id(e) not in dup_away]
print('the same disputation catalogued under different titles, merged', len(dup_away))

# records of one disputation that the passes above leave apart:
#  - records that share a VD number (an edition and its issues or variants: 'VD18 11474106' and 'VD18 11474106-003'),
#    with the same men and the same subject, whatever the length of the title;
#  - the same praeses and respondent in the same year, with the same subject words, where both records carry VD
#    numbers and the titles are short ('De Haemorrhagiis', 'Dissertatio Inauguralis Medica, De Haemorrhagiis');
#  - the same praeses and respondent one to three years apart, where the catalogues date the print differently
#    ('De temperamento' 1659 and 1661), with titles all but identical;
#  - the same praeses in the same year, one record without the respondent, with titles all but identical.
# Ordinal numbers that differ ('Disp. quarta', 'Disp. quinta') keep records apart in every case.
def absorb(a, b):
    a['vd'] = sorted(set(a['vd']) | set(b['vd']), key=vd_sort)
    a['vp'] = {**b['vp'], **a['vp']}
    a['rp'] = min(a['rp'], b['rp']) if a['rp'] and b['rp'] else None
    a['ppn'] += [x for x in b['ppn'] if x not in a['ppn']]
    have = {l['u'] for l in a['l']}
    a['l'] += [l for l in b['l'] if l['u'] not in have]
    sigs = {psig(p) for p in a['p']}
    for p in b['p']:
        if psig(p) in sigs:
            continue
        # the praeses or respondent the other record spells differently ('Mencke'/'Mencken', 'Loss'/'Lossius'): one man
        twin = next((q for q in a['p'] if p['r'] in ('praeses', 'respondent') and q['r'] == p['r'] and akin_name(q['n'], p['n'])), None)
        if twin:
            if not twin['g'] and p['g']:
                twin['k'], twin['n'], twin['g'], twin['d'] = p['k'], p['n'], p['g'], p['d']
            continue
        a['p'].append(p)
    if not a['fac'] and b['fac']:
        a['fac'], a['fb'] = b['fac'], b['fb']
    a['ek'] |= b['ek']
    resolve_roles(a, [b])
def word_akin(x, y):
    """One word in two spellings or cases: 'tumoribus'/'tvmoribvs', 'artuum'/'artvvm', 'phthisi'/'phtisi', 'casus'/'casum',
    and 'summae' run together with the word before it ('quisummae')."""
    if x[:5] == y[:5]:
        return True
    n = min(len(x), len(y))
    if n >= 5 and ((x[:n - 1] == y[:n - 1] and abs(len(x) - len(y)) <= 2) or x in y or y in x):
        return True
    return n >= 4 and difflib.SequenceMatcher(None, x, y).ratio() >= 0.85     # 'atra'/'astra'
def subject_match(a, b, strict):
    # word stems, so that the cases of a title page ('Logomachiam caute tractandam') and of a catalogue's heading
    # ('Logomachia caute tractanda') agree; 'vv' read as 'w' in ntext is 'uu' in a Latin word ('Artvvm')
    def ordered(t):
        out, seen = [], set()
        sw = subject_words(t)
        for w in ntext(t).split():
            if w in sw:
                w = w.replace('w', 'uu')
                if w[:5] not in seen:          # one word for each stem: 'evangelica' and 'evangel.' count once
                    seen.add(w[:5])
                    out.append(w)
        return out
    la, lb = ordered(a['st']), ordered(b['st'])
    if not la and not lb:
        # 'De spe' and 'Disputatio Iuridica De Spe': nothing but short words once the generic ones are set aside
        rest = lambda t: [w for w in ntext(t).split() if w not in GENERIC]
        return bool(rest(a['st'])) and rest(a['st']) == rest(b['st'])
    small, large = sorted((la, lb), key=len)
    if not small:
        return False
    cont = sum(1 for w in small if any(word_akin(w, v) for v in large)) / len(small)
    if strict:
        stem = lambda ws: {w[:5] if len(w) > 5 else w for w in ws}
        return cont == 1 and difflib.SequenceMatcher(None, ' '.join(sorted(stem(la))), ' '.join(sorted(stem(lb)))).ratio() >= 0.85
    if cont == 1 or (len(small) > 4 and cont >= 0.75):
        return True
    # in a title of four words or fewer, a word may be missing only where the others agree letter for letter: 'Ecloga
    # Evangelica in Festo Johannis' and 'Ecologa Evangelica Fest. Trinitatis' are two disputations of one series
    exact = sum(1 for w in small if any(w[:5] == v[:5] for v in large)) / len(small)
    return len(small) >= 3 and exact >= 0.75
def ordinals_differ(a, b):
    oa, ob = ordinals(a['t']), ordinals(b['t'])
    return any(oa.get(k) and ob.get(k) and not (oa[k] & ob[k]) for k in ORD_KEYS)
participants = lambda e: {psig(p) for p in e['p'] if p['r'] in ('praeses', 'respondent')}
roles_of = lambda e, r: {psig(p) for p in e['p'] if p['r'] == r}
def compatible(a, b):
    """The same men, or one record lacking a man the other names; not two different praesides or respondents."""
    pa, pb = participants(a), participants(b)
    if pa and pb and (pa <= pb or pb <= pa):
        return True
    return not any(roles_of(a, r) and roles_of(b, r) and not roles_of(a, r) & roles_of(b, r) for r in ('praeses', 'respondent'))
def akin_name(x, y):
    """Two spellings of one surname: 'Hartleb'/'Hartleben', 'Eckard'/'Eckhart', 'Lotz'/'Lots'; not 'Eberlin'/'Weber' or
    'Schultes'/'Schaller'."""
    x, y = ntext(surname(x)), ntext(surname(y))
    return bool(x) and bool(y) and (x[:4] == y[:4] or (x[:1] == y[:1] and difflib.SequenceMatcher(None, x, y).ratio() >= 0.75))
def akin_men(a, b):
    """Records of one VD number may spell a man differently ('Hartleb'/'Hartleben', 'Kintsch, Georg Christoph'/'Kintsch,
    Johann Georg Christoph'): no role held by different men in the two."""
    for r in ('praeses', 'respondent'):
        na = [p['n'] for p in a['p'] if p['r'] == r]
        nb = [p['n'] for p in b['p'] if p['r'] == r]
        if na and nb and not any(akin_name(x, y) for x in na for y in nb):
            return False
    return True
# one praeses and one respondent, as each record of a single disputation names them (not the respondents of a series
# gathered under one praeses)
one_each = lambda e: len(roles_of(e, 'praeses')) == 1 and len(roles_of(e, 'respondent')) == 1
vd_root = lambda v: re.sub(r'-\d{3}$', '', v)
# a series that one praeses and respondent began and continued ('Collationem ... instituent' in 1709, '...
# continuabunt' in 1711) is two disputations, however alike the titles
SERIES = re.compile(r'\b(instituent|instituet|instituit|instituunt|continuabunt|continuabit|continuat|continuant|continuatio|'
                    r'continuationem|continuatione|absoluent|absoluet|concludent|concludet|prosequentur|prosequetur|perget|pergent)\b')
series = lambda e: {m.group(1)[:7] for m in SERIES.finditer(ntext(e['t']))}
rep_away = set()
def try_merge(a, b, strict):
    if id(a) in rep_away or id(b) in rep_away or a is b or ordinals_differ(a, b) or not subject_match(a, b, strict):
        return
    if series(a) != series(b):
        return
    if a['u'] != b['u']:
        return
    if ntext(a['t']).startswith('non ') != ntext(b['t']).startswith('non '):
        return          # 'Sufficit' and 'Non sufficit' (1698): two disputations, each answering the other
    head, tail = sorted((a, b), key=lambda e: (not e['vd'], -len(e['p']), -len(e['t'])))
    if abs(a['y'] - b['y']) > 3:
        head, tail = sorted((a, b), key=lambda e: e['y'])      # a later edition of the same theses: the first print's year
    absorb(head, tail)
    rep_away.add(id(tail))
by_root = collections.defaultdict(list)
for e in editions:
    for v in e['vd']:
        by_root[vd_root(v)].append(e)
for grp in by_root.values():
    grp = list({id(e): e for e in grp}.values())
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            if compatible(a, b) or akin_men(a, b):
                # an edition and its issues; an edition reissued under the same VD number years later only with
                # the title all but identical
                try_merge(a, b, strict=abs(a['y'] - b['y']) > 3)
by_men = collections.defaultdict(list)
for e in editions:
    if roles_of(e, 'praeses') and roles_of(e, 'respondent') and id(e) not in rep_away:
        by_men[tuple(sorted(participants(e)))].append(e)
for grp in by_men.values():
    grp.sort(key=lambda e: e['y'])
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            if b['y'] - a['y'] > 3:
                break
            try_merge(a, b, strict=b['y'] != a['y'])
by_praeses = collections.defaultdict(list)
for e in editions:
    if roles_of(e, 'praeses') and id(e) not in rep_away:
        by_praeses[(e['y'], tuple(sorted(roles_of(e, 'praeses'))))].append(e)
for grp in by_praeses.values():
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            if bool(roles_of(a, 'respondent')) != bool(roles_of(b, 'respondent')):
                try_merge(a, b, strict=True)
            elif one_each(a) and one_each(b) and participants(a) != participants(b) and akin_men(a, b):
                try_merge(a, b, strict=False)       # the respondent spelled two ways: 'Reineck'/'Reineccius', 'Lotz'/'Lots'
editions = [e for e in editions if id(e) not in rep_away]
print('repeated records of one disputation, merged', len(rep_away))


# final pass: one entry per person within a disputation
ROLE_RANK = ['praeses', 'respondent', 'dedicatee', 'contributor', 'editor', 'honoured or mentioned']
BASIS_RANK = ['catalogue', 'title', 'printed', 'career', 'entry', '']
def same_person(a, b):
    if a['g'] and b['g'] and a['g'] == b['g']:
        return True
    if ntext(a['n']) == ntext(b['n']):
        return True
    pa, pb = name_prefixes(a['n']), name_prefixes(b['n'])
    fa, fb = sorted(fore_tokens(a['n'])), sorted(fore_tokens(b['n']))
    if len(pa[0]) >= 4 and pa[0] == pb[0] and len(fa) >= 2 and fa == fb:
        return True       # 'Bücher, Christian Friedrich' and 'Bücher, Friedrich Christian'
    if a['g'] and b['g']:
        return len(pa[0]) >= 5 and pa[0] == pb[0] and len(pa[1]) >= 3 and pa[1] == pb[1]
    return len(pa[0]) >= 3 and pa[0] == pb[0] and pa[1] and pa[1] == pb[1]
def permuted(a, b):
    pa, pb = name_prefixes(a['n']), name_prefixes(b['n'])
    fa, fb = sorted(fore_tokens(a['n'])), sorted(fore_tokens(b['n']))
    return len(pa[0]) >= 4 and pa[0] == pb[0] and len(fa) >= 2 and fa == fb and fore_tokens(a['n']) != fore_tokens(b['n'])
deduped = 0
for e in editions:
    out = []
    for p in e['p']:
        # entries from one catalogue edition were already reconciled when it was built; this pass joins those
        # brought together by the merging of editions or issues
        q = next((q for q in out if (q.get('o') != p.get('o') or q['k'] == p['k'] or permuted(p, q)) and same_person(p, q)), None)
        if not q:
            out.append(p); continue
        deduped += 1
        stronger = (BASIS_RANK.index(p['b']), ROLE_RANK.index(p['r'])) < (BASIS_RANK.index(q['b']), ROLE_RANK.index(q['r']))
        if stronger:
            q['r'], q['b'] = p['r'], p['b']
        if (not q['g'] and p['g']) or (p['g'] and q['g'] and stronger):
            q['k'], q['n'], q['g'], q['d'] = p['k'], p['n'], p['g'], p['d']
    e['p'] = out
print('duplicate person entries merged within disputations', deduped)

# Latin and German forms of one man brought together by the merging ('Schumann, Ernst Christian' and 'Schumann,
# Ernestus Christianus'), in the same role: one entry. Brothers ('Johann Christoph' and 'Johann Friedrich') stay apart.
for e in editions:
    out = []
    for p in e['p']:
        if p['r'] in ('praeses', 'respondent'):
            q = next((q for q in out if q['r'] == p['r'] and psig(q) == psig(p) and psig(p)[0] and psig(p)[1]
                      and fores_agree(fore_tokens(q['n']), fore_tokens(p['n']))), None)
            if q:
                if not q['g'] and p['g']:
                    q['k'], q['n'], q['g'], q['d'] = p['k'], p['n'], p['g'], p['d']
                deduped += 1
                continue
        out.append(p)
    e['p'] = out

# career evidence after the merging: a man recorded as respondent who presides over other disputations in these
# years, against a recorded praeses who presides over none until years later, was the praeses ('fundamenta sacrae
# coenae ... vindicata a Christophoro Heinrico Loebero'); not where the catalogue states the roles or the title page
# names the respondent, nor at a doctorate, where a former praeses may respond
presided = collections.defaultdict(list)
for e in editions:
    for p in e['p']:
        if p['r'] == 'praeses':
            presided[p['k']].append((e['y'], id(e)))
swapped_late = 0
for e in editions:
    P = [p for p in e['p'] if p['r'] == 'praeses']
    R = [p for p in e['p'] if p['r'] == 'respondent']
    if len(P) != 1 or len(R) != 1:
        continue
    p, q = P[0], R[0]
    if 'catalogue' in (p['b'], q['b']) or q.get('nr') or re.search(r'\bpro (licentia|gradu)\b|\binaugural|\bdoctora', ntext(e['t'] + ' ' + e['c'])):
        continue
    y = e['y']
    qy = [yy for yy, i in presided[q['k']] if i != id(e)]
    py = [yy for yy, i in presided[p['k']] if i != id(e)]
    if sum(1 for yy in qy if abs(yy - y) <= 10) >= 2 and any(yy < y for yy in qy) and not any(yy < y + 4 for yy in py):
        p['r'], p['b'], q['r'], q['b'] = 'respondent', 'career', 'praeses', 'career'
        swapped_late += 1
print('roles corrected from career evidence after merging', swapped_late)

# after the merging, a GND link whose dates do not fit the role the man now has belongs to a namesake
unlinked = 0
for e in editions:
    y = e['y']
    promotion = re.search(r'\bpro (licentia|gradu)\b|\binaugural|\bdoctora', ntext(e['t'] + ' ' + e['c']))
    for p in e['p']:
        if not p['g'] or p['r'] not in ('praeses', 'respondent'):
            continue
        born, died = life(p['d'])
        if (died and died < y - 1) or (born and p['r'] == 'praeses' and born > y - 18) or \
           (born and p['r'] == 'respondent' and (born > y - 11 or born < y - (60 if promotion else 50))):
            p['k'] = 'n' + ntext(p['n']); p['g'] = ''; p['d'] = ''
            unlinked += 1
print('GND links of namesakes dropped after merging', unlinked)

# respondents named on the title page but not recorded in the catalogue record (functions defined above)
added = upgraded = linked = 0
tp_examples = []
gnd_people = collections.defaultdict(list)
for e in editions:
    for p in e['p']:
        if p['g']:
            gnd_people[name_prefixes(p['n'])].append(p)
def tp_add(e, nm):
    """Record a respondent printed on the title page: an existing entry for him if there is one, otherwise a new one."""
    global added, upgraded, linked
    pref = name_prefixes(nm)
    tk = pkey({'gnd': '', 'name': nm})
    def tp_match(p):
        if p['r'] == 'praeses':
            return False
        if p['r'] in ('dedicatee', 'editor') and not (pref[1] and name_prefixes(p['n'])[1][:3] == pref[1][:3]):
            return False                # a dedicatee sharing the surname is often the respondent's father
        return name_prefixes(p['n'])[0] == pref[0] or same_name(tk, pkey({'gnd': '', 'name': p['n']}))
    hit = next((p for p in e['p'] if tp_match(p)), None)
    if hit:
        if hit['r'] != 'respondent':
            hit['r'], hit['b'] = 'respondent', 'title'
            upgraded += 1
        return
    cands = [q for q in gnd_people.get(pref, []) if (life(q['d'])[0] or 0) <= e['y'] - 11 and (life(q['d'])[1] or 9999) >= e['y']]
    if len(pref[0]) >= 4 and pref[1] and len({q['g'] for q in cands}) == 1:
        q = cands[0]
        e['p'].append({'k': q['k'], 'n': q['n'], 'd': q['d'], 'g': q['g'], 'r': 'respondent', 'b': 'printed'})
        linked += 1
    else:
        e['p'].append({'k': 't' + ntext(nm), 'n': nm, 'd': '', 'g': '', 'r': 'respondent', 'b': 'printed'})
    added += 1
    tp_examples.append((e['id'], nm))

for e in editions:
    found = tp_respondents(e['t'] + ' ; ' + e['c'], [p['n'] for p in e['p'] if p['r'] == 'praeses'], with_marks=True)
    strong = [nm for nm, mark in found if mark not in TP_WEAK]
    have = [p for p in e['p'] if p['r'] == 'respondent']
    if not have:
        # the respondents named with 'respondente', 'defendet' etc.; failing those, the one named with 'proponit'
        for nm in (strong or [nm for nm, mark in found][:1]):
            tp_add(e, nm)
    elif len(strong) > len(have):
        # 'Respondebunt ... Streitpergerus ... Mirus ... Avenarius': the catalogue records only some of them
        missing = [nm for nm in strong if not any(same_name(pkey({'gnd': '', 'name': nm}), pkey({'gnd': '', 'name': p['n']}))
                                                  or name_prefixes(nm)[0] == name_prefixes(p['n'])[0] for p in e['p'])]
        for nm in missing[:len(strong) - len(have)]:
            tp_add(e, nm)
print('respondents added from the title page', added, '(of which linked to GND persons', linked, '); contributors recognised as respondents', upgraded)

# faculty not stated in the catalogue and not evident from the title: the faculty in which the praeses
# held his other disputations within six years, where the catalogue states it for at least three and they agree
fac_seen = collections.defaultdict(list)
for e in editions:
    if e['fac'] and e['fb'] == 'catalogue':
        for p in e['p']:
            if p['r'] == 'praeses':
                fac_seen[p['k']].append((e['y'], e['fac']))
from_praeses = 0
for e in editions:
    pr = [p for p in e['p'] if p['r'] == 'praeses']
    if e['fac'] or len(pr) != 1:
        continue
    c = collections.Counter(f for y, f in fac_seen.get(pr[0]['k'], []) if abs(y - e['y']) <= 6)
    if c:
        f, n = c.most_common(1)[0]
        if n >= 3 and n >= 0.85 * sum(c.values()):
            e['fac'], e['fb'] = f, 'praeses'
            from_praeses += 1
print('faculty inferred from the praeses', from_praeses, '; faculty named in the title against the catalogue', len(FAC_OVERRIDES))

# final check of GND links against life dates (entries merged above may have brought a namesake's link back)
SOURCE_TEXT = re.compile(r'\b(ex|e)\s+(tomo\s+\w+|compendio|libro|libris|locis|commentariis|commentario|scriptis|epitome|operibus|methodo|'
                         r'dialectica|physica|ethica|institutionibus|doctrina)\b|\b(collect\w*|desumpt\w*|deprompt\w*|excerpt\w*|repetit\w*)\s+ex\b')
also_named = 0
for e in editions:
    text = ntext(re.sub(r'\[[^\]]*\]', ' ', e['t']))
    for p in e['p']:
        born, died = life(p['d'])
        y = e['y']
        young = born is not None and ((p['r'] == 'respondent' and born > y - 11) or (p['r'] == 'praeses' and born > y - 18))
        dead = died is not None and died < y - 1 and p['r'] in ('praeses', 'respondent')
        if young or dead:
            p['k'] = 'n' + ntext(p['n']); p['g'] = ''; p['d'] = ''
        elif p['r'] == 'contributor':
            # Ramus or Aristotle as 'contributor', Heerbrand as author of the compendium the theses are drawn from,
            # the apostle whose epistle is analysed, Samuel Huber as the target of 'Theses Huberianismo oppositae'
            pos_ = positions(p['n'], text)
            source = any(SOURCE_TEXT.search(text[max(0, pos - 90):pos]) for pos in pos_)
            stem = name_prefixes(p['n'])[0]
            opponent = any(re.match(r'\w*' , text[pos:]) and len(re.match(r'\w*', text[pos:]).group(0)) >= len(stem) + 5
                           and re.search(r'ian|ism|ist', re.match(r'\w*', text[pos:]).group(0)[len(stem):]) for pos in pos_) \
                or any(re.search(r'\b(contra|aduersus|aduersum)\s+(\w+\s+){0,2}$', text[max(0, pos - 40):pos]) for pos in pos_)
            saint = bool(re.search(r'Heilige|Apostel|Prophet|Evangelist|Kirchenvater', p['n']))
            if (died is not None and died < y - 1) or source or opponent or saint:
                p['r'] = 'honoured or mentioned'
                also_named += 1
print('contributors reclassified as also named (dead, or author of the source text)', also_named)

# roles corrected by hand from the title page (pipeline/corrections.tsv): for the edition that contains the PPN, each
# 'Surname=role' sets that man's role; a surname (or 'Surname, Forename') is matched to the start of the recorded name.
# 'Surname=role@GND' also links the man to the GND record the title page shows him to be, where the catalogue linked a
# namesake; a link whose dates do not fit the corrected role is dropped
corr_path = HERE / 'corrections.tsv'
CORRECTIONS = []
if corr_path.exists():
    with open(corr_path, encoding='utf-8') as fh:
        CORRECTIONS = [row for row in csv.reader(fh, delimiter='\t') if row and not row[0].startswith('#') and row[0] != 'ppn']
def apply_corrections(first):
    """Applied once, and again after the records the corrections make alike have been joined, so that the joining does
    not undo them; entries dropped the first time are not looked for the second."""
    corrected, unmatched = 0, []
    by_ppn = {x: e for e in editions for x in e['ppn']}
    gnd_dates = {p['g']: p['d'] for e in editions for p in e['p'] if p['g']}
    gnd_names = {p['g']: p['n'] for e in editions for p in e['p'] if p['g']}
    for row in CORRECTIONS:
        e = by_ppn.get(row[0].strip())
        if not e:
            unmatched.append(row[0]); continue
        for part in row[1].split(';'):
            if '=' not in part:
                continue
            who, role = (x.strip() for x in part.split('=', 1))
            role, _, gnd = (x.strip() for x in role.partition('@'))
            if role == 'drop' and not first:
                continue
            hits = [p for p in e['p'] if ntext(p['n']).startswith(ntext(who))]
            if gnd and not first:
                hits = hits or [p for p in e['p'] if p['g'] == gnd]
            if len(hits) != 1 or role not in ('praeses', 'respondent', 'dedicatee', 'contributor', 'editor', 'honoured or mentioned', 'drop') \
                    or (gnd and gnd not in gnd_dates):
                unmatched.append(row[0] + ' ' + who); continue
            p = hits[0]
            if role == 'drop':
                e['p'].remove(p)          # the same man as another entry of the record, under a second name or GND record
                corrected += 1
                continue
            p['r'], p['b'] = role, 'title'
            if gnd:
                p['k'], p['g'], p['d'], p['n'] = 'g' + gnd, gnd, gnd_dates[gnd], gnd_names[gnd]
            born, died = life(p['d'])
            y = e['y']
            if p['g'] and role in ('praeses', 'respondent') and ((died and died < y - 1) or (born and role == 'praeses' and born > y - 18)
                                                                or (born and role == 'respondent' and not y - 60 <= born <= y - 11)):
                p['k'], p['g'], p['d'] = 'n' + ntext(p['n']), '', ''
            corrected += 1
    return corrected, unmatched
corrected, unmatched = apply_corrections(True)
print('roles corrected by hand', corrected, '; not applied', unmatched)
# a second look for repeated records, now that the hand corrections have set the men of some records right: the same
# praeses and respondent in the same year, with the same subject
rep_away = set()
by_root = collections.defaultdict(list)
for e in editions:
    for v in e['vd']:
        by_root[vd_root(v)].append(e)
for grp in by_root.values():
    grp = list({id(e): e for e in grp}.values())
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            if compatible(a, b) or akin_men(a, b):
                try_merge(a, b, strict=abs(a['y'] - b['y']) > 3)
by_men = collections.defaultdict(list)
for e in editions:
    if roles_of(e, 'praeses') and roles_of(e, 'respondent') and id(e) not in rep_away:
        by_men[(e['y'], tuple(sorted(participants(e))))].append(e)
for grp in by_men.values():
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            try_merge(a, b, strict=False)
by_praeses = collections.defaultdict(list)
for e in editions:
    if roles_of(e, 'praeses') and roles_of(e, 'respondent') and id(e) not in rep_away:
        by_praeses[(e['y'], tuple(sorted(roles_of(e, 'praeses'))))].append(e)
for grp in by_praeses.values():
    for i, a in enumerate(grp):
        for b in grp[i + 1:]:
            if one_each(a) and one_each(b) and participants(a) != participants(b) and akin_men(a, b):
                try_merge(a, b, strict=False)
editions = [e for e in editions if id(e) not in rep_away]
print('repeated records joined after the hand corrections', len(rep_away))
again = apply_corrections(False)
if again[1]:
    print('hand corrections not found again after joining', again[1])

# identifiers for VD17 and VD18 editions: the lowest number, a VD18 issue under its edition's base number unless
# another disputation shares that number (the parts of a numbered series)
base_users = collections.Counter(b for e in editions for b in {vd_base(v) for v in e['vd']})
for e in editions:
    if e['id'].startswith(('VD17-', 'VD18-')):
        first = min(e['vd'], key=vd_sort)
        e['id'] = vd_id(vd_base(first) if base_users[vd_base(first)] == 1 else first)

# stable ordering and unique ids
editions.sort(key=lambda e: (e['y'], e['u'], e['st'].lower()))
seen_ids = collections.Counter()
for e in editions:
    seen_ids[e['id']] += 1
    if seen_ids[e['id']] > 1:
        e['id'] += '-' + str(seen_ids[e['id']])

print('editions included', len(editions))
print('by university', collections.Counter(e['u'] for e in editions))
print('with VD numbers', sum(1 for e in editions if e['vd']))
print('faculty', collections.Counter((e['fac'], e['fb']) for e in editions))
rc = collections.Counter()
for e in editions:
    for p in e['p']:
        rc[(p['r'], p['b'])] += 1
print('roles', rc.most_common())
print('no praeses', sum(1 for e in editions if not any(p['r'] == 'praeses' for p in e['p'])),
      'no respondent', sum(1 for e in editions if not any(p['r'] == 'respondent' for p in e['p'])))

with open(HERE / 'review.tsv', 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, delimiter='\t')
    w.writerow(['decision', 'reason', 'ppn', 'vd_numbers', 'year', 'place', 'title', 'resp', 'persons'])
    w.writerows(sorted(review_rows))

# ------------------------------------------------------------------ export for the site
MONTHS = [('ianuar', 1), ('februar', 2), ('mart', 3), ('april', 4), ('mai', 5), ('iun', 6), ('iul', 7), ('august', 8),
          ('septemb', 9), ('octob', 10), ('nouemb', 11), ('decemb', 12)]
ROMAN = {'i': 1, 'ii': 2, 'iii': 3, 'iiii': 4, 'iu': 4, 'u': 5, 'ui': 6, 'uii': 7, 'uiii': 8, 'ix': 9, 'x': 10, 'xi': 11, 'xii': 12,
         'xiii': 13, 'xiiii': 14, 'xiu': 14, 'xu': 15, 'xui': 16, 'xuii': 17, 'xuiii': 18, 'xix': 19, 'xx': 20, 'xxi': 21,
         'xxii': 22, 'xxiii': 23, 'xxiiii': 24, 'xxiu': 24, 'xxu': 25, 'xxui': 26, 'xxuii': 27, 'xxuiii': 28, 'xxix': 29,
         'xxx': 30, 'xxxi': 31}
DAY_MONTH = re.compile(r'\b(?:ad|die|diem|ad diem)\s+(\d{1,2}|[iuxl]{1,6})\s+(?:mensis\s+)?(ianuar\w*|februar\w*|mart\w*|april\w*|'
                       r'mai\w*|iun\w*|iul\w*|august\w*|septemb\w*|octob\w*|nouemb\w*|decemb\w*)')
def announced_date(title):
    t = ntext(title)
    m = DAY_MONTH.search(t)
    if not m:
        return None
    d = m.group(1)
    day = int(d) if d.isdigit() else ROMAN.get(d)
    mon = next((n for k, n in MONTHS if m.group(2).startswith(k)), None)
    if day and mon and 1 <= day <= 31:
        return [mon, day]
    return None

def display_title(t):
    t = t.replace(' ¶ ', ' : ')                                        # subfield boundaries of the catalogue title
    t = re.sub(r'#\[([aouAOU])e\]', lambda m: m.group(1) + 'ͤ', t)   # o with superscript e
    t = re.sub(r'#\[([^\]]+)\]', r'\1', t)
    return t

ROLE = {'praeses': 'P', 'respondent': 'R', 'dedicatee': 'D', 'contributor': 'C', 'editor': 'E', 'honoured or mentioned': 'H'}
BASIS = {'catalogue': 'c', 'title': 't', 'entry': 'e', 'career': 'k', 'printed': 'n'}
out = []
for e in editions:
    rec = {
        'id': e['id'], 'v': e['vd'], 'vk': [e['vp'].get(v, '') for v in e['vd']], 'k': e['ppn'], 'u': e['u'], 'y': e['y'],
        'f': e['fac'], 'fb': e['fb'][:1] if e['fb'] else '',
        't': display_title(e['t']), 'c': display_title(e['c']), 's': display_title(e['st']),
        'pr': e['pr'], 'x': e['x'],
        'p': [[p['k'], p['n'], p['d'], p['g'], ROLE[p['r']], BASIS.get(p['b'], '')] for p in e['p']],
        'l': [[l['u'], l['h']] for l in e['l'][:8]],
    }
    if len(e['ek']) > 1:
        rec['ed'] = len(e['ek'])
    if e.get('h'):
        rec['h'] = e['h']
    if e.get('rp'):
        rec['rp'] = e['rp']        # printed in this later year; the catalogue dates the disputation to 'y'
    ad = announced_date(e['t'] + ' ' + e['c'])
    if ad:
        rec['d'] = ad
    out.append(rec)
import datetime
os.makedirs(ROOT / 'data', exist_ok=True)
PARTS = [(1565, 1600), (1601, 1630), (1631, 1660), (1661, 1690), (1691, 1720), (1721, 1750), (1751, 1785)]
part_files = []
for a, b in PARTS:
    name = f'disputations-{a}-{b}.json'
    chunk = [r for r in out if a <= r['y'] <= b]
    json.dump(chunk, open(ROOT / 'data' / name, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    part_files.append({'file': name, 'from': a, 'to': b, 'records': len(chunk)})
people = {}
for r in out:
    for k, n, d, g, role, b in r['p']:
        people.setdefault(k, {'n': n, 'd': d, 'g': g})
meta = {
    'built': datetime.date.today().isoformat(),
    'disputations': len(out),
    'wittenberg': sum(1 for r in out if r['u'] == 'W'),
    'jena': sum(1 for r in out if r['u'] == 'J'),
    'with_vd': sum(1 for r in out if r['v']),
    'with_vd16': sum(1 for r in out if any(v.startswith('VD16') for v in r['v'])),
    'with_vd17': sum(1 for r in out if any(v.startswith('VD17') for v in r['v'])),
    'with_vd18': sum(1 for r in out if any(v.startswith('VD18') for v in r['v'])),
    'people': len(people),
    'people_gnd': sum(1 for p in people.values() if p['g']),
    'digitised': sum(1 for r in out if r['l']),
    'k10plus_records': len(RECS),
    'harvest_records': HARVEST_RECORDS,
    'harvested': HARVESTED,
    'review': sum(1 for d in decisions.values() if d[0] == 'review'),
    'reprints': sum(1 for r in out if r.get('rp')),
    'years': [YEAR_FROM, YEAR_TO],
    'parts': part_files,
}
json.dump(meta, open(ROOT / 'data' / 'meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
FAC_NAME = {'theol': 'Theology', 'jur': 'Law', 'med': 'Medicine', 'phil': 'Arts'}
fh = io.StringIO(newline='')
w = csv.writer(fh)
w.writerow(['id', 'year', 'year_held', 'printed_later', 'university', 'faculty', 'faculty_basis', 'short_title', 'praeses', 'respondents',
            'dedicatees', 'printer', 'extent', 'vd_numbers', 'k10plus_ppn', 'digitised_copies', 'title_transcription'])
for r in out:
    names = lambda code: '; '.join(f"{n} ({g})" if g else n for k, n, d, g, role, b in r['p'] if role == code)
    w.writerow([r['id'], r['y'], r.get('h', ''), r.get('rp', ''), 'Wittenberg' if r['u'] == 'W' else 'Jena', FAC_NAME.get(r['f'], ''),
                {'c': 'catalogue', 't': 'title', 'p': 'praeses'}.get(r['fb'], ''), r['s'], names('P'), names('R'), names('D'),
                r['pr'], r['x'], '; '.join(r['v']), '; '.join(r['k']), ' '.join(u for u, h in r['l']), r['t']])
# The CSV is zipped (about 4 MB instead of 16), with a fixed date so that an unchanged dataset gives an identical file.
info = zipfile.ZipInfo('disputations.csv', date_time=tuple(map(int, HARVESTED.split('-'))) + (0, 0, 0) if HARVESTED else (1980, 1, 1, 0, 0, 0))
info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
with zipfile.ZipFile(ROOT / 'data' / 'disputations.csv.zip', 'w') as z:
    z.writestr(info, fh.getvalue().encode('utf-8'), compresslevel=9)
(ROOT / 'data' / 'disputations.csv').unlink(missing_ok=True)
print('exported', meta)
