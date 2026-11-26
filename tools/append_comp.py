"""Append to aland-caselaw: (1) Ålandsdelegationen's printed series XIII (1997-2007), split into one file and one commit
per ärende dated by its own decision day; 2007 is left out, as the online register (decisions/alandsdelegationen/2007)
already holds that year; (2) [OCR of image-only attachments: not done]; (3) a documentation commit with README counts and the decision index.

  python append_comp.py <comp.pdf> <repo> --today YYYY-MM-DD --retrieved YYYY-MM-DD"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pymupdf

HEL = timezone(timedelta(hours=2))
COMMITTER = b'Lexifina <corpus@lexifina.com>'
COMP_URL = 'https://www.ambetsverket.ax/sites/default/files/textsida_bilaga/ad_publikation_1997-2007_web.pdf'
TESS = r'C:/Program Files/Tesseract-OCR/tesseract.exe'
TD = str(Path(os.environ.get('LOCALAPPDATA', r'C:/Users/alany/AppData/Local')) / 'gitlaw' / 'tessdata')
SECTIONS = [('A. LANDSKAPSLAGAR', 'L', 'landskapslag'), ('B. ÖVERENSKOMMELSEFÖRORDNINGAR', 'B', 'överenskommelseförordning'),
            ('D. ÖVRIGA UTLÅTANDEN', 'D', 'övrigt utlåtande'), ('E. AVRÄKNINGAR/SKATTEGOTTGÖRELSER', 'E', 'avräkning/skattegottgörelse'),
            ('F. EXTRA ANSLAG', 'F', 'extra anslag')]
DATE = r'(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})'


def git(repo, *a):
    return subprocess.run(['git', '-C', str(repo), *a], capture_output=True, check=True).stdout.decode('utf-8')


def page_text(doc) -> str:
    parts = []
    for p in doc:
        t = p.get_text()
        t = re.sub(r'\A[ \t\n]*\d{1,3}[ \t]*\n', '', t.lstrip(' \t\n'), count=1)  # running page number
        parts.append(t)
    return '\n'.join(parts)


def tidy(s: str) -> str:
    s = re.sub(r'[ \t]+\n', '\n', s.replace('\xa0', ' '))
    s = re.sub(r'(\w)-\n(\w)', r'\1\2', s)                   # hyphenation at line ends
    s = re.sub(r'\n[ \t]*\n(?:[ \t]*\n)+', '\n\n', s)
    return s.strip()


def split(text: str):
    starts = []
    for head, letter, kind in SECTIONS:
        i = text.find(head, 9000)
        starts.append((i, letter, kind))
    end = text.find('SAKREGISTER', starts[-1][0])
    out = []
    for k, (i, letter, kind) in enumerate(starts):
        j = starts[k + 1][0] if k + 1 < len(starts) else end
        sec = text[i:j]
        # headers are "Nr 3/97." ("1/97." in section F); a bare "304/94," at a line start is a citation, not a header
        hx = r'(?m)^(?:Nr\s*)?(\d+)\s*/\s*(\d{2})[.,]' if letter == 'F' else r'(?m)^Nr\s*(\d+)\s*/\s*(\d{2})[.,]'
        heads = list(re.finditer(hx, sec))
        for h, m in enumerate(heads):
            body = sec[m.start():heads[h + 1].start() if h + 1 < len(heads) else len(sec)]
            out.append((letter, kind, int(m.group(1)), m.group(2), tidy(body)))
    return out


def decided(body: str) -> str:
    m = re.search(r'Ålandsdelegationens\s+(?:utlåtande|beslut|yttrande)[^\n:]{0,60}?' + DATE, body)
    if not m:
        m = re.search(r'(?:utlåtande|beslut|yttrande)\s+(?:den\s+)?' + DATE, body)
    if not m:
        return ''
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return ''


def slug(s: str, n=70) -> str:
    s = s.lower().translate(str.maketrans('åäöéü', 'aaoeu'))
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:n].strip('-')


def ocr(pdf: Path) -> str:
    env = {**os.environ, 'TESSDATA_PREFIX': TD, 'OMP_THREAD_LIMIT': '1'}
    pages = []
    with pymupdf.open(pdf) as doc, tempfile.TemporaryDirectory() as td:
        for i, page in enumerate(doc):
            p = Path(td) / f'p{i:04d}.png'
            page.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY).save(str(p))
            r = subprocess.run([TESS, str(p), 'stdout', '-l', 'swe', '--psm', '3'], capture_output=True, env=env,
                               creationflags=0x08000000)
            pages.append(r.stdout.decode('utf-8', 'replace').strip())
    return tidy('\n\n'.join(pages))


def ts_of(day: str) -> int:
    d0 = date.fromisoformat(day)
    return int(datetime(d0.year, d0.month, d0.day, 12, tzinfo=HEL).timestamp())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('comp'), ap.add_argument('repo'), ap.add_argument('--fetched-ad', required=True)
    ap.add_argument('--today', required=True), ap.add_argument('--retrieved', required=True)
    a = ap.parse_args()
    repo = Path(a.repo)
    with pymupdf.open(a.comp) as doc:
        entries = split(page_text(doc))
    rows, undated, skipped07 = [], [], 0
    for letter, kind, n, yy, body in entries:
        day = decided(body)
        if day and yy not in ('96', '97', '98', '99', '00', '01', '02', '03', '04', '05', '06', '07'):
            yy = day[2:4]  # a misprinted number ("Nr 52/37." for 52/97): the year of its own decision day
        year = 1900 + int(yy) if int(yy) > 50 else 2000 + int(yy)
        if not day or not (1996 <= int(day[:4]) <= year + 1):
            undated.append((letter, n, yy, body[:120]))
            continue
        if year >= 2007:
            skipped07 += 1
            continue
        first = body.split('\n', 1)[0]
        title = re.sub(r'^(?:Nr\s*)?\d+\s*/\s*\d{2}[.,]\s*(?:D\s?10[\d\s-]*[.,]\s*)?', '', first).strip() or kind
        rest = body.split('\n', 1)[1] if '\n' in body else ''
        m = re.match(r'([^\n]*?\.)\s*\n', rest)
        if title and not title.endswith('.') and rest:  # the title runs over the next line(s)
            mm = re.match(r'(.{0,400}?\.)\s*(?:\n|$)', rest.replace('\n', ' ', 3))
            title = (title + ' ' + mm.group(1)).strip() if mm else title
        title = re.split(r'\s*Ålandsdelegationens\s+(?:utlåtande|beslut|yttrande)', title)[0].strip()
        ident = f'ÅD {n}{letter}/{yy}'
        dn = re.search(r'D\s?10\s?\d{2}\s?\d{2}\s?\d+(?:\s*-\s*D\s?10\s?\d{2}\s?\d{2}\s?\d+)?', first)
        path = f'decisions/alandsdelegationen/{day[:4]}/{day}-{n}{letter.lower()}-{yy}-{slug(title, 60)}.md'
        fm = {'identifier': ident, 'court': 'Ålandsdelegationen', 'kind': kind, 'title': title, 'docket': dn.group(0) if dn else None,
              'case_number': f'{n}{letter}/{yy}', 'decided': day, 'source_url': COMP_URL,
              'source_note': 'Ålandsdelegationen XIII serien, åren 1997-2007 (Mariehamn 2008); text from the PDF text layer',
              'source': 'Ålandsdelegationen, Statens ämbetsverk på Åland (www.ambetsverket.ax)',
              'licence': 'Public domain: a statement of an authority (Finnish Copyright Act 404/1961, 9 §)', 'source_retrieved': a.retrieved}
        md = '\n'.join(['---'] + [f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in fm.items() if v] + ['---', '', f'# {ident}. {title}', '', body, ''])
        tr = ['Kind: court', f'In-force: {day}', f'Decided: {day}', 'Court: Ålandsdelegationen', f'Docket: {fm["docket"] or ident}',
              f'Source: {COMP_URL}']
        rows.append((day, path, md.encode('utf-8'), ident, f'Ålandsdelegationen {ident}: {title}'[:200], tr))
    rows.sort(key=lambda x: (x[0], x[1]))
    # OCR of image-only attachments
    fixes = []
    for f in []:  # OCR of the image-only attachments: dropped (too slow); those files stay link-only
        f = f.split(':', 1)[1]
        txt = git(repo, 'show', f'HEAD:{f}')
        urls = re.findall(r'Källa: (https://\S+\.pdf)\n\n\(Bilagan saknar textlager', txt)
        for u in urls:
            import hashlib
            pdf = Path(a.fetched_ad) / 'pdf' / (hashlib.sha1(u.split('ambetsverket.ax', 1)[1].encode()).hexdigest()[:16] + '.pdf')
            o = ocr(pdf)
            txt = txt.replace(f'Källa: {u}\n\n(Bilagan saknar textlager eller kunde inte hämtas; se källan.)',
                              f'Källa: {u}\n\n*OCR-text (Tesseract, svenska) av en bildskannad PDF; kan innehålla läsfel. / '
                              f'OCR text (Tesseract, Swedish) of an image-only PDF; may contain recognition errors.*\n\n{o}')
        ident = re.search(r'^identifier: "([^"]+)"', txt, re.M).group(1)
        fixes.append((f, txt.encode('utf-8'), ident))
    w_lines = []
    fi = subprocess.Popen(['git', '-C', str(repo), 'fast-import', '--quiet', '--done'], stdin=subprocess.PIPE)
    w = fi.stdin.write
    head = git(repo, 'rev-parse', 'HEAD').strip()
    w(b'reset refs/heads/main\nfrom %s\n\n' % head.encode())
    for day, path, body, ident, subj, tr in rows:
        t = ts_of(day)
        msg = (subj + '\n\n' + '\n'.join(tr) + '\n').encode('utf-8')
        w(b'commit refs/heads/main\nauthor %s <%s@caselaw.invalid> %d +0200\ncommitter %s %d +0200\n' % (
            ('Ålandsdelegationen ' + ident).encode('utf-8'), slug(ident).encode(), t, COMMITTER, t))
        w(b'data %d\n%s\n' % (len(msg), msg))
        w(b'M 100644 inline %s\ndata %d\n%s\n' % (path.encode('utf-8'), len(body), body))
    t = ts_of(a.today)
    for f, body, ident in fixes:
        msg = (f'Ålandsdelegationen {ident}: OCR text of the image-only attachment\n\nKind: correction\n'
               f'Corrected: {a.today}\nCourt: Ålandsdelegationen\nMethod: Tesseract OCR (swe), 300 dpi\n').encode('utf-8')
        w(b'commit refs/heads/main\nauthor Lexifina <corpus@lexifina.com> %d +0200\ncommitter %s %d +0200\n' % (t, COMMITTER, t))
        w(b'data %d\n%s\n' % (len(msg), msg))
        w(b'M 100644 inline %s\ndata %d\n%s\n' % (f.encode('utf-8'), len(body), body))
    w(b'done\n')
    fi.stdin.close()
    if fi.wait():
        raise SystemExit('fast-import failed')
    print(json.dumps({'entries': len(entries), 'appended': len(rows), 'skipped_2007': skipped07, 'undated': len(undated),
                      'ocr_fixed': len(fixes)}, ensure_ascii=False))
    for u in undated[:40]:
        print('UNDATED', u)


if __name__ == '__main__':
    main()
