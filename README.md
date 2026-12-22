# Meer woningen, minder gebouwen: Brussel vergunt vooral grote blokken

Data-artikel voor BRUZZ over vergunde nieuwbouwwoningen en renovaties in Brussel, op basis van de bouwvergunningen van Statbel.

Het artikel staat in **`bruzz.html`**: één bestand, zonder externe scripts.

## Zo wordt het artikel gemaakt

```
TF_BUILDING_PERMITS.xlsx
  └─ filter_permits.py ──► TF_BUILDING_PERMITS_gefilterd.xlsx
                             └─ vergelijk_2026.py ──► bruzz_grafieken.html (+ csv's met de uitkomsten)
bruzz_sjabloon.html + bruzz_grafieken.html
  └─ bruzz_artikel.py ──► bruzz.html
```

- **Tekst of opmaak aanpassen:** in `bruzz_sjabloon.html`, daarna `python bruzz_artikel.py`.
- **Grafieken of kaart aanpassen:** in `vergelijk_2026.py`, daarna `python vergelijk_2026.py` en `python bruzz_artikel.py`.
- `bruzz.html` en `bruzz_grafieken.html` worden overschreven: pas ze niet met de hand aan.

`vergelijk_2026.py` en `filter_permits.py` hebben pandas en openpyxl nodig (`pip install pandas openpyxl`). `bruzz_artikel.py` gebruikt alleen de standaardbibliotheek.

## Bronnen

- Statbel, bouwvergunningen (`TF_BUILDING_PERMITS.xlsx`, niet in deze repository wegens de grootte): <https://statbel.fgov.be/nl/open-data>, CC BY 4.0
- Statbel, bevolking en gebouwenpark: `gemeenten_noemers.csv`, CC BY 4.0
- Gemeentegrenzen: `gemeenten_brussel.geojson`, opendata.brussels.be, CC0
