# Reproducing this repository

```
python tools/fetch_ad.py <fetched-ad>          # ambetsverket.ax/search-ad: listing, ärende pages, PDFs (3 requests/s)
python tools/fetch_finlex.py <urls.txt> <aland.jsonl.gz>  # urls: finlex.fi sitemaps/administrative-court-decision.xml, paths
                                               # hallinto-oikeudet/<year>/ahvenanmaa|ahvenanmaan-laani/; needs fi-caselaw/flight.py
python tools/build.py <fetched-ad> <aland.jsonl.gz> <empty folder> --today 2026-11-26 --retrieved 2026-11-26
python tools/append_comp.py <ad_publikation_1997-2007_web.pdf> <repo> --fetched-ad <fetched-ad> --today 2026-11-26 --retrieved 2026-11-26
```
