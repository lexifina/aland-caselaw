"""lexifina/aland-caselaw from the fetched records, straight into git fast-import.

  python build.py <fetched-ad dir> <finlex aland.jsonl.gz> <out repo dir> --today YYYY-MM-DD --retrieved YYYY-MM-DD

Two sources, one commit per decision (Kind: court), dated the day decided (noon Helsinki), oldest first:
- Ålands förvaltningsdomstol and its predecessors (Ahvenanmaan lääninoikeus / Ålands länsrätt): every Åland decision on
  finlex.fi (hallinto-oikeudet/<year>/ahvenanmaa and ahvenanmaan-laani), parsed by fi-caselaw's flight.py;
- Ålandsdelegationen: every ärende in its register at ambetsverket.ax/search-ad (utlåtanden över landskapslagar och
  överenskommelseförordningar, avräkning, extra anslag), the page text plus the text of its PDF attachments.
Then a Lexifina documentation commit (README sv+en, LICENSE, REPRODUCE.md, corpus.json, decision-index.tsv, tools/)."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
HEL = timezone(timedelta(hours=2))
COMMITTER = b'Lexifina <corpus@lexifina.com>'
ISO = re.compile(r'^\d{4}-\d{2}-\d{2}$')
# Protected cases: a decision about a child, a family or a person's health identifying a private person is left out.
PROTECTED_KW = re.compile(r'barnskydd|lastensuojelu|omhändertag|vårdnad|umgänge|adoption|mentalvård|psykiatrisk|'
                          r'tvångsvård|missbrukarvård|faderskap|underhållsbidrag', re.I)


def clean(s: str) -> str:
    s = re.sub(r'(?is)<(script|style)\b.*?</\1>', '', s)
    s = re.sub(r'(?i)<br\s*/?>', '\n', s)
    s = re.sub(r'(?i)</(p|h[1-6]|li|div|tr)>', '\n\n', s)
    s = re.sub(r'(?i)<h([1-6])[^>]*>', lambda m: '#' * (int(m.group(1)) + 1) + ' ', s)
    s = re.sub(r'(?i)<li[^>]*>', '- ', s)
    s = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\xa0', ' ')
    s = re.sub(r'[ \t]+', ' ', s)
    s = re.sub(r' *\n *', '\n', s)
    return re.sub(r'\n{3,}', '\n\n', s).strip()


def slug(s: str, n: int = 80) -> str:
    s = s.lower().translate(str.maketrans('åäöéü', 'aaoeu'))
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:n].strip('-')


def pdf_text(f: Path) -> str:
    try:
        with pymupdf.open(f) as d:
            t = '\n'.join(p.get_text() for p in d)
    except Exception:
        return ''
    t = t.replace('\xa0', ' ')
    t = re.sub(r'[ \t]+\n', '\n', t)
    return re.sub(r'\n{3,}', '\n\n', t).strip()


def ad_records(fetched: Path) -> list[dict]:
    short = {}
    for f in sorted((fetched / 'list').glob('*.html')):
        t = f.read_text(encoding='utf-8')
        for m in re.finditer(r'<h2 class="result-title">\s*<a href="([^"]+)"[^>]*>([^<]*)</a>', t):
            short[m.group(1)] = html.unescape(m.group(2)).strip()
    items = json.loads((fetched / 'items.json').read_text())['items']
    out = []
    for href in items:
        f = fetched / 'page' / (re.sub(r'[^A-Za-z0-9._-]+', '_', href.strip('/'))[-150:] + '.html')
        if not f.exists():
            continue
        t = f.read_text(encoding='utf-8', errors='replace')
        main = re.search(r'<main.*?</main>', t, re.S).group(0)
        h1 = clean((re.search(r'<h1[^>]*>(.*?)</h1>', main, re.S) or [None, ''])[1])
        body = re.search(r'<div class="page-body">(.*?)</div>\s*</div>\s*<div class="group-right">', main, re.S)
        body = clean(body.group(1)) if body else ''
        fields = {}
        for m in re.finditer(r'<div\s+class="field__label">([^<]+)</div>\s*<div class="field__content">(.*?)</div>', main, re.S):
            v = m.group(2)
            d = re.search(r'datetime="(\d{4}-\d{2}-\d{2})', v)
            fields[html.unescape(m.group(1)).strip()] = d.group(1) if d else clean(v)
        pdfs = []
        for m in re.finditer(r'href="(/sites/[^"]+\.pdf)"[^>]*>(.*?)</a>', main, re.S | re.I):
            u = html.unescape(m.group(1))
            pf = fetched / 'pdf' / (hashlib.sha1(u.encode()).hexdigest()[:16] + '.pdf')
            pdfs.append({'url': 'https://www.ambetsverket.ax' + u, 'name': clean(m.group(2)), 'text': pdf_text(pf) if pf.exists() else None})
        out.append({'href': href, 'url': 'https://www.ambetsverket.ax' + href, 'short': short.get(href, h1[:80]), 'title': h1,
                    'body': body, 'fields': fields, 'pdfs': pdfs})
    return out


def render_ad(r: dict, retrieved: str):
    fd = r['fields']
    day = fd.get('Mötesdatum', '')
    nr = fd.get('Ärendenummer', '')
    dn = fd.get('Diarienummer', '')
    ident = f"ÅD {nr}/{day[:4]}" if nr else f"ÅD {day} {r['short']}"
    s = slug(r['href'].rsplit('/', 1)[-1], 70)
    path = f"decisions/alandsdelegationen/{day[:4]}/{day}-{s}.md"
    fm = {'identifier': ident, 'court': 'Ålandsdelegationen', 'kind': 'ärende', 'title': r['title'], 'short_title': r['short'],
          'docket': dn, 'case_number': nr, 'decided': day, 'recipient': fd.get('Mottagare'),
          'lagting_decision_date': fd.get('Lagtingets beslutsdatum'), 'source_url': r['url'],
          'attachments': [p['url'] for p in r['pdfs']] or None,
          'source': 'Ålandsdelegationen, Statens ämbetsverk på Åland (www.ambetsverket.ax)',
          'licence': 'Public domain: a statement of an authority (Finnish Copyright Act 404/1961, 9 §)', 'source_retrieved': retrieved}
    lines = ['---'] + [f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in fm.items() if v not in (None, '', [])] + ['---', '',
             f"# {r['title'] or r['short']}", '']
    if r['body']:
        lines += ['## Webbplatsens text', '', r['body'], '']
    full_body = len(r['body']) >= 600  # the page carries the whole utlåtande; the PDF is the same text, so link it only
    for p in r['pdfs']:
        lines += [f"## Bilaga: {p['name'] or p['url'].rsplit('/', 1)[-1]}", '', f"Källa: {p['url']}", '']
        if full_body:
            continue
        if p['text']:
            lines += [p['text'], '']
        else:
            lines += ['(Bilagan saknar textlager eller kunde inte hämtas; se källan.)', '']
    body = '\n'.join(lines).encode('utf-8')
    tr = ['Kind: court', f'In-force: {day}', f'Decided: {day}', 'Court: Ålandsdelegationen', f'Docket: {dn or ident}',
          f"Source: {r['url']}"]
    if fd.get('Lagtingets beslutsdatum'):
        tr.append(f"Lagting-decision: {fd['Lagtingets beslutsdatum']}")
    if fd.get('Mottagare'):
        tr.append(f"Recipient: {fd['Mottagare']}")
    subj = f"Ålandsdelegationen {ident}: {r['short']}"[:200]
    return day, path, body, f'Ålandsdelegationen {ident}', slug(ident, 60) + '@caselaw.invalid', subj, tr, [ident, dn]


def fd_court(r: dict) -> str:
    t = r.get('title') or ''
    if t.startswith('Ålands FD'):
        return 'Ålands förvaltningsdomstol'
    if 'LR' in t:
        return 'Ålands länsrätt'
    return 'Ålands länsrätt (Ahvenanmaan lääninoikeus)'


def render_fd(r: dict, retrieved: str):
    day = (r['meta'].get('Antopäivä') or '')[:10]
    if not ISO.match(day):
        m = re.search(r'(\d{1,2})\.(\d{1,2})\.(\d{4})', r.get('title') or '')
        day = f'{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}' if m else ''
    court = fd_court(r)
    ident = (r.get('title') or '').strip()
    docket = r['meta'].get('Diaarinumero')
    path = f"decisions/forvaltningsdomstolen/{day[:4]}/{re.sub(r'[^A-Za-z0-9._-]+', '-', slug(ident, 80))}.md"
    fm = {'identifier': ident, 'court': court, 'kind': 'avgörande', 'docket': docket, 'decided': day,
          'volume': r['meta'].get('Taltio'), 'keywords': r['meta'].get('Asiasanat'), 'source_url': r['url'],
          'source': 'Finlex (www.finlex.fi), Ministry of Justice of Finland', 'licence': 'CC BY 4.0', 'source_retrieved': retrieved}
    text = (r.get('text_sv') or '').strip() or (r.get('text_fi') or '').strip()
    lines = ['---'] + [f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in fm.items() if v not in (None, '')] + ['---', '',
             f'# {ident}', '', text, '']
    body = '\n'.join(lines).encode('utf-8')
    tr = ['Kind: court', f'In-force: {day}', f'Decided: {day}', f'Court: {court}', f'Docket: {docket or ident}', f"Source: {r['url']}"]
    return day, path, body, f'{court} {ident}', slug(ident, 60) + '@caselaw.invalid', f'{court} {ident}'[:200], tr, [ident, docket]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('fetched_ad'), ap.add_argument('finlex'), ap.add_argument('out')
    ap.add_argument('--today', required=True), ap.add_argument('--retrieved', required=True)
    a = ap.parse_args()
    out = Path(a.out)
    rows, skipped = [], []
    for l in gzip.open(a.finlex, 'rt', encoding='utf-8'):
        r = json.loads(l)
        if PROTECTED_KW.search((r['meta'].get('Asiasanat') or '') + ' ' + (r.get('text_fi') or '')[:400]):
            skipped.append(('fd', r.get('title'), r['url']))
            continue
        rows.append(render_fd(r, a.retrieved))
    ad = ad_records(Path(a.fetched_ad))
    for r in ad:
        # Ålandsdelegationen's ärenden are opinions on legislation and financial decisions about the landskap: no private
        # person is a party, so the screen for protected cases does not apply to them.
        rows.append(render_ad(r, a.retrieved))
    undated = [x for x in rows if not ISO.match(x[0] or '') or x[0] > a.today]
    rows = sorted((x for x in rows if x not in undated), key=lambda x: (x[0], x[1]))
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f'{out} is not empty')
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(['git', 'init', '-q', '-b', 'main', str(out)], check=True)
    fi = subprocess.Popen(['git', '-C', str(out), 'fast-import', '--quiet', '--done'], stdin=subprocess.PIPE)
    w = fi.stdin.write
    used, dindex = set(), []
    n_fd = n_ad = n_textless = 0
    for day, path, body, author, email, subj, tr, refs in rows:
        while path in used:
            path = path[:-3] + '-2.md'
        used.add(path)
        n_fd += path.startswith('decisions/forvaltningsdomstolen/')
        n_ad += path.startswith('decisions/alandsdelegationen/')
        n_textless += b'saknar textlager' in body
        dindex += [f'{x}\t{path}' for x in refs if x]
        d0 = date.fromisoformat(day)
        ts = int(datetime(d0.year, d0.month, d0.day, 12, tzinfo=HEL).timestamp())
        msg = (subj + '\n\n' + '\n'.join(tr) + '\n').encode('utf-8')
        w(b'commit refs/heads/main\nauthor %s <%s> %d +0200\ncommitter %s %d +0200\n' % (
            author.replace('<', '').replace('>', '').encode('utf-8'), email.encode(), ts, COMMITTER, ts))
        w(b'data %d\n%s\n' % (len(msg), msg))
        w(b'M 100644 inline %s\ndata %d\n%s\n' % (path.encode('utf-8'), len(body), body))
    fd_rows = [x for x in rows if x[1].startswith('decisions/forvaltningsdomstolen/')]
    ad_rows = [x for x in rows if x[1].startswith('decisions/alandsdelegationen/')]
    docs = {}
    docs['decision-index.tsv'] = 'reference\tpath\n' + ''.join(x + '\n' for x in sorted(set(dindex)))
    docs['excluded.tsv'] = 'source\tname\turl\treason\n' + ''.join(
        f'{s}\t{n}\t{u}\tprotected: concerns a child, a family or health\n' for s, n, u in skipped) + ''.join(
        f'undated\t{x[5]}\t\tno decision day\n' for x in undated)
    docs['corpus.json'] = json.dumps({
        'corpus': 'ax/caselaw', 'path': 'aland/caselaw', 'name': 'Case law: Åland', 'label': 'Åland case law',
        'language': 'sv', 'kind': 'judgments', 'history': 'in-force',
        'coverage': f'{n_fd} decisions of Ålands förvaltningsdomstol and its predecessor courts published on finlex.fi, and '
                    f'{n_ad} ärenden of Ålandsdelegationen from its register at ambetsverket.ax; one file and one commit each, dated the day decided.',
        'history_from': rows[0][0], 'record_to': a.retrieved, 'checked_on': a.today,
        'record_note': 'Decisions and opinions, not laws: every commit is Kind: court. In-force is the day decided '
                       '(Antopäivä on Finlex; Mötesdatum in the Ålandsdelegationen register).',
        'in_force_trailer': 'In-force', 'dates': {'commit': 'decided', 'time': '12:00 Europe/Helsinki'},
        'sources': [{'publisher': 'Finlex, Ministry of Justice of Finland', 'url': 'https://www.finlex.fi/sv/rattspraxis',
                     'licence': 'CC BY 4.0'},
                    {'publisher': 'Ålandsdelegationen, Statens ämbetsverk på Åland', 'url': 'https://www.ambetsverket.ax/search-ad',
                     'licence': 'public domain (Finnish Copyright Act 9 §)'}],
    }, ensure_ascii=False, indent=2) + '\n'
    first_fd = fd_rows[0][0] if fd_rows else ''
    first_ad = ad_rows[0][0] if ad_rows else ''
    docs['README.md'] = f"""# Åländsk rättspraxis / Åland case law

Del av [lexifina/global-law](https://github.com/lexifina/global-law). Varje avgörande är en fil och en commit, daterad den dag det gavs.
Part of [lexifina/global-law](https://github.com/lexifina/global-law). Each decision is one file and one commit, dated the day it was given.

## Vad som finns här

- **Ålands förvaltningsdomstol** (och tidigare Ålands länsrätt / Ahvenanmaan lääninoikeus): {n_fd} avgöranden från {first_fd[:4]} till {fd_rows[-1][0][:4] if fd_rows else ''}, alla åländska avgöranden som Finlex publicerar utom {sum(1 for x in skipped if x[0] == 'fd')} skyddade. `decisions/forvaltningsdomstolen/`
- **Ålandsdelegationen**: {n_ad} ärenden från {first_ad} till {ad_rows[-1][0] if ad_rows else ''}, hela registret på ambetsverket.ax: utlåtanden över landskapslagar och överenskommelseförordningar, avräkning, skatteavräkning och extra anslag. `decisions/alandsdelegationen/`
- Inte här: Ålands tingsrätt (tingsrätternas domar publiceras inte), Högsta domstolens utlåtanden om landskapslagar (publiceras inte samlat). Ålandsdelegationens utlåtanden före 2007 finns i de tryckta serierna (1997–2007 som en samlings-PDF på ambetsverket.ax) och är inte uppdelade här.
- Högsta förvaltningsdomstolens och högsta domstolens avgöranden i åländska mål finns i lexifina/finland-korkein-hallinto-oikeus-caselaw och lexifina/finland-korkein-oikeus-caselaw.

## What is in it

- **Ålands förvaltningsdomstol** (the administrative court; earlier Ålands länsrätt / Ahvenanmaan lääninoikeus): {n_fd} decisions, every Åland decision Finlex publishes except {sum(1 for x in skipped if x[0] == 'fd')} protected ones.
- **Ålandsdelegationen**: {n_ad} matters, its whole online register (2007 on): opinions on the legislative competence of
  landskapslagar and on agreement decrees, plus its financial decisions (settlement, tax settlement, extra grants).
- Not here: Ålands tingsrätt (district-court judgments are not published), the Supreme Court's opinions on Åland acts
  (not published as a set), and Ålandsdelegationen's opinions before 2007 (printed series; 1997-2007 as one compilation PDF
  on ambetsverket.ax, not split here). Appeals to KHO and KKO are in the
  finland-*-caselaw repositories.

Protected cases (a child, a family or health, identifying a private person) are left out: see `excluded.tsv`.

## Källor och licens / Sources and licence

- Finlex (www.finlex.fi), Justitieministeriet / Ministry of Justice of Finland, CC BY 4.0; retrieved {a.retrieved}.
- Ålandsdelegationen, Statens ämbetsverk på Åland (www.ambetsverket.ax); myndighetens utlåtanden och beslut är fria enligt
  9 § upphovsrättslagen (404/1961) / an authority's opinions and decisions are free of copyright; retrieved {a.retrieved}.

Lexifina's own work (layout, commits, tools) is CC0 1.0. See LICENSE.

## Datum och författare / Dates and authors

Commit date = the day decided, noon Helsinki (`In-force:` and `Decided:` trailers). The author is the court or body and the
decision's identifier, at an address that cannot exist. `git log --format='%ad %an' --date=short` lists them.
"""
    docs['LICENSE'] = f"""Lexifina's work in this repository (layout, commits, metadata, tools): CC0 1.0 Universal,
https://creativecommons.org/publicdomain/zero/1.0/

Sources:
- decisions/forvaltningsdomstolen/: Finlex (www.finlex.fi), Ministry of Justice of Finland. Creative Commons Attribution 4.0
  International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/ (https://www.finlex.fi/sv/upphovsratt).
  Retrieved {a.retrieved}. Changed: converted to Markdown. Not to be used in ways that harm personal-data protection.
- decisions/alandsdelegationen/: Ålandsdelegationen, Statens ämbetsverk på Åland (https://www.ambetsverket.ax/search-ad).
  Opinions and decisions of an authority are not protected by copyright (Finnish Copyright Act 404/1961, 9 §).
  Retrieved {a.retrieved}. Changed: page text and PDF text converted to Markdown.
"""
    docs['REPRODUCE.md'] = f"""# Reproducing this repository

```
python tools/fetch_ad.py <fetched-ad>          # ambetsverket.ax/search-ad: listing, ärende pages, PDFs (3 requests/s)
python tools/fetch_finlex.py <urls.txt> <aland.jsonl.gz>  # urls: finlex.fi sitemaps/administrative-court-decision.xml, paths
                                               # hallinto-oikeudet/<year>/ahvenanmaa|ahvenanmaan-laani/; needs fi-caselaw/flight.py
python tools/build.py <fetched-ad> <aland.jsonl.gz> <empty folder> --today {a.today} --retrieved {a.retrieved}
```
"""
    for f in ('fetch_ad.py', 'fetch_finlex.py', 'build.py'):
        docs[f'tools/{f}'] = (HERE / f).read_text(encoding='utf-8')
    ts = int(datetime.fromisoformat(a.today + 'T12:00:00+02:00').timestamp())
    msg = b'Documentation: README (sv, en), LICENSE, REPRODUCE, corpus.json, decision index, exclusions and tools\n'
    w(b'commit refs/heads/main\nauthor Lexifina <corpus@lexifina.com> %d +0200\ncommitter %s %d +0200\n' % (ts, COMMITTER, ts))
    w(b'data %d\n%s\n' % (len(msg), msg))
    for p in sorted(docs):
        b = docs[p].encode('utf-8')
        w(b'M 100644 inline %s\ndata %d\n%s\n' % (p.encode('utf-8'), len(b), b))
    w(b'done\n')
    fi.stdin.close()
    if fi.wait():
        raise SystemExit('fast-import failed')
    print(json.dumps({'fd': n_fd, 'ad': n_ad, 'excluded': len(skipped), 'undated': len(undated), 'ad_pdf_textless': n_textless}))


if __name__ == '__main__':
    main()
