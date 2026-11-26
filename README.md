# Åländsk rättspraxis / Åland case law

Del av [lexifina/global-law](https://github.com/lexifina/global-law). Varje avgörande är en fil och en commit, daterad den dag det gavs.
Part of [lexifina/global-law](https://github.com/lexifina/global-law). Each decision is one file and one commit, dated the day it was given.

## Vad som finns här

- **Ålands förvaltningsdomstol** (och tidigare Ålands länsrätt / Ahvenanmaan lääninoikeus): 47 avgöranden från 1986 till 2018, alla åländska avgöranden som Finlex publicerar utom 2 skyddade. `decisions/forvaltningsdomstolen/`
- **Ålandsdelegationen**: 934 ärenden från 2007-01-03 till 2026-10-30, hela registret på ambetsverket.ax: utlåtanden över landskapslagar och överenskommelseförordningar, avräkning, skatteavräkning och extra anslag. `decisions/alandsdelegationen/`
- Inte här: Ålands tingsrätt (tingsrätternas domar publiceras inte), Högsta domstolens utlåtanden om landskapslagar (publiceras inte samlat). Ålandsdelegationens utlåtanden före 2007 finns i de tryckta serierna (1997–2007 som en samlings-PDF på ambetsverket.ax) och är inte uppdelade här.
- Högsta förvaltningsdomstolens och högsta domstolens avgöranden i åländska mål finns i lexifina/finland-korkein-hallinto-oikeus-caselaw och lexifina/finland-korkein-oikeus-caselaw.

## What is in it

- **Ålands förvaltningsdomstol** (the administrative court; earlier Ålands länsrätt / Ahvenanmaan lääninoikeus): 47 decisions, every Åland decision Finlex publishes except 2 protected ones.
- **Ålandsdelegationen**: 934 matters, its whole online register (2007 on): opinions on the legislative competence of
  landskapslagar and on agreement decrees, plus its financial decisions (settlement, tax settlement, extra grants).
- Not here: Ålands tingsrätt (district-court judgments are not published), the Supreme Court's opinions on Åland acts
  (not published as a set), and Ålandsdelegationen's opinions before 2007 (printed series; 1997-2007 as one compilation PDF
  on ambetsverket.ax, not split here). Appeals to KHO and KKO are in the
  finland-*-caselaw repositories.

Protected cases (a child, a family or health, identifying a private person) are left out: see `excluded.tsv`.

## Källor och licens / Sources and licence

- Finlex (www.finlex.fi), Justitieministeriet / Ministry of Justice of Finland, CC BY 4.0; retrieved 2026-11-26.
- Ålandsdelegationen, Statens ämbetsverk på Åland (www.ambetsverket.ax); myndighetens utlåtanden och beslut är fria enligt
  9 § upphovsrättslagen (404/1961) / an authority's opinions and decisions are free of copyright; retrieved 2026-11-26.

Lexifina's own work (layout, commits, tools) is CC0 1.0. See LICENSE.

## Datum och författare / Dates and authors

Commit date = the day decided, noon Helsinki (`In-force:` and `Decided:` trailers). The author is the court or body and the
decision's identifier, at an address that cannot exist. `git log --format='%ad %an' --date=short` lists them.
