# Disputation Networks at the Universities of Jena and Wittenberg, 1565–1785

A database of the academic disputations printed at Wittenberg and Jena between 1565 and 1785, with their praesides, respondents, faculties, printers, VD numbers and links to digitised copies. The site offers search, record and person pages, two networks (praeses and respondent; teacher and student) and a chronology.

Compiled by **Jacob Donald Chatterjee**, New College, Oxford. Version of December 2026.

## Contents

| | |
|---|---|
| Disputations | 30,605 (Wittenberg 17,315, Jena 13,290) |
| With VD numbers | 25,883 (VD16 1,366, VD17 17,474, VD18 7,615) |
| Reprints dated by the catalogue's dissertation note | 426 |
| With links to digitised copies | 21,370 |
| People named | 42,140 (21,276 linked to the GND) |
| Catalogue records examined | 196,401 (115,332 candidates) |
| Records left for review, not included | 252 |

## Repository layout

```
index.html                  the site (one page; routes are in the URL fragment, e.g. #/d/VD17-23-620654X)
assets/style.css            styles (light and dark themes)
assets/app.js               the interface
assets/vendor/d3.min.js     d3 v7.9.0, for the network layout (ISC licence, see d3-LICENSE.txt)
data/disputations-1565-1600.json     the data, 1565–1600 (1,907 disputations)
data/disputations-1601-1630.json     the data, 1601–1630 (6,013 disputations)
data/disputations-1631-1660.json     the data, 1631–1660 (5,503 disputations)
data/disputations-1661-1690.json     the data, 1661–1690 (8,116 disputations)
data/disputations-1691-1720.json     the data, 1691–1720 (5,001 disputations)
data/disputations-1721-1750.json     the data, 1721–1750 (2,588 disputations)
data/disputations-1751-1785.json     the data, 1751–1785 (1,477 disputations)
data/disputations.csv.zip   the same data as one spreadsheet (CSV, zipped)
data/meta.json              counts shown on the site and the list of data files
pipeline/harvest.py         harvester for the K10plus union catalogue (Python 3.9+, standard library only)
pipeline/harvest_counts.json  records found per query in the harvest
pipeline/k10plus_candidates-*.jsonl.gz   the 115,332 candidate records harvested on 2026-12-11 (three files)
pipeline/process.py         builds data/ from the candidate records (Python 3.9+, standard library only)
pipeline/corrections.tsv    roles corrected by hand from the title transcriptions, with the evidence for each
pipeline/review.tsv         the records excluded or left for review, with the reason for each
```

## Compilation

1. **Harvest.** All records in the K10plus union catalogue with Wittenberg or Jena as place of publication and a date between 1565 and 1785 were retrieved through its SRU interface. Records with any sign of being a disputation were kept as candidates.
2. **Selection.** A record counts as a disputation when the catalogue classes it as one, names a praeses or respondent, or transcribes a disputation formula from the title page. Orations, deans' and rectors' programmes, promotion acts, occasional verse, collected volumes and disputations held at other universities are excluded; a few borderline cases were decided by hand (`MANUAL` in `pipeline/process.py`).
3. **Editions.** Records of one disputation are merged by VD number and otherwise by year, title and persons, allowing for titles and names spelled differently, but not where they give different ordinal numbers or name different respondents. Editions and issues of the same theses count as one disputation; VD18 suffixes (`-003`) mark issues of one edition, and an issue printed under the same VD number in a later year is joined to the first printing. Where the dissertation note dates the disputation five or more years before the printing, the record is placed in the year of the disputation and the year of printing kept as `rp`.
4. **Roles.** From the catalogue where it states them; otherwise from the title-page formula; failing that, from the order of the catalogue's entries. GND life dates are used to detect misdated records, reprints and namesakes. Each role carries its basis. Records that the rules could not read were corrected by hand from the title transcriptions (`pipeline/corrections.tsv`, 112 records).
5. **Faculties.** From the catalogue where given; otherwise inferred from the title or from the praeses's other disputations, and marked as inferred.
6. **Checks.** In 60 records from 1601–1785 chosen at random, the praeses was right in 56 of 59 and the respondent in 55 of 59. After the rules behind these errors were corrected, a second sample of 40 found the praeses right in 37 of 38 and the respondent in 38 of 39. An earlier check of 80 records from 1565–1600 found the praeses right in all 76 whose title names one and the respondent in 68 of 77. Two checks were then run over all records. Records in which the catalogue's main entry, with no role coded, had been taken for the respondent fell from 773 to 35, most of which are right; records in which the ages of praeses and respondent do not fit their roles fell from 806 to 295, most of them young masters presiding or older candidates for a doctorate. Some 4,200 records that repeated another disputation were joined to it.

To rebuild the data from the stored candidate records (about three minutes): `python pipeline/process.py`. To refresh them from the catalogue first (about ten minutes): `python pipeline/harvest.py`. Setting `DISP_DEBUG=decisions.tsv` also writes every decision with its evidence.

## Data dictionary (`data/disputations-*.json`)

| Field | Meaning |
|---|---|
| `id` | VD16 number without the prefix (`ZV-12845`); VD17 or VD18 number with hyphens (`VD17-23-620654X`, `VD18-10014152`); or `K` + K10plus PPN |
| `v` | VD16, VD17 and VD18 numbers |
| `vk` | For each number in `v`, the K10plus record (PPN) that carries it |
| `k` | K10plus record numbers (PPN) |
| `u` | University: `W` Wittenberg, `J` Jena |
| `y` | Year of printing; for a reprint (see `rp`), the year of the disputation in the dissertation note |
| `h` | Year the disputation was held, where the catalogue puts it one to four years before the printing |
| `rp` | Year of printing of a reprint dated by the dissertation note |
| `d` | Day and month announced on the title page: `[month, day]` |
| `f`, `fb` | Faculty (`theol`, `jur`, `phil`, `med`) and its basis (`c` catalogue, `t` title, `p` the praeses's other disputations) |
| `t`, `c` | Title and statement of responsibility as transcribed (`\|\|` marks line breaks) |
| `s` | Short title |
| `pr`, `x` | Printer; extent and format |
| `p` | People: `[key, name, life dates, GND, role, basis]`; role `P` praeses, `R` respondent, `D` dedicatee, `C` contributor, `E` editor, `H` also named; basis `c` catalogue, `t` title page, `e` order of entries, `k` the person's other disputations, `n` title page only |
| `l` | Digitised copies: `[url, holding library]` |
| `ed` | Number of editions or issues combined, where more than one |

## Publishing on GitHub Pages

1. Create a public repository and upload the contents of this folder, including the hidden `.nojekyll` file.
2. Under *Settings → Pages*, choose *Deploy from a branch*, branch `main`, folder `/ (root)`.
3. For a custom domain, enter it under *Custom domain*, add the DNS records GitHub lists, and tick *Enforce HTTPS* once the certificate is issued.
4. Set `SITE.url` (the address used in citations) and, if wished, `SITE.contact` at the top of `assets/app.js`.

## Citation

Jacob Donald Chatterjee, *Disputation Networks at the Universities of Jena and Wittenberg, 1565–1785*, version of December 2026.

## Licences

- Data (`data/`, `pipeline/*.jsonl.gz`, `pipeline/review.tsv`, `pipeline/harvest_counts.json`): [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/). The catalogue metadata from which they are drawn are published as open data by the library networks.
- Code (`assets/`, `pipeline/*.py`, `index.html`): MIT licence (see `LICENSE`).
- d3: ISC licence (see `assets/vendor/d3-LICENSE.txt`).
