"""Fetch the Finlex administrative-court decisions of Åland (Ålands förvaltningsdomstol, and Ahvenanmaan lääninoikeus /
Ålands länsrätt before it) listed in finlex.fi's administrative-court-decision sitemap, parsed by fi-caselaw's flight.py.

  python fetch_finlex.py <urls.txt> <out.jsonl.gz>"""
import gzip, json, re, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'Documents' / 'lexifina' / 'scripts' / 'fi-caselaw'))
import flight

UA = 'lexifina-gitlaw (case law archive)'
urls = [u.strip() for u in open(sys.argv[1]) if u.strip()]
with gzip.open(sys.argv[2], 'wt', encoding='utf-8') as out:
    for u in urls:
        time.sleep(0.25)
        html = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=90).read().decode('utf-8', 'replace')
        p = flight.Page(html)
        rec = {'url': u, 'meta': flight.meta(p.fl),
               'title': (re.search(r'"h2",null,\{"lang":"fi","children":"([^"]+)"', p.fl) or [None, None])[1],
               'text_fi': p.text('fi'), 'text_sv': p.text('sv')}
        pd = re.search(r'<title>[^|<]*\|\s*(\d{1,2})\.(\d{1,2})\.(\d{4})\s*\|', html)
        if pd:
            rec['page_date'] = f'{pd.group(3)}-{int(pd.group(2)):02d}-{int(pd.group(1)):02d}'
        out.write(json.dumps(rec, ensure_ascii=False) + '\n')
print('done', len(urls))
