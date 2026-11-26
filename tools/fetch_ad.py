"""Fetch every Ålandsdelegationen ärende listed at ambetsverket.ax/search-ad: the listing pages, each ärende page, and
its attached PDFs. Resumable (files already on disk are skipped). Polite: at most --rate requests a second.

  python fetch_ad.py <out dir> [--rate 3] [--workers 4]"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = 'lexifina-gitlaw (case law archive)'
BASE = 'https://www.ambetsverket.ax'
lock = threading.Lock()
nxt = [0.0]


def get(url: str, rate: float) -> bytes:
    with lock:
        wait = nxt[0] - time.time()
        nxt[0] = max(nxt[0], time.time()) + 1 / rate
    if wait > 0:
        time.sleep(wait)
    err = None
    for i in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                raise
            if e.code == 429:
                raise SystemExit(f'429 from the site at {url}: stopping')
            err = e
        except Exception as e:
            err = e
        time.sleep(4 * (i + 1))
    raise err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out'), ap.add_argument('--rate', type=float, default=3), ap.add_argument('--workers', type=int, default=4)
    a = ap.parse_args()
    out = Path(a.out)
    (out / 'list').mkdir(parents=True, exist_ok=True)
    (out / 'page').mkdir(exist_ok=True)
    (out / 'pdf').mkdir(exist_ok=True)
    first = get(f'{BASE}/search-ad', a.rate).decode('utf-8')
    total = int(re.search(r'av totalt (\d+)', first).group(1))
    pages = (total + 24) // 25
    items = []
    for p in range(pages):
        f = out / 'list' / f'{p:03d}.html'
        if not f.exists():
            f.write_bytes(first.encode('utf-8') if p == 0 else get(f'{BASE}/search-ad?page={p}', a.rate))
        t = f.read_text(encoding='utf-8')
        for m in re.finditer(r'<h2 class="result-title">\s*<a href="([^"]+)"', t):
            items.append(m.group(1))
    items = list(dict.fromkeys(items))
    (out / 'items.json').write_text(json.dumps({'total': total, 'items': items}, indent=1))
    print(f'{total} listed, {len(items)} links', flush=True)

    def slugfile(href):
        return out / 'page' / (re.sub(r'[^A-Za-z0-9._-]+', '_', href.strip('/'))[-150:] + '.html')

    def one_page(href):
        f = slugfile(href)
        if not f.exists():
            try:
                f.write_bytes(get(BASE + urllib.parse.quote(href, safe='/%'), a.rate))
            except Exception as e:
                with open(out / 'errors.log', 'a', encoding='utf-8') as fh:
                    fh.write(f'{href}\t{e!r}\n')

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one_page, items))
    print('pages done', flush=True)
    pdfs = []
    for href in items:
        f = slugfile(href)
        if f.exists():
            t = f.read_text(encoding='utf-8', errors='replace')
            pdfs += [html.unescape(u) for u in re.findall(r'href="(/sites/[^"]+\.pdf)"', t, re.I)]
    pdfs = list(dict.fromkeys(pdfs))

    def one_pdf(u):
        f = out / 'pdf' / (hashlib.sha1(u.encode()).hexdigest()[:16] + '.pdf')
        if not f.exists():
            try:
                f.write_bytes(get(BASE + urllib.parse.quote(u, safe='/%'), a.rate))
            except Exception as e:
                with open(out / 'errors.log', 'a', encoding='utf-8') as fh:
                    fh.write(f'{u}\t{e!r}\n')

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one_pdf, pdfs))
    (out / 'DONE').write_text(time.strftime('%Y-%m-%dT%H:%M:%S'))
    print(f'DONE {len(items)} pages, {len(pdfs)} pdfs', flush=True)


if __name__ == '__main__':
    main()
