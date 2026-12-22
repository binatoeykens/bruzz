"""Vergelijk januari-augustus 2026 met dezelfde maanden in eerdere jaren (Brussels Gewest).

Leest  TF_BUILDING_PERMITS_gefilterd.xlsx (gemaakt door filter_permits.py)
       gemeenten_brussel.geojson (grenzen van opendata.brussels.be, CC0)
       gemeenten_noemers.csv (Statbel, CC BY 4.0: inwoners op 1 januari, en woongebouwen in
       2026 = huizen + appartementsgebouwen uit het gebouwenpark, zonder handelshuizen)
       analyse.html (de tekst onderaan; [[...]] wordt vervangen door cijfers uit de data)
Maakt  brussel_jan_aug_per_jaar.csv, brussel_2026_samenvatting.csv, tests.html en
       bruzz_grafieken.html (de grafieken voor het BRUZZ-artikel, gebruikt door bruzz_artikel.py)
Let op: tests.html wordt bij elke run volledig overschreven.
"""
import json
import math
import re
from html import escape
from pathlib import Path

import pandas as pd

MAP = Path(__file__).parent
BRUSSELS_GEWEST = 4000
JAAR = 2026
LAATSTE_MAAND = 8
IJK_START, IJK_EINDE = 2016, 2025  # periode van het gemiddelde

KOLOMMEN = {
    "MS_DWELLING_RES_NEW": "Nieuwe woningen",
    "MS_APARTMENT_RES_NEW": "Nieuwe appartementen",
    "MS_SINGLE_HOUSE_RES_NEW": "Nieuwe eengezinswoningen",
    "MS_BUILDING_RES_NEW": "Nieuwe woongebouwen",
    "MS_BUILDING_RES_RENOVATION": "Woongebouwen met renovatievergunning",
}

# --- Berekening -----------------------------------------------------------
df = pd.read_excel(MAP / "TF_BUILDING_PERMITS_gefilterd.xlsx")
sel = df[(df["REFNIS"] == BRUSSELS_GEWEST) & df["CD_PERIOD"].between(1, LAATSTE_MAAND)]

# Stop bij ontbrekende maanden of lege cellen: die zouden het totaal te laag maken
recent = sel[sel["CD_YEAR"].between(IJK_START, JAAR)]
if not (recent.groupby("CD_YEAR").size() == LAATSTE_MAAND).all():
    raise SystemExit("Niet elk jaar heeft alle maanden.")
if recent[list(KOLOMMEN)].isna().any().any():
    raise SystemExit("Er zijn lege cellen in de vergeleken periode.")

per_jaar = sel.groupby("CD_YEAR")[list(KOLOMMEN)].sum(min_count=LAATSTE_MAAND)
per_jaar = per_jaar.rename(columns=KOLOMMEN).rename_axis("Jaar").astype("Int64")

nu, vorig = per_jaar.loc[JAAR], per_jaar.loc[JAAR - 1]
gemiddelde = per_jaar.loc[IJK_START:IJK_EINDE].astype(float).mean()
samenvatting = pd.DataFrame({
    f"{JAAR - 1}": vorig,
    f"{JAAR}": nu,
    f"Verschil met {JAAR - 1} (%)": ((nu / vorig - 1) * 100).astype(float).round(1),
    f"Gemiddelde {IJK_START}-{IJK_EINDE}": gemiddelde.round(1),
    "Verschil met gemiddelde (%)": ((nu / gemiddelde - 1) * 100).astype(float).round(1),
}).rename_axis("Indicator (januari-augustus)")

# Puntkomma en decimale komma, zodat Belgische Excel ze meteen goed opent
csv = dict(sep=";", decimal=",", encoding="utf-8-sig")
per_jaar.to_csv(MAP / "brussel_jan_aug_per_jaar.csv", **csv)
samenvatting.to_csv(MAP / "brussel_2026_samenvatting.csv", **csv)


# --- Pagina ---------------------------------------------------------------
def getal(x):
    return f"{math.floor(float(x) + 0.5):,}".replace(",", ".")


def opsomming(namen):
    return namen[0] if len(namen) == 1 else ", ".join(namen[:-1]) + " en " + namen[-1]


def mooi(ruw):
    return escape(ruw.title().replace("-Ten-", "-ten-"))


def noot(kolom):
    """Waarschuwing als gemeenten maanden missen en niet optellen tot het gewest."""
    g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
           & df["CD_PERIOD"].between(1, LAATSTE_MAAND) & df["CD_YEAR"].between(IJK_START, JAAR)]
    leeg = g[g[kolom].isna()]
    if leeg.empty:
        return ""
    delen = []
    for jaar, rijen in leeg.groupby("CD_YEAR"):
        namen = sorted(mooi(n) for n in rijen["REFNIS_NL"].unique())
        som = g.loc[g["CD_YEAR"] == jaar, kolom].sum()
        gewest = sel.loc[sel["CD_YEAR"] == jaar, kolom].sum()
        delen.append(f"In {jaar} ontbreken maanden voor {opsomming(namen)}: de gemeenten tellen samen op "
                     f"tot {getal(som)}, het gewestcijfer is {getal(gewest)}.")
    return f'<p class="sub noot"><b>Onvolledige gegevens.</b> {" ".join(delen)}</p>'


def grafiek(kolom, titel, stap):
    bron = next(k for k, naam in KOLOMMEN.items() if naam == kolom)
    reeks = per_jaar.loc[IJK_START:JAAR, kolom].astype(int)
    gem = gemiddelde[kolom]
    top = math.ceil(reeks.max() * 1.05 / stap) * stap
    raster = "".join(
        f'<div class="grid" style="bottom:{v / top * 100:.3f}%"><span>{getal(v)}</span></div>'
        for v in range(0, top + 1, stap)
    )
    staven = ""
    for jaar, w in reeks.items():
        label = f"<b>{getal(w)}</b>" if jaar in (JAAR, reeks.idxmax()) else ""
        staven += (
            f'<div class="col{" nu" if jaar == JAAR else ""}" tabindex="0" role="img" '
            f'aria-label="{jaar}: {getal(w)}" data-jaar="{jaar}" data-waarde="{getal(w)}" '
            f'data-gem="{getal(gem)}"><div class="bar" style="height:{w / top * 100:.3f}%">{label}</div>'
            f'<span class="jaar"><i>{str(jaar)[:2]}</i>{str(jaar)[2:]}</span></div>'
        )
    rijen = "".join(f"<tr><th scope='row'>{j}</th><td>{getal(w)}</td></tr>" for j, w in reeks.items())
    return f"""
<section>
  <h2>{escape(titel)}</h2>
  <p class="sub">Januari-augustus van elk jaar, Brussels Gewest</p>
  <div class="plot">{raster}
    <div class="gem" style="bottom:{gem / top * 100:.3f}%"><span>Gemiddeld<br>{getal(gem)}</span></div>
    <div class="cols">{staven}</div>
  </div>
  {noot(bron)}
  <details><summary>Bekijk als tabel</summary>
    <table><thead><tr><th scope="col">Jaar</th><th scope="col">Aantal</th></tr></thead>
    <tbody>{rijen}<tr><th scope="row">Gemiddelde {IJK_START}-{IJK_EINDE}</th><td>{getal(gem)}</td></tr></tbody></table>
  </details>
</section>"""


MAANDEN_VOLUIT = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
                  "september", "oktober", "november", "december"]
STANDAARD_GEMEENTE = 21004  # Brussel-Stad is aangeduid als de kaart verschijnt
MAANDEN = ["jan", "feb", "maa", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]


def voortschrijdend(kolom, titel, stap, laagste=(), hoogste=()):
    """Lijn per maand: het gemiddelde aantal per maand over de twaalf maanden tot en met die maand."""
    g = df[(df["REFNIS"] == BRUSSELS_GEWEST) & df["CD_PERIOD"].between(1, 12)]
    reeks = g.set_index(["CD_YEAR", "CD_PERIOD"])[kolom].sort_index()
    if reeks.loc[IJK_START - 1:].isna().any():
        raise SystemExit("Er zijn lege maanden voor het voortschrijdend gemiddelde.")
    gem12 = reeks.rolling(12).mean().loc[IJK_START:]
    sleutels = list(gem12.index)
    n = len(sleutels)
    top = math.ceil(gem12.max() * 1.15 / stap) * stap  # ruimte voor de notitie boven de piek
    tien = reeks.iloc[-120:]  # gemiddelde van de voorbije tien jaar (120 maanden)
    (tj0, tm0), (tj1, tm1) = tien.index[0], tien.index[-1]

    def x(i):
        return (i + 0.5) / n * 100

    # Notities: laagste of hoogste punt in een bepaald jaar, en het laatste punt
    keuzes = [(gem12.loc[j].idxmin(), j, "onder") for j in laagste]
    keuzes += [(gem12.loc[j].idxmax(), j, "boven") for j in hoogste]
    keuzes = [((j, m), plaats) for m, j, plaats in keuzes] + [(sleutels[-1], "boven rechts")]
    notities = stippen = ""
    for (j, m), plaats in keuzes:
        i, v = sleutels.index((j, m)), gem12[(j, m)]
        y = v / top * 100
        stijl = f"left:{x(i):.3f}%;" + (f"top:{100 - y:.3f}%" if plaats == "onder" else f"bottom:{y:.3f}%")
        notities += f'<div class="notitie {plaats}" data-maand="{j}-{m}" style="{stijl}"><b>{getal(v)}</b>{MAANDEN[m - 1]} {j}</div>'
        stippen += f'<path class="stip" data-maand="{j}-{m}" d="M{x(i):.3f} {100 - y:.3f}h0"/>'

    punten = [f"{x(i):.3f} {100 - v / top * 100:.3f}" for i, v in enumerate(gem12)]
    raster = "".join(
        f'<div class="grid" style="bottom:{v / top * 100:.3f}%"><span>{getal(v)}</span></div>'
        for v in range(0, top + 1, stap))
    assen = "".join(
        f'<span class="jaar" style="left:{x(i):.3f}%"><i>{str(j)[:2]}</i>{str(j)[2:]}</span>'
        for i, (j, m) in enumerate(sleutels) if m == 1)

    def periode(i):
        (j0, m0), (j1, m1) = reeks.index[reeks.index.get_loc(sleutels[i]) - 11], sleutels[i]
        return f"{MAANDEN[m0 - 1]} {j0} - {MAANDEN[m1 - 1]} {j1}"

    tips = escape(json.dumps([
        f"{getal(v)} per maand|Gemiddelde {periode(i)}|In {MAANDEN[m - 1]} {j} zelf: {getal(reeks[(j, m)])}"
        for i, ((j, m), v) in enumerate(gem12.items())], ensure_ascii=False))
    tabel = gem12.unstack()
    rijen = "".join(f'<tr><th scope="row">{j}</th>' + "".join(
        f"<td>{'' if pd.isna(v) else getal(v)}</td>" for v in rij) + "</tr>" for j, rij in tabel.iterrows())
    laatste = sleutels[-1]
    return f"""
<section>
  <h2>{escape(titel)}</h2>
  <p class="sub">Gemiddeld aantal per maand over de voorbije twaalf maanden, Brussels Gewest. Laatste maand: {MAANDEN[laatste[1] - 1]} {laatste[0]}, {getal(gem12.iloc[-1])} per maand.</p>
  <div class="plot lijn maand" data-eerste="{sleutels[0][0]}-{sleutels[0][1]}" data-tips="{tips}">{raster}
    <div class="kruis" hidden></div>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M{"L".join(punten)}"/>{stippen}</svg>
    <div class="gem" style="bottom:{tien.mean() / top * 100:.3f}%"><span>Gemiddelde 10 jaar: {getal(tien.mean())}</span></div>
    {notities}
    {assen}
  </div>
  <p class="sub">Elk punt is het gemiddelde van die maand en de elf maanden ervoor. Zo vallen toevallige pieken van grote projecten minder op en tellen alle maanden van het jaar mee. De stippellijn is het gemiddelde per maand over de voorbije tien jaar ({MAANDEN[tm0 - 1]} {tj0}-{MAANDEN[tm1 - 1]} {tj1}).</p>
  <details><summary>Bekijk als tabel</summary><div class="scroll">
    <table><thead><tr><th scope="col">Jaar</th>{"".join(f'<th scope="col">{m}</th>' for m in MAANDEN)}</tr></thead>
    <tbody>{rijen}</tbody></table></div>
  </details>
</section>"""


KORTE_NAAM = {"Brussel": "Brussel-Stad", "Sint-Agatha-Berchem": "Berchem", "Sint-Jans-Molenbeek": "Molenbeek",
              "Sint-Joost-ten-Node": "St-Joost", "Sint-Gillis": "St-Gillis", "Watermaal-Bosvoorde": "Watermaal-B.",
              "Sint-Lambrechts-Woluwe": "St-L-Woluwe", "Sint-Pieters-Woluwe": "St-P-Woluwe"}
HERSTEL_KLASSEN = [(0, "geen"), (1, "1–99"), (100, "100–499"), (500, "500 of meer")]


def nightingale(kolom, titel, drempel=5):
    """Nightingale-grafiek (roos): elke gemeente een punt met dezelfde hoek. De oppervlakte is evenredig
    met het aantal woningen (straal = wortel), anders lijken grote gemeenten veel groter dan ze zijn.
    Kleuren en klassen zoals de herstelkaart. Gemeenten onder de drempel worden samengenomen."""
    sleutels = [((JAAR - 1) if m > LAATSTE_MAAND else JAAR, m) for m in
                list(range(LAATSTE_MAAND + 1, 13)) + list(range(1, LAATSTE_MAAND + 1))]
    (j0, m0), (j1, m1) = sleutels[0], sleutels[-1]
    g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
           & df["CD_PERIOD"].between(1, 12)].set_index(["CD_YEAR", "CD_PERIOD"])
    g = g[g.index.isin(sleutels)]
    per = g.groupby("REFNIS_NL").agg(won=(kolom, "sum"), geb=("MS_BUILDING_RES_NEW", "sum"),
                                     bekend=(kolom, lambda x: x.notna().sum()))
    per["leeg"] = len(sleutels) - per["bekend"]
    per = per.sort_values("won", ascending=False)

    def naam(ruw):
        n = "Brussel-Stad" if ruw == "BRUSSEL" else mooi(ruw)
        return n, KORTE_NAAM.get(mooi(ruw), n)

    stukken = []  # (korte naam, volledige naam, woningen, gebouwen, ontbreekt er iets, uitleg)
    for ruw, r in per[per.won >= drempel].iterrows():
        vol, kort = naam(ruw)
        extra = f"Voor {int(r.leeg)} van de 12 maanden ontbreken cijfers" if r.leeg else ""
        stukken.append((kort, vol, int(r.won), int(r.geb), r.leeg > 0, extra))
    klein = per[per.won < drempel]
    if not klein.empty:
        namen = [naam(n)[1] for n in klein.index]
        stukken.append((f"{len(klein)} kleine gemeenten", f"{len(klein)} gemeenten met minder dan {drempel}",
                        int(klein.won.sum()), int(klein.geb.sum()), bool((klein.leeg > 0).any()),
                        ", ".join(f"{n}: {getal(w)}" for n, w in zip(namen, klein.won))))
    top = stukken[0][2]
    VAK = 1.62  # het vierkant loopt van -VAK tot VAK, de roos heeft straal 1

    def punt(r, a):
        return r * math.sin(a), -r * math.cos(a)

    def klasse(w):
        return f"h{max(i for i, (grens, _) in enumerate(HERSTEL_KLASSEN) if w >= grens)}"

    hoek = 2 * math.pi / len(stukken)
    vormen = labels = ""
    for i, (kort, vol, won, geb, plus, extra) in enumerate(stukken):
        a0, a1 = i * hoek, (i + 1) * hoek
        r = math.sqrt(won / top)
        (x0, y0), (x1, y1) = punt(r, a0), punt(r, a1)
        label = f"{getal(won)}{'+' if plus else ''}"
        tip = escape(f"{label}|{vol}|{getal(geb)} {'gebouw' if geb == 1 else 'gebouwen'}"
                     + (f"|{extra}" if extra else ""), quote=True)
        vormen += (f'<path class="{klasse(won)}" data-tip="{tip}" '
                   f'd="M0 0L{x0:.4f} {y0:.4f}A{r:.4f} {r:.4f} 0 0 1 {x1:.4f} {y1:.4f}Z"/>')
        am = (a0 + a1) / 2
        lx, ly = punt(1.09, am)
        s, c = math.sin(am), math.cos(am)
        uitlijn = "rechts" if s > 0.2 else "links" if s < -0.2 else "midden"
        if c > 0.75:  # bovenaan: label boven het punt, zodat het de punt niet raakt
            uitlijn += " hoog"
        elif c < -0.75:  # onderaan: label onder het punt
            uitlijn += " laag"
        labels += (f'<span class="{uitlijn}" style="left:{(lx + VAK) / (2 * VAK) * 100:.2f}%;'
                   f'top:{(ly + VAK) / (2 * VAK) * 100:.2f}%"><i>{escape(kort)}</i><b>{label}</b></span>')
    ringen = ""
    for v in (100, 250, 500):
        r = math.sqrt(v / top)
        lx, ly = punt(r, -0.12)
        ringen += f'<circle r="{r:.4f}"/>'
        labels += (f'<span class="ring" style="left:{(lx + VAK) / (2 * VAK) * 100:.2f}%;'
                   f'top:{(ly + VAK) / (2 * VAK) * 100:.2f}%">{v}</span>')
    sleutel = "".join(f'<span><i class="h{i}"></i>{n}</span>' for i, (_, n) in enumerate(HERSTEL_KLASSEN))
    rijen = "".join(f"<tr><th scope='row'>{escape(vol)}</th><td>{getal(won)}{'+' if plus else ''}</td><td>{getal(geb)}</td></tr>"
                    for _, vol, won, geb, plus, _ in stukken)
    return f"""
<section class="nightingale">
  <style>
    .nightingale {{ --h0:#efefef; --h1:#ffbfcc; --h2:#ff7295; --h3:#e00043; }}
    .nightingale .h0 {{ fill:var(--h0); background:var(--h0); }}
    .nightingale .h1 {{ fill:var(--h1); background:var(--h1); }}
    .nightingale .h2 {{ fill:var(--h2); background:var(--h2); }}
    .nightingale .h3 {{ fill:var(--h3); background:var(--h3); }}
    .nightingale .roos {{ position:relative; aspect-ratio:1; max-width:520px; margin:8px auto 4px; }}
    .nightingale svg path {{ stroke:#fff; stroke-width:2px; cursor:pointer; }}
    .nightingale svg path:hover {{ filter:brightness(.9); }}
    .nightingale svg circle {{ fill:none; stroke:rgba(0,0,0,.28); stroke-width:1px; stroke-dasharray:3 3; vector-effect:non-scaling-stroke; pointer-events:none; }}
    .nightingale .roos span {{ position:absolute; transform:translate(-50%,-50%); white-space:nowrap; line-height:1.15; text-align:center; pointer-events:none; }}
    .nightingale .roos span.rechts {{ transform:translate(0,-50%); text-align:left; }}
    .nightingale .roos span.links {{ transform:translate(-100%,-50%); text-align:right; }}
    .nightingale .roos span.rechts.hoog {{ transform:translate(0,-100%); }}
    .nightingale .roos span.links.hoog {{ transform:translate(-100%,-100%); }}
    .nightingale .roos span.midden.hoog {{ transform:translate(-50%,-100%); }}
    .nightingale .roos span.rechts.laag {{ transform:translate(0,0); }}
    .nightingale .roos span.links.laag {{ transform:translate(-100%,0); }}
    .nightingale .roos span.midden.laag {{ transform:translate(-50%,0); }}
    .nightingale .roos i {{ display:block; font-style:normal; font-size:11px; color:var(--inkt2); }}
    .nightingale .roos b {{ font-size:13px; }}
    .nightingale .roos .ring {{ font-size:10px; color:var(--inkt2); text-shadow:0 0 2px #fff, 0 0 3px #fff; }}
    .nightingale .legende {{ display:flex; flex-wrap:wrap; gap:4px 16px; font-size:.8125rem; color:var(--inkt2); }}
    .nightingale .legende span {{ display:flex; align-items:center; gap:6px; }}
    .nightingale .legende i {{ width:14px; height:14px; border-radius:3px; }}
  </style>
  <h2>{escape(titel)}</h2>
  <p class="sub">Vergunde nieuwbouwwoningen per gemeente, {MAANDEN_VOLUIT[m0 - 1]} {j0} – {MAANDEN_VOLUIT[m1 - 1]} {j1}. De oppervlakte van elk stuk is evenredig met het aantal woningen; de stippellijnen tonen 100, 250 en 500 woningen. Gemeenten met minder dan {drempel} woningen zijn samengenomen.</p>
  <div class="roos">
    <svg viewBox="{-VAK} {-VAK} {2 * VAK} {2 * VAK}" aria-hidden="true">{vormen}{ringen}</svg>{labels}
  </div>
  <div class="legende">{sleutel}<span><b>+</b>&nbsp;maanden ontbreken, het cijfer is een ondergrens</span></div>
  <details><summary>Bekijk als tabel</summary><div class="scroll">
    <table><thead><tr><th scope="col">Gemeente</th><th scope="col">Woningen</th><th scope="col">Gebouwen</th></tr></thead><tbody>{rijen}</tbody></table></div>
  </details>
  <script>
    for (const stuk of document.currentScript.closest(".nightingale").querySelectorAll("path[data-tip]")) {{
      stuk.addEventListener("pointermove", e => toonTekst(stuk.dataset.tip, e.clientX, e.clientY - 10));
      stuk.addEventListener("pointerleave", () => weg());
    }}
  </script>
</section>"""


def gemeente_paden():
    """Het SVG-pad van elke gemeente, per refnis (in de volgorde van GEO)."""
    paden = {}
    for f in GEO:
        d = ""
        for vlak in f["geometry"]["coordinates"]:
            punten = [tuple(round(c) for c in op_kaart(*q)) for q in vlak[0]]
            punten = [q for i, q in enumerate(punten) if i == 0 or q != punten[i - 1]]
            d += "M" + "L".join(f"{x} {y}" for x, y in punten) + "Z"
        paden[f["properties"]["refnis"]] = d
    return paden


def klikkaart(kaart_id, titel, gemeenten, kleuren, legende, onder, tabel_kop, tabel_rijen,
              contour_kleur="#efc7d0", gearceerd=None, namen_altijd=False, schaal=None):
    """Kaart van de 19 gemeenten zoals in het BRUZZ-artikel: klik of tik op een gemeente voor de uitleg in het vak
    eronder, met keuzelijst op touchscreens en vergevingsgezind tikken.
    gemeenten: {refnis: dict(klasse=int, label=str of None, donker='' / 'donker' / 'donker-blauw', aria=str, uitleg=html)}
    kleuren: kleur per klasse (h0, h1, ...); legende: [(klasse, tekst)]; gearceerd: klasse die gearceerd wordt."""
    paden = gemeente_paden()
    vormen = labels = ""
    data, opties = {}, []
    for f in GEO:
        eig = f["properties"]
        g = gemeenten[eig["refnis"]]
        naam = "Brussel-Stad" if eig["naam"] == "Brussel" else eig["naam"]
        kort = KORTE_NAAM.get(eig["naam"], eig["naam"])
        vormen += (f'<path class="h{g["klasse"]}" d="{paden[eig["refnis"]]}" data-id="{eig["refnis"]}" tabindex="0" role="button" '
                   f'aria-label="{escape(naam)}: {escape(g["aria"])}"/>')
        if g.get("label"):
            x, y = op_kaart(*eig["label"])
            # Naam alleen tonen als hij past bij een kaart van 340px breed
            past = namen_altijd or len(kort) * 6.3 < eig["label_breedte_km"] / 111.2 * _schaal / KAART_B * 340
            labels += (f'<span class="h{g["klasse"]}{" " + g["donker"] if g.get("donker") else ""}" data-id="{eig["refnis"]}" '
                       f'style="left:{x / KAART_B * 100:.2f}%;top:{y / KAART_H * 100:.2f}%">'
                       f'{f"<i>{escape(kort)}</i>" if past else ""}<b>{g["label"]}</b></span>')
        data[eig["refnis"]] = g["uitleg"]
        opties.append((naam, eig["refnis"]))
    sleutel = "".join(f'<span><i class="h{k}"></i>{n}</span>' for k, n in legende)
    if schaal:  # glijdende schaal: alle klassen als één balk, met alleen de twee uitersten als tekst
        klassen, links, rechts = schaal
        sleutel = (f'<div class="schaal"><div class="balk">{"".join(f"<i class=h{k}></i>" for k in klassen)}</div>'
                   f'<div class="uitersten"><span>{links}</span><span>{rechts}</span></div></div>' + sleutel)
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    # Zachte buitencontour onder de gemeenten: de lichtste kleur valt anders weg tegen de witte pagina
    contour = '<g class="contour" aria-hidden="true">' + "".join(f'<path d="{d}"/>' for d in paden.values()) + "</g>"
    keuzelijst = "".join(f'<option value="{r}">{escape(n)}</option>' for n, r in sorted(opties))
    # Kleuren alleen op de vlakken en de legende: de namen op de kaart houden een doorzichtige achtergrond
    kleur_css = "\n".join(f"    #{kaart_id} svg .h{i} {{ fill:{k}; }} #{kaart_id} .legende .h{i} {{ background:{k}; }}"
                          for i, k in enumerate(kleuren))
    kleur_css += f"\n    #{kaart_id} svg .contour path {{ stroke:{contour_kleur}; }}"
    defs = ""
    if gearceerd is not None:
        defs = (f'<defs><pattern id="{kaart_id}-arcering" patternUnits="userSpaceOnUse" width="22" height="22" patternTransform="rotate(45)">'
                '<rect width="22" height="22" fill="#fff"/><rect width="5" height="22" fill="#c4c4c4"/></pattern></defs>')
        kleur_css += (f"\n    #{kaart_id} svg path.h{gearceerd} {{ fill:url(#{kaart_id}-arcering); }}"
                      f"\n    #{kaart_id} .legende .h{gearceerd} {{ background:repeating-linear-gradient(45deg, #bdbdbd 0 1.5px, #fff 1.5px 4px); box-shadow:inset 0 0 0 1px #d6d6d6; }}")
    # Alleen de opmaak meegeven die deze kaart gebruikt
    extra_css = ""
    if any(g.get("donker") == "donker-blauw" for g in gemeenten.values()):
        extra_css += "\n    .herstelkaart .land span.donker-blauw { color:#fff; text-shadow:0 0 2px #0d2c55, 0 0 3px #0d2c55; }"
    if schaal:
        extra_css += """
    .herstelkaart .legende .schaal { flex-basis:100%; max-width:360px; }
    .herstelkaart .legende .schaal .balk { display:flex; height:12px; border-radius:3px; overflow:hidden; }
    .herstelkaart .legende .schaal .balk i { flex:1; width:auto; height:auto; border-radius:0; }
    .herstelkaart .legende .schaal .uitersten { display:flex; justify-content:space-between; margin-top:4px; }"""
    return f"""
<section class="herstelkaart" id="{kaart_id}">
  <style>
{kleur_css}
    .herstelkaart svg .contour path {{ fill:none; stroke-width:3px; pointer-events:none; cursor:default; }}
    .herstelkaart .land {{ position:relative; width:85%; margin:32px auto 32px; }}  /* hoogstens 85% breed */
    .herstelkaart svg {{ position:static; display:block; width:100%; height:auto; overflow:visible; }}
    .herstelkaart svg path {{ stroke:rgba(255,255,255,.55); stroke-width:1px; vector-effect:non-scaling-stroke; stroke-linejoin:round; cursor:pointer; outline:none; }}
    .herstelkaart svg path:hover {{ filter:brightness(.92); }}
    .herstelkaart svg path.gekozen {{ stroke:#5c0016; stroke-width:1px; }}
    .herstelkaart .land span {{ position:absolute; transform:translate(-50%,-50%); background:none; pointer-events:none; text-align:center; line-height:1.1; white-space:nowrap; color:#000;
      text-shadow:0 0 2px #fff, 0 0 3px #fff, 0 0 4px #fff; }}
    .herstelkaart .land span.donker {{ color:#fff; text-shadow:0 0 2px #7a001b, 0 0 3px #7a001b; }}{extra_css}
    .herstelkaart .land i {{ display:block; font-style:normal; font-size:11px; }}
    .herstelkaart .land b {{ font:900 15px/1.1 var(--slab, system-ui); }}
    /* Keuzelijst boven de kaart: werkt als titeltje. Alleen op touchscreens, waar kleine gemeenten moeilijk te raken zijn;
       met een muis lukt klikken wel en volstaat de kaart. */
    .herstelkaart select.kies {{ display:block; width:100%; margin:12px 0 0; font:400 16px/1.3 var(--sans, sans-serif); color:#000;
      padding:10px 12px; border:1px solid #bdbdbd; border-radius:4px; background:#fff; }}
    .herstelkaart select.kies:focus-visible {{ outline:2px solid #c3002b; outline-offset:1px; }}
    .herstelkaart .muis {{ display:none; }}
    @media (hover:hover) and (pointer:fine) {{
      .herstelkaart select.kies, .herstelkaart .aanraak {{ display:none; }}
      .herstelkaart .muis {{ display:inline; }}
    }}
    .herstelkaart .info {{ background:var(--roze-licht, #ffe5ea); padding:12px 16px; font-size:16px; line-height:1.4; min-height:3.2em;
      scroll-margin:120px 0 84px; }}  /* vrij van de vaste kopbalk en de appbalk onderaan bij het scrollen */
    .herstelkaart .legende {{ display:flex; flex-wrap:wrap; gap:4px 16px; margin-top:12px; font-size:14px; color:rgba(0,0,0,.6); }}
    .herstelkaart .legende span {{ display:flex; align-items:center; gap:6px; }}
    .herstelkaart .legende i {{ width:14px; height:14px; border-radius:3px; }}
    @media (min-width:700px) {{  /* desktop: meer witruimte en een kleinere kaart */
      .herstelkaart {{ margin:64px 0; }}
      .herstelkaart .land {{ max-width:460px; margin:44px auto 44px; }}
      .herstelkaart .info {{ max-width:580px; margin-left:auto; margin-right:auto; box-sizing:border-box; }}  /* iets breder dan de kaart */
    }}
    /* Lage schermen (kleine laptop, ingezoomd venster): de kaart krimpt mee met de schermhoogte,
       zodat kaart en infovak samen in beeld passen. */
    @media (min-width:700px) and (max-height:900px) {{
      .herstelkaart .land {{ max-width:clamp(260px, calc(100svh - 360px), 460px); }}
      .herstelkaart .info {{ max-width:clamp(380px, calc(100svh - 240px), 580px); }}
      .herstelkaart .land {{ margin:24px auto 20px; }}
    }}
    /* Brede maar lage schermen (laptop): kaart links, infoblok rechts, zodat de kaart zo hoog mag als het scherm toelaat.
       Titel bovenaan en legende, noot en bron onderaan blijven over de volle breedte. */
    @media (min-width:1024px) and (max-height:819px) {{
      .herstelkaart {{ --breed:min(920px, calc(100vw - 240px)); margin-inline:calc((100% - var(--breed)) / 2);
        display:grid; grid-template-columns:minmax(0,1fr) 260px; column-gap:40px;
        grid-template-rows:auto auto auto 1fr auto 1fr auto auto auto; }}
      .herstelkaart > h2, .herstelkaart h2 + .sub, .herstelkaart select.kies {{ grid-column:1 / -1; }}
      .herstelkaart .land {{ grid-column:1; grid-row:4 / 7; align-self:center; width:100%;
        max-width:clamp(300px, calc(100svh - 230px), 560px); margin:20px auto; }}
      .herstelkaart .info {{ grid-column:2; grid-row:5; max-width:none; margin:0; }}
      .herstelkaart .legende {{ grid-column:1 / -1; grid-row:7; }}
      .herstelkaart .legende + .sub {{ grid-column:1 / -1; grid-row:8; }}
      .herstelkaart .bron {{ grid-column:1 / -1; grid-row:9; }}
      /* Titel, ondertitel, legende, noot en bron blijven op de breedte van de artikeltekst */
      .herstelkaart > h2, .herstelkaart h2 + .sub, .herstelkaart select.kies, .herstelkaart .legende,
      .herstelkaart .legende + .sub, .herstelkaart .bron {{ width:100%; max-width:640px; justify-self:center; }}
    }}
  </style>
  <h2>{escape(titel)}</h2>
  <p class="sub"><span class="aanraak">Tik op een gemeente voor meer info of kies jouw gemeente uit de lijst.</span><span class="muis">Klik op een gemeente voor meer info.</span></p>
  <select class="kies" aria-label="Kies een gemeente">{keuzelijst}</select>
  <div class="land">
    <svg viewBox="0 0 {KAART_B} {KAART_H}">{defs}{contour}{vormen}</svg>{labels}
  </div>
  <p class="info" aria-live="polite"></p>
  <div class="legende">{sleutel}</div>
  <p class="sub">{onder}</p>
  <details><summary>Cijfers per gemeente als tabel</summary><div class="scroll">
    <table><thead><tr>{"".join(f'<th scope="col">{k}</th>' for k in tabel_kop)}</tr></thead>
    <tbody>{tabel_rijen}</tbody></table></div>
  </details>
  <script type="application/json" class="uitleg">{blob}</script>
  <script>
    (() => {{
      const sectie = document.currentScript.closest(".herstelkaart"), svg = sectie.querySelector("svg");
      const uitleg = JSON.parse(sectie.querySelector(".uitleg").textContent), info = sectie.querySelector(".info");
      const lijst = sectie.querySelector("select"), vlakken = [...svg.querySelectorAll("path[data-id]")];
      const rustig = matchMedia("(prefers-reduced-motion:reduce)");
      function kies(vlak, toon = true) {{
        svg.querySelector(".gekozen")?.classList.remove("gekozen");
        vlak.classList.add("gekozen");
        svg.append(vlak);  // bovenaan, zodat de rand helemaal zichtbaar is
        info.innerHTML = uitleg[vlak.dataset.id];
        lijst.value = vlak.dataset.id;
        // Staat het infovak buiten beeld? Scroll dan net genoeg om het te tonen.
        if (toon) info.scrollIntoView({{ block:"nearest", behavior: rustig.matches ? "auto" : "smooth" }});
      }}
      lijst.addEventListener("change", () => kies(svg.querySelector(`[data-id="${{lijst.value}}"]`)));
      // Vergevingsgezind tikken: kleine gemeenten zijn op een telefoon kleiner dan een vingertop (44 px).
      // Elke kleine gemeente krijgt een onzichtbare rand erbij: de helft van wat ze tekortkomt, hoogstens
      // MAX_RAND pixels. Zo wordt Koekelberg ongeveer anderhalf keer zo makkelijk raak, terwijl de buren
      // (Molenbeek, Jette) bereikbaar blijven. Tik je in een kleine gemeente, dan wint die altijd.
      const VINGER = 44, MAX_RAND = 8;
      const vorm = new Map(vlakken.map(v => {{
        const b = v.getBBox(), lengte = v.getTotalLength(), punten = [];
        for (let l = 0; l <= lengte; l += 2) punten.push(v.getPointAtLength(l));
        return [v, {{ maat: Math.sqrt(b.width * b.height), punten }}];
      }}));
      svg.addEventListener("click", e => {{
        const ctm = svg.getScreenCTM(), schaal = ctm.a;  // schermpixels per kaarteenheid
        const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
        const rand = v => Math.min(MAX_RAND, Math.max(0, (VINGER - vorm.get(v).maat * schaal) / 2)) / schaal;
        const binnen = vlakken.find(v => v.isPointInFill(p));
        if (binnen && rand(binnen) > 0) return kies(binnen);
        let beste = null, afstand = Infinity;
        for (const v of vlakken) {{
          const r = rand(v);
          if (v === binnen || !r) continue;
          for (const q of vorm.get(v).punten) {{
            const d = Math.hypot(q.x - p.x, q.y - p.y);
            if (d < r && d < afstand) {{ afstand = d; beste = v; }}
          }}
        }}
        if (beste || binnen) kies(beste || binnen);
      }});
      for (const vlak of vlakken)
        vlak.addEventListener("keydown", e => {{ if (e.key === "Enter" || e.key === " ") {{ e.preventDefault(); kies(vlak); }} }});
      kies(svg.querySelector('[data-id="{STANDAARD_GEMEENTE}"]'), false);
    }})();
  </script>
</section>"""


def herstelkaart(kolom, titel, cijfers=3):
    """Kaart van de 19 gemeenten: vergunde woningen in de voorbije twaalf maanden, in vier rode klassen.
    Tik op een gemeente voor de uitleg. '+' betekent dat er maanden ontbreken (het cijfer is een ondergrens)."""
    sleutels = [((JAAR - 1) if m > LAATSTE_MAAND else JAAR, m) for m in
                list(range(LAATSTE_MAAND + 1, 13)) + list(range(1, LAATSTE_MAAND + 1))]
    (j0, m0), (j1, m1) = sleutels[0], sleutels[-1]
    gewest = df[df["REFNIS"] == BRUSSELS_GEWEST].set_index(["CD_YEAR", "CD_PERIOD"]).loc[sleutels, kolom]
    if gewest.isna().any():
        raise SystemExit("Het gewestcijfer mist maanden voor de kaart.")
    g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
           & df["CD_PERIOD"].between(1, 12)].set_index(["CD_YEAR", "CD_PERIOD"])
    g = g[g.index.isin(sleutels)]
    per = g.groupby("REFNIS_NL").agg(won=(kolom, "sum"), geb=("MS_BUILDING_RES_NEW", "sum"),
                                     bekend=(kolom, lambda x: x.notna().sum()))
    per["leeg"] = len(sleutels) - per["bekend"]

    def klasse(w):
        return max(i for i, (grens, _) in enumerate(HERSTEL_KLASSEN) if w >= grens)

    # Alleen de grootste gemeenten krijgen naam en cijfer op de kaart; de rest staat in het uitlegvak en de tabel
    met_cijfer = set(per.sort_values("won", ascending=False).index[:cijfers])
    gemeenten = {}
    for f in GEO:
        eig = f["properties"]
        rij = per.loc[eig["naam"].upper()]
        naam = "Brussel-Stad" if eig["naam"] == "Brussel" else eig["naam"]
        won, geb, leeg = int(rij.won), int(rij.geb), int(rij.leeg)
        label = f"{getal(won)}{'+' if leeg else ''}"
        uitleg = f"<b>{escape(naam)}</b>: "
        if won == 0:
            uitleg += "geen nieuwe woningen vergund."
        else:
            uitleg += (f"{getal(won)} {'woning' if won == 1 else 'woningen'} in {getal(geb)} "
                       f"{'gebouw' if geb == 1 else 'gebouwen'}.")
        if leeg:
            uitleg += (f" Voor {leeg} van de 12 maanden ontbreken cijfers: het werkelijke aantal kan hoger liggen.")
        gemeenten[eig["refnis"]] = dict(klasse=klasse(won), label=label if eig["naam"].upper() in met_cijfer else None,
                                        donker="donker" if klasse(won) == 3 else "", aria=f"{label} woningen", uitleg=uitleg)
    som, totaal = int(per.won.sum()), int(gewest.sum())
    missen = per[per.leeg > 0]
    rijen = "".join(
        f"<tr><th scope='row'>{'Brussel-Stad' if r == 'BRUSSEL' else mooi(r)}</th><td>{getal(v.won)}</td>"
        f"<td>{getal(v.geb)}</td><td>{int(v.leeg) or ''}</td></tr>"
        for r, v in per.sort_values("won", ascending=False).iterrows())
    # Drie stappen roze; 'geen' is lichtgrijs
    return klikkaart("kaart-nieuwbouw", titel, gemeenten, ["#efefef", "#ffbfcc", "#ff7295", "#e00043"],
                     [(i, n) for i, (_, n) in enumerate(HERSTEL_KLASSEN)],
                     f"Vergunde nieuwbouwwoningen per gemeente, {MAANDEN_VOLUIT[m0 - 1]} {j0} – {MAANDEN_VOLUIT[m1 - 1]} {j1}. "
                     f"De gemeenten tellen samen {getal(som)} woningen, het gewestcijfer is {getal(totaal)}: "
                     f"voor {len(missen)} gemeenten ontbreken maanden.",
                     ["Gemeente", "Woningen", "Gebouwen", "Ontbrekende maanden"], rijen)


def verschilkaart_procent(kolom, titel, wat="woongebouwen met een renovatievergunning", dalers=1, stijgers=2, klein=20):
    """Klikkaart: verandering in procent, voorbije twaalf maanden tegenover de twaalf maanden ervoor.
    Elke maand wordt vergeleken met dezelfde maand een jaar eerder; alleen maanden die in beide periodes bekend
    zijn, tellen mee. Minder dan zes vergelijkbare maanden: te weinig gegevens (gearceerd).
    Rood = daling (de roodtinten van het BRUZZ-artikel), blauw = stijging."""
    nu, vorig = twaalf_maanden(JAAR), twaalf_maanden(JAAR - 1)
    oud, nieuw = per_periode(kolom, vorig), per_periode(kolom, nu)
    samen = oud.notna() & nieuw.notna()
    grenzen = [-50, -20, -5, 5, 20, 50]
    kleuren = ["#e00043", "#ff7295", "#ffbfcc", "#efefef", "#cce3fd", "#6aabf1", "#2370cd", "#ffffff"]
    namen = ["−50% of sterker", "−50 tot −20%", "−20 tot −5%", "−5 tot +5%", "+5 tot +20%", "+20 tot +50%", "+50% of meer",
             "te weinig gegevens"]
    ONBEKEND = 7
    rijen_data = {}
    for ruw in nieuw.index:
        m = samen.loc[ruw]
        bekend = int(m.sum())
        van, naar = (int(oud.loc[ruw][m].sum()), int(nieuw.loc[ruw][m].sum())) if bekend else (0, 0)
        p = (naar - van) / van * 100 if bekend >= 6 and van else None
        rijen_data[ruw] = (bekend, van, naar, p)
    # Labels op de kaart: de sterkste dalingen en stijgingen, alleen bij gemeenten met genoeg vergunningen
    # en groot genoeg op de kaart voor naam en cijfer (Sint-Joost, Koekelberg en Sint-Gillis zijn te klein)
    breedte = {f["properties"]["naam"].upper(): f["properties"]["label_breedte_km"] for f in GEO}
    kandidaten = sorted((v[3], r) for r, v in rijen_data.items()
                        if v[3] is not None and v[1] >= klein and breedte[r] >= 2.4)
    met_label = {r for _, r in kandidaten[:dalers]} | {r for _, r in kandidaten[len(kandidaten) - stijgers:]}

    def pct(p):
        return f"{'+' if p > 0 else '−' if p < 0 else ''}{abs(round(p))}%"

    gemeenten = {}
    for f in GEO:
        eig = f["properties"]
        ruw = eig["naam"].upper()
        naam = "Brussel-Stad" if eig["naam"] == "Brussel" else eig["naam"]
        bekend, van, naar, p = rijen_data[ruw]
        ster = "" if bekend == 12 else "*"
        if p is None:
            klasse = ONBEKEND
            uitleg = (f"<b>{escape(naam)}</b>: te weinig gegevens. Slechts {bekend} van de 12 maanden zijn in beide periodes "
                      "bekend, dat is te weinig voor een eerlijke vergelijking.")
            gemeenten[eig["refnis"]] = dict(klasse=klasse, label=None, aria="te weinig gegevens", uitleg=uitleg)
            continue
        klasse = sum(p >= g for g in grenzen)
        uitleg = (f"<b>{escape(naam)}</b>: {getal(naar)} {wat}, tegenover {getal(van)} een jaar eerder. "
                  f"Dat is {pct(p)}.")
        if ster:
            uitleg += f" Vergeleken over de {bekend} maanden die in beide periodes bekend zijn."
        if van < klein:
            uitleg += " Kleine aantallen: een klein verschil geeft al een groot percentage."
        donker = "donker" if klasse == 0 else "donker-blauw" if klasse == 6 else ""
        gemeenten[eig["refnis"]] = dict(klasse=klasse, label=pct(p) + ster if ruw in met_label else None, donker=donker,
                                        aria=pct(p), uitleg=uitleg)
    gw = df[df["REFNIS"] == BRUSSELS_GEWEST].set_index(["CD_YEAR", "CD_PERIOD"])[kolom]
    g_van, g_naar = gw.loc[vorig], gw.loc[nu]
    assert g_van.notna().all() and g_naar.notna().all()
    g_van, g_naar = int(g_van.sum()), int(g_naar.sum())
    g_p = (g_naar - g_van) / g_van * 100
    (a0, b0), (a1, b1) = nu[0], nu[-1]
    (c0, d0), (c1, d1) = vorig[0], vorig[-1]
    rijen = "".join(
        f"<tr><th scope='row'>{'Brussel-Stad' if r == 'BRUSSEL' else mooi(r)}</th>"
        + (f"<td>{getal(v[1])}</td><td>{getal(v[2])}</td><td>{pct(v[3])}</td>" if v[3] is not None else "<td></td><td></td><td>?</td>")
        + f"<td>{v[0]}</td></tr>"
        for r, v in sorted(rijen_data.items(), key=lambda kv: (kv[1][3] is None, kv[1][3] or 0)))
    onder = (f"Verandering in procent, {MAANDEN_VOLUIT[b0 - 1]} {a0} – {MAANDEN_VOLUIT[b1 - 1]} {a1} tegenover "
             f"{MAANDEN_VOLUIT[d0 - 1]} {c0} – {MAANDEN_VOLUIT[d1 - 1]} {c1}. Voor het hele gewest: van {getal(g_van)} naar "
             f"{getal(g_naar)}, {pct(g_p)}. * Er ontbreken maanden: alleen maanden die in beide periodes bekend zijn, worden "
             "vergeleken. Gearceerd: minder dan zes vergelijkbare maanden. Bij kleine aantallen geeft een klein verschil al "
             "een groot percentage.")
    return klikkaart("kaart-renovatie-verschil", titel, gemeenten, kleuren, [(ONBEKEND, namen[ONBEKEND])], onder,
                     ["Gemeente", "Vorige twaalf maanden", "Voorbije twaalf maanden", "Verandering", "Vergeleken maanden"],
                     rijen, contour_kleur="#dedede", gearceerd=ONBEKEND, namen_altijd=True,
                     schaal=(range(ONBEKEND), "−50% of sterker", "+50% of meer"))


def per_gemeente(kolom):
    """Som per gemeente en jaar, of alle maanden er zijn, en het gemiddelde per jaar."""
    jaren = list(range(IJK_START, JAAR + 1))
    gem_df = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
                & df["CD_PERIOD"].between(1, LAATSTE_MAAND) & df["CD_YEAR"].isin(jaren)]
    groep = gem_df.groupby(["REFNIS_NL", "CD_YEAR"])[kolom]
    som = groep.sum().unstack()
    volledig = groep.count().unstack() == LAATSTE_MAAND  # count telt lege cellen niet mee
    # Gewestcijfer / aantal gemeenten: het gewest is ook volledig waar gemeenten ontbreken
    gem = sel.set_index("CD_YEAR").groupby(level=0)[kolom].sum().loc[jaren] / len(som)
    return jaren, som, volledig, gem


# Ondergrens van elke kleurklasse in de heatmap
KLASSEN = [0, 1, 25, 100, 250, 500]


def heatmap(kolom, titel):
    """Gemeenten als rijen, jaren als kolommen; meeste vergunningen bovenaan."""
    jaren, som, volledig, gem = per_gemeente(kolom)
    rijen = ""
    for ruw in som.sum(axis=1).sort_values(ascending=False).index:
        rijen += f'<tr><th scope="row">{mooi(ruw)}</th>'
        for i, j in enumerate(jaren):
            w, ok = som.loc[ruw, j], volledig.loc[ruw, j]
            klasse = f"q{sum(w >= k for k in KLASSEN) - 1}" if ok else "leeg"
            ster = "" if ok else "*"
            rijen += (f'<td class="{klasse}" data-tip="{getal(w)}{ster}|{mooi(ruw)}, {j}|'
                      f'{"Gemiddelde: " + getal(gem.loc[j]) if ok else "Er ontbreken maanden"}">'
                      f'<span>{getal(w)}{ster}</span></td>')
        rijen += "</tr>"
    namen = ["0"] + [f"{a}-{b - 1}" for a, b in zip(KLASSEN[1:], KLASSEN[2:])] + [f"{KLASSEN[-1]} of meer"]
    sleutel = "".join(f'<span><i class="q{i}"></i>{n}</span>' for i, n in enumerate(namen))
    koppen = "".join(f'<th scope="col"><i>{str(j)[:2]}</i>{str(j)[2:]}</th>' for j in jaren)
    return f"""
<section>
  <h2>{escape(titel)}</h2>
  <p class="sub">Aantal in januari-augustus van elk jaar. De gemeenten met de meeste vergunde woningen staan bovenaan.</p>
  <div class="sleutel">{sleutel}<span><i class="leeg"></i>* maanden ontbreken</span></div>
  <table class="heat"><thead><tr><th scope="col">Gemeente</th>{koppen}</tr></thead><tbody>{rijen}</tbody></table>
</section>"""


def evolutie(kolom):
    """Per gemeente: de laatste drie jaren tegenover de eerste drie."""
    maanden = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
                 & df["CD_PERIOD"].between(1, LAATSTE_MAAND)]
    maanden = maanden.pivot(index=["REFNIS_NL", "CD_PERIOD"], columns="CD_YEAR", values=kolom)
    eerste = list(range(IJK_START, IJK_START + 3))
    laatste = list(range(JAAR - 2, JAAR + 1))

    def verandering(ruw):
        """Laatste drie jaren tegenover dezelfde maanden in de eerste drie jaren.

        Ontbrekende maanden tellen in geen van beide periodes mee. Geeft het gemiddelde
        per jaar in beide periodes, het verschil in procent en of er maanden ontbreken.
        """
        m = maanden.loc[ruw]
        if m[eerste].isna().any().any():
            raise SystemExit(f"Lege cellen in de beginperiode van {ruw}.")
        basis = m[eerste].mean(axis=1)  # gemiddelde per kalendermaand
        aanwezig = m[laatste].notna()
        verhouding = m[laatste].sum().sum() / aanwezig.mul(basis, axis=0).sum().sum()
        return basis.sum(), basis.sum() * verhouding, (verhouding - 1) * 100, not aanwezig.all().all()

    return eerste, laatste, {ruw: verandering(ruw) for ruw in maanden.index.levels[0]}


def procent(p):
    return f"{'+' if round(p) > 0 else '−' if round(p) < 0 else ''}{abs(round(p))}%"


# --- Kaarten ---
GEO = json.loads((MAP / "gemeenten_brussel.geojson").read_text(encoding="utf-8"))["features"]
KAART_B = 1000  # breedte van de kaart in SVG-eenheden
_lon = [p[0] for g in GEO for v in g["geometry"]["coordinates"] for p in v[0]]
_lat = [p[1] for g in GEO for v in g["geometry"]["coordinates"] for p in v[0]]
_k = math.cos(math.radians((min(_lat) + max(_lat)) / 2))  # graden oost-west zijn hier korter
_schaal = KAART_B / ((max(_lon) - min(_lon)) * _k)
KAART_H = round((max(_lat) - min(_lat)) * _schaal)


def op_kaart(lon, lat):
    return (lon - min(_lon)) * _k * _schaal, (max(_lat) - lat) * _schaal


def kaart_vormen():
    """Elke gemeente een keer tekenen; de kaarten verwijzen ernaar met <use>."""
    vormen = ""
    for g in GEO:
        d = ""
        for vlak in g["geometry"]["coordinates"]:
            punten = [tuple(round(c) for c in op_kaart(*p)) for p in vlak[0]]
            punten = [p for i, p in enumerate(punten) if i == 0 or p != punten[i - 1]]
            d += "M" + "L".join(f"{x} {y}" for x, y in punten) + "Z"
        vormen += f'<path id="g{g["properties"]["refnis"]}" class="vorm" d="{d}"/>'
    return (f'<svg class="bron" aria-hidden="true"><defs>{vormen}<pattern id="arcering" width="12" height="12" '
            f'patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="12" height="12" class="p0"/>'
            f'<rect width="4" height="12" class="p1"/></pattern></defs></svg>')


def kaart(titel, uitleg, waarden, sleutel, voetnoot, kop, extra_koppen=()):
    """waarden: {REFNIS_NL: (getal om te sorteren, label, klasse, extra regel, *extra tabelkolommen)}"""
    vlakken = labels = ""
    for g in GEO:
        p = g["properties"]
        _, label, klasse, extra = waarden[p["naam"].upper()][:4]
        x, y = op_kaart(*p["label"])
        tip = escape(f"{label}|{p['naam']}|{extra}")
        vlakken += f'<use href="#g{p["refnis"]}" class="{klasse}" data-tip="{tip}"/>'
        # Naam alleen tonen als de langste regel in de gemeente past (kaart is max. 640px breed)
        delen = p["naam"].rsplit("-", 1) if len(p["naam"]) > 12 else [p["naam"]]
        ruimte = p["label_breedte_km"] / 111.2 * _schaal / KAART_B * 640
        naam = ""
        if max(map(len, delen)) * 6.2 < ruimte:
            naam = f"<i>{'-<br>'.join(escape(d) for d in delen)}</i>"
        labels += (f'<span class="{klasse}" style="left:{x / KAART_B * 100:.2f}%;top:{y / KAART_H * 100:.2f}%">'
                   f'{naam}<b>{label}</b></span>')
    legende = "".join(f'<span><i class="{k}"></i>{n}</span>' for k, n in sleutel)
    rijen = "".join(f'<tr><th scope="row">{mooi(ruw)}</th><td>{w[1]}</td>' + "".join(f"<td>{k}</td>" for k in w[4:]) + "</tr>"
                    for ruw, w in sorted(waarden.items(), key=lambda rw: -rw[1][0]))
    return f"""
<section>
  <h2>{escape(titel)}</h2>
  <p class="sub">{uitleg}</p>
  <div class="sleutel">{legende}</div>
  <div class="kaart" style="aspect-ratio:{KAART_B}/{KAART_H}">
    <svg viewBox="0 0 {KAART_B} {KAART_H}" aria-hidden="true">{vlakken}</svg>{labels}
  </div>
  <p class="sub noot">{voetnoot}</p>
  <details><summary>Bekijk als tabel</summary><div class="scroll">
    <table><thead><tr><th scope="col">Gemeente</th>{"".join(f'<th scope="col">{k}</th>' for k in (kop, *extra_koppen))}</tr></thead><tbody>{rijen}</tbody></table></div>
  </details>
</section>"""


MIN_MAANDEN = LAATSTE_MAAND / 2  # met minder bekende maanden blijft een gemeente gearceerd


def per_maand(kolom, jaar):
    """Tabel met gemeenten als rijen en maanden als kolommen; leeg = niet bekend."""
    g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
           & df["CD_PERIOD"].between(1, LAATSTE_MAAND) & (df["CD_YEAR"] == jaar)]
    return g.pivot(index="REFNIS_NL", columns="CD_PERIOD", values=kolom)


NOEMERS = pd.read_csv(MAP / "gemeenten_noemers.csv", sep=";", encoding="utf-8-sig").set_index("naam")
RATIO_START, RATIO_EINDE = 2021, 2025


def komma(x):
    return f"{x:.1f}".replace(".", ",")


def kaart_ratio(kolom, titel, wat, noemer, per, grenzen, voetnoot, factor=1000, twaalf=False, eind=None):
    """Aantal per jaar, per factor (1.000, 10.000 of 100.000) eenheden van de noemer.
    twaalf=False: gemiddelde per jaar in RATIO_START-RATIO_EINDE.
    twaalf=True: de som van de voorbije twaalf maanden (tot en met LAATSTE_MAAND van JAAR). Ontbrekende maanden
    worden niet omgerekend: het cijfer krijgt een sterretje en ligt in werkelijkheid waarschijnlijk hoger."""
    fmt = komma if factor == 1000 else getal
    if twaalf:
        sleutels = twaalf_maanden_tot(*(eind or (JAAR, LAATSTE_MAAND)))
        tabel = per_periode(kolom, sleutels)
        bekend, totaal = tabel.notna().sum(axis=1), 12
        per_jaar_gem = tabel.sum(axis=1)  # gewone som: ontbrekende maanden tellen als niet bekend, niet omgerekend
        (j0, m0), (j1, m1) = sleutels[0], sleutels[-1]
        periode = f"{MAANDEN_VOLUIT[m0 - 1]} {j0} – {MAANDEN_VOLUIT[m1 - 1]} {j1}"
        gewest_reeks = df[df["REFNIS"] == BRUSSELS_GEWEST].set_index(["CD_YEAR", "CD_PERIOD"]).loc[sleutels, kolom]
        assert gewest_reeks.notna().all()
        gewest = gewest_reeks.sum() / noemer.sum() * factor
    else:
        g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST)
               & df["CD_PERIOD"].between(1, 12) & df["CD_YEAR"].between(RATIO_START, RATIO_EINDE)]
        maanden = g.groupby("REFNIS_NL")[kolom]
        per_jaar_gem = maanden.mean() * 12  # lege maanden tellen niet mee
        bekend, totaal = maanden.count(), (RATIO_EINDE - RATIO_START + 1) * 12
        # gewest: officiële jaartotalen van het gewest, zoals in de tekst (niet de som van de gemeenten)
        jaartotaal = df[(df["REFNIS"] == BRUSSELS_GEWEST) & (df["CD_PERIOD"] == 0)
                        & df["CD_YEAR"].between(RATIO_START, RATIO_EINDE)][kolom]
        assert len(jaartotaal) == RATIO_EINDE - RATIO_START + 1 and jaartotaal.notna().all()
        gewest = jaartotaal.mean() / noemer.sum() * factor
    nu_m = per_maand(kolom, JAAR)
    waarden = {}
    for ruw in per_jaar_gem.index:
        ratio = round(per_jaar_gem[ruw] / noemer[ruw] * factor, 1)
        ster = "" if bekend[ruw] == totaal else "*"
        jaarlijks = f"{getal(per_jaar_gem[ruw])}{ster}"
        if twaalf:
            uitleg = (f"{jaarlijks} {wat} in twaalf maanden" + (f". Voor {12 - bekend[ruw]} van de 12 maanden ontbreken cijfers: "
                      "het werkelijke aantal ligt waarschijnlijk hoger" if ster else ""))
            waarden[ruw] = (ratio, f"{fmt(ratio)}{ster}", f"q{1 + sum(ratio >= x for x in grenzen)}",
                            uitleg, jaarlijks, f"{bekend[ruw]} van 12")
        else:
            nu_ster = "" if nu_m.loc[ruw].notna().all() else "*"
            waarden[ruw] = (ratio, f"{fmt(ratio)}{ster}", f"q{1 + sum(ratio >= x for x in grenzen)}",
                            f"Gemiddeld {jaarlijks} {wat} per jaar", jaarlijks, f"{getal(nu_m.loc[ruw].sum())}{nu_ster}")
    namen = ([f"minder dan {getal(grenzen[0])}"] + [f"{getal(a)} tot {getal(b)}" for a, b in zip(grenzen, grenzen[1:])]
             + [f"{getal(grenzen[-1])} of meer"])
    if twaalf:
        wanneer = f"de voorbije twaalf maanden ({periode})" if eind is None else f"de twaalf maanden van {periode}"
        sub = f"Aantal in {wanneer} per {getal(factor)} {per}. Voor het hele gewest is dat {fmt(gewest)}."
        ster_noot = "* Er ontbreken enkele maanden aan data: het werkelijke cijfer ligt waarschijnlijk hoger."
        kolommen = ["Voorbije twaalf maanden" if eind is None else "Aantal in twaalf maanden", "Bekende maanden"]
    else:
        sub = (f"Aantal per jaar per {getal(factor)} {per}, gemiddelde van {RATIO_START}-{RATIO_EINDE}. "
               f"Voor het hele gewest is dat {fmt(gewest)}.")
        ster_noot = "* Er ontbreken maanden, het gemiddelde is berekend over de bekende maanden."
        kolommen = [f"Gemiddeld per jaar {RATIO_START}-{RATIO_EINDE}", f"Januari-augustus {JAAR}"]
    return kaart(titel, sub, waarden, [(f"q{i + 1}", n) for i, n in enumerate(namen)],
                 f"{ster_noot} {voetnoot}", f"Per {getal(factor)} {per}", kolommen)


def twaalf_maanden_tot(jaar, maand):
    """De twaalf maanden tot en met maand/jaar, als (jaar, maand), oudste eerst."""
    return [(jaar - (m > maand), m) for m in list(range(maand + 1, 13)) + list(range(1, maand + 1))]


def laatste_volledige_twaalf(kolom):
    """De laatste maand waarvoor de twaalf maanden ervoor (die maand inbegrepen) voor alle 19 gemeenten bekend zijn."""
    g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST) & df["CD_PERIOD"].between(1, 12)]
    j, m = JAAR, LAATSTE_MAAND
    while j >= IJK_START:
        tabel = per_periode(kolom, twaalf_maanden_tot(j, m))
        if len(tabel) == 19 and tabel.notna().all().all():
            return j, m
        j, m = (j, m - 1) if m > 1 else (j - 1, 12)
    raise SystemExit("Geen twaalf volledige maanden gevonden.")


def twaalf_maanden(eind_jaar):
    """De twaalf maanden tot en met LAATSTE_MAAND van eind_jaar, als (jaar, maand), oudste eerst."""
    return [((eind_jaar - 1) if m > LAATSTE_MAAND else eind_jaar, m) for m in
            list(range(LAATSTE_MAAND + 1, 13)) + list(range(1, LAATSTE_MAAND + 1))]


def per_periode(kolom, sleutels):
    """Tabel met gemeenten als rijen en de maanden uit sleutels als kolommen 0..n-1; leeg = niet bekend."""
    g = df[(df["CD_REFNIS_LEVEL"] == 5) & (df["CD_REFNIS_REGION"] == BRUSSELS_GEWEST) & df["CD_PERIOD"].between(1, 12)]
    g = g.set_index(["CD_YEAR", "CD_PERIOD"])
    t = g[g.index.isin(sleutels)].reset_index().pivot(index="REFNIS_NL", columns=["CD_YEAR", "CD_PERIOD"], values=kolom)
    t = t.reindex(columns=pd.MultiIndex.from_tuples(sleutels))
    t.columns = range(len(sleutels))
    return t


def kaart_verschil(kolom, titel, wat, trappen, waarschuwing, twaalf=False):
    """Verschil in aantal met dezelfde maanden een jaar eerder, enkel over maanden die in beide periodes bekend zijn.
    twaalf=False: januari tot LAATSTE_MAAND van JAAR tegenover JAAR - 1.
    twaalf=True: de laatste twaalf maanden tegenover de twaalf maanden ervoor."""
    if twaalf:
        nu, vorig = twaalf_maanden(JAAR), twaalf_maanden(JAAR - 1)
        oud, nieuw = per_periode(kolom, vorig), per_periode(kolom, nu)
        n = 12
        periode = (f"{MAANDEN_VOLUIT[nu[0][1] - 1]} {nu[0][0]} – {MAANDEN_VOLUIT[nu[-1][1] - 1]} {nu[-1][0]} tegenover "
                   f"{MAANDEN_VOLUIT[vorig[0][1] - 1]} {vorig[0][0]} – {MAANDEN_VOLUIT[vorig[-1][1] - 1]} {vorig[-1][0]}")
    else:
        oud, nieuw = per_maand(kolom, JAAR - 1), per_maand(kolom, JAAR)
        n = LAATSTE_MAAND
        periode = f"januari-augustus {JAAR} tegenover januari-augustus {JAAR - 1}"
    samen = oud.notna() & nieuw.notna()
    waarden = {}
    for ruw in nieuw.index:
        bekend = samen.loc[ruw].sum()
        if bekend < n / 2:
            waarden[ruw] = (-math.inf, "?", "leeg", f"Slechts {bekend} van de {n} maanden vergelijkbaar")
            continue
        van, naar = oud.loc[ruw][samen.loc[ruw]].sum(), nieuw.loc[ruw][samen.loc[ruw]].sum()
        v = int(naar - van)
        trap = sum(abs(v) >= g for g in trappen)
        teken = "+" if v > 0 else "−" if v < 0 else ""
        ster = "" if bekend == n else "*"
        waarden[ruw] = (v, f"{teken}{getal(abs(v))}{ster}", f"d{3 + (trap if v > 0 else -trap)}",
                        f"{getal(van)} → {getal(naar)}" + (f" ({bekend} maanden vergeleken)" if ster else ""))
    a, b, c = trappen
    sleutel = [(f"d{i}", n) for i, n in enumerate([
        f"−{c} of sterker", f"−{b} tot −{c - 1}", f"−{a} tot −{b - 1}", f"−{a - 1} tot +{a - 1}",
        f"+{a} tot +{b - 1}", f"+{b} tot +{c - 1}", f"+{c} of meer"])]
    return kaart(titel, f"Verschil in aantal {wat}, {periode}.",
                 waarden, sleutel + [("leeg", "te weinig gegevens")],
                 "* Er ontbreken maanden: alleen maanden die in beide periodes bekend zijn, worden vergeleken. Gearceerd: dat is "
                 f"minder dan de helft van de maanden. {waarschuwing}", "Verschil")


def kaart_evolutie(kolom, titel):
    eerste, laatste, verschil = evolutie(kolom)
    grenzen = [-50, -25, -10, 10, 25, 50]
    waarden = {}
    for ruw, (van, naar, p, onvolledig) in verschil.items():
        ster = "*" if onvolledig else ""
        waarden[ruw] = (p, procent(p) + ster, f"d{sum(p > g for g in grenzen)}",
                        f"{getal(van)} → {getal(naar)}{ster} per jaar")
    sleutel = list(zip([f"d{i}" for i in range(7)], [
        "−50% of sterker", "−50 tot −25%", "−25 tot −10%", "−10 tot +10%", "+10 tot +25%", "+25 tot +50%", "meer dan +50%"]))
    return kaart(titel, f"Verschil tussen het gemiddelde per jaar in {eerste[0]}-{eerste[-1]} en in "
                 f"{laatste[0]}-{laatste[-1]}, telkens januari-augustus.", waarden, sleutel,
                 "* Er ontbreken maanden: geschat op basis van de beschikbare maanden, vergeleken met dezelfde maanden in "
                 f"{eerste[0]}-{eerste[-1]}. Bij kleine aantallen geeft een klein verschil al een groot percentage.", "Verschil")


def small_multiples(kolom, titel, stap):
    """Een kleine grafiek per gemeente, van sterkste daling naar sterkste stijging."""
    jaren, som, volledig, gem = per_gemeente(kolom)
    top = math.ceil(som.max().max() / stap) * stap

    def pad(waarden):
        d, los, vorige = "", "", None
        for i, w in enumerate(waarden):
            if w is not None:
                punt = f"{(i + 0.5) / len(jaren) * 100:.2f} {100 - w / top * 100:.2f}"
                d += ("M" if vorige is None else "L") + punt
                if vorige is None and (i + 1 == len(waarden) or waarden[i + 1] is None):
                    los += f"M{punt}h0"
            vorige = w
        return d, los

    eerste, laatste, verschil = evolutie(kolom)
    gem_pad = pad(list(gem))[0]
    raster = "".join(f'<div class="grid" style="bottom:{v / top * 100:.2f}%"><span>{v}</span></div>'
                     for v in range(0, top + 1, stap))
    vakjes = ""
    for ruw, (van, naar, p, onvolledig) in sorted(verschil.items(), key=lambda rv: rv[1][2]):
        waarden = [int(som.loc[ruw, j]) if volledig.loc[ruw, j] else None for j in jaren]
        lijn, los = pad(waarden)
        tips = escape(json.dumps([
            f"{getal(som.loc[ruw, j])}{'' if w is not None else '*'}|{mooi(ruw)}, {j}|"
            + (f"Gemiddelde: {getal(gem.loc[j])}" if w is not None else "Er ontbreken maanden")
            for j, w in zip(jaren, waarden)], ensure_ascii=False))
        teken = "+" if round(p) > 0 else "−" if round(p) < 0 else ""
        vakjes += (f'<div class="mini"><h3>{mooi(ruw)}</h3><p>{getal(van)} → {getal(naar)}{"*" if onvolledig else ""} ({teken}{abs(round(p))}%)</p>'
                   f'<div class="vak" data-tips="{tips}">{raster}<svg viewBox="0 0 100 100" preserveAspectRatio="none" '
                   f'aria-hidden="true"><path class="gemlijn" d="{gem_pad}"/><path class="eigen" d="{lijn}"/>'
                   f'<path class="eigen los" d="{los}"/></svg></div>'
                   f'<div class="uiteinden"><span>{jaren[0]}</span><span>{jaren[-1]}</span></div></div>')
    return f"""
<section>
  <h2>{escape(titel)}</h2>
  <p class="sub">Januari-augustus van elk jaar, van de sterkste daling naar de sterkste stijging. Boven elke grafiek staat het gemiddelde aantal per jaar in {eerste[0]}-{eerste[-1]} en in {laatste[0]}-{laatste[-1]}.</p>
  <div class="legende"><span class="k1"></span><b>Gemeente</b><span class="paar"><span class="k2"></span>Gemiddelde van de 19 gemeenten</span></div>
  <div class="minis">{vakjes}</div>
  <p class="sub">* Er ontbreken maanden. Het aantal is geschat op basis van de beschikbare maanden, vergeleken met dezelfde maanden in {eerste[0]}-{eerste[-1]}. Een lijn is onderbroken als er voor dat jaar maanden ontbreken. Alle cijfers staan in de tabel bij de volgende grafiek.</p>
</section>"""


def lijngrafiek(kolom, titel, stap, start_keuze):
    """Een lijn per gemeente, plus het gemiddelde van de 19 gemeenten in het grijs."""
    jaren, som, volledig, gem = per_gemeente(kolom)
    top = math.ceil(som.max().max() / stap) * stap

    def x(i):
        return (i + 0.5) / len(jaren) * 100

    def y(w):
        return 100 - w / top * 100

    def paden(waarden):
        """Lijnstukken (onderbroken bij None), alle punten, en punten zonder buren."""
        lijn, punten, los = "", "", ""
        for i, w in enumerate(waarden):
            if w is None:
                continue
            links = i > 0 and waarden[i - 1] is not None
            rechts = i + 1 < len(waarden) and waarden[i + 1] is not None
            lijn += f"{'L' if links else 'M'}{x(i):.2f} {y(w):.2f}"
            punt = f"M{x(i):.2f} {y(w):.2f}h0"
            punten += punt
            if not links and not rechts:
                los += punt
        return lijn, punten, los

    lijnen, knoppen, rijen, data = "", "", "", {}
    for ruw in som.index:
        naam = mooi(ruw)
        waarden = [int(som.loc[ruw, j]) if volledig.loc[ruw, j] else None for j in jaren]
        data[naam] = waarden
        lijn, punten, los = paden(waarden)
        lijnen += (f'<g class="gemeente" data-naam="{naam}"><path d="{lijn}"/>'
                   f'<path class="los" d="{los}"/><path class="punten" d="{punten}"/></g>')
        knoppen += f'<button type="button" aria-pressed="false">{naam}</button>'
        rijen += f"<tr><th scope='row'>{naam}</th>" + "".join(
            f"<td>{getal(som.loc[ruw, j])}{'' if volledig.loc[ruw, j] else '*'}</td>" for j in jaren) + "</tr>"
    rijen += "<tr><th scope='row'>Gemiddelde</th>" + "".join(f"<td>{getal(v)}</td>" for v in gem) + "</tr>"
    raster = "".join(
        f'<div class="grid" style="bottom:{v / top * 100:.3f}%"><span>{getal(v)}</span></div>'
        for v in range(0, top + 1, stap))
    assen = "".join(
        f'<span class="jaar" style="left:{x(i):.3f}%"><i>{str(j)[:2]}</i>{str(j)[2:]}</span>'
        for i, j in enumerate(jaren))
    blob = json.dumps({"jaren": jaren, "top": top, "gemeenten": data, "gem": [getal(v) for v in gem],
                       "keuze": start_keuze}, ensure_ascii=False).replace("<", "\\u003c")
    return f"""
<section class="gemeenten">
  <h2>{escape(titel)}</h2>
  <p class="sub">Januari-augustus van elk jaar. Kies een gemeente of beweeg over de grafiek.</p>
  <div class="knoppen">{knoppen}</div>
  <div class="legende"><span class="k1"></span><b class="gekozen"></b><span class="paar"><span class="k2"></span>Gemiddelde van de 19 gemeenten</span></div>
  <div class="plot lijn">{raster}
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path class="gemlijn" d="{paden(list(gem))[0]}"/>{lijnen}</svg>
    {assen}
  </div>
  <p class="sub">Een lijn is onderbroken als er voor dat jaar maanden ontbreken. Het gemiddelde is het gewestcijfer gedeeld door 19.</p>
  <details><summary>Bekijk als tabel</summary><div class="scroll">
    <table><thead><tr><th scope="col">Gemeente</th>{"".join(f'<th scope="col">{j}</th>' for j in jaren)}</tr></thead>
    <tbody>{rijen}</tbody></table></div>
    <p class="sub">* Een of meer maanden ontbreken, het werkelijke aantal kan hoger zijn.</p>
  </details>
  <script type="application/json" class="data">{blob}</script>
</section>"""


GEWESTEN = {4000: ("Brussel", "g1"), 2000: ("Vlaanderen", "g2"), 3000: ("Wallonië", "g3")}
BASIS_EINDE = IJK_START + 2  # index 100 = gemiddelde van de eerste drie jaren


def gewesten(kolom, titel, stap):
    """De drie gewesten als index, zodat je ze ondanks hun grootte kunt vergelijken."""
    g = df[df["REFNIS"].isin(GEWESTEN) & df["CD_PERIOD"].between(1, LAATSTE_MAAND)
           & df["CD_YEAR"].between(IJK_START, JAAR)]
    if g[kolom].isna().any():
        raise SystemExit("Er zijn lege cellen bij de gewesten.")
    aantal = g.pivot_table(index="CD_YEAR", columns="REFNIS", values=kolom, aggfunc="sum")
    index = aantal / aantal.loc[IJK_START:BASIS_EINDE].mean() * 100
    jaren = list(aantal.index)
    top = math.ceil(index.max().max() / stap) * stap

    def x(i):
        return (i + 0.5) / len(jaren) * 100

    lijnen = sleutel = ""
    for code, (naam, klasse) in reversed(GEWESTEN.items()):  # Brussel bovenop
        punten = [f"{x(i):.2f} {100 - v / top * 100:.2f}" for i, v in enumerate(index[code])]
        lijnen += (f'<g class="{klasse}"><path d="M{"L".join(punten)}"/>'
                   f'<path class="stip" d="M{punten[-1]}h0"/></g>')
    for naam, klasse in GEWESTEN.values():
        sleutel += f'<span class="paar {klasse}"><span class="k1"></span>{naam}</span>'
    raster = "".join(
        f'<div class="grid{" basis" if v == 100 else ""}" style="bottom:{v / top * 100:.3f}%"><span>{v}</span></div>'
        for v in range(0, top + 1, stap))
    assen = "".join(
        f'<span class="jaar" style="left:{x(i):.3f}%"><i>{str(j)[:2]}</i>{str(j)[2:]}</span>'
        for i, j in enumerate(jaren))
    tips = escape(json.dumps(["|".join([str(j)] + [
        f"{naam}: {getal(index.loc[j, code])} ({getal(aantal.loc[j, code])} vergund)"
        for code, (naam, _) in GEWESTEN.items()]) for j in jaren], ensure_ascii=False))
    rijen = "".join(f'<tr><th scope="row">{j}</th>' + "".join(
        f"<td>{getal(index.loc[j, c])}</td><td>{getal(aantal.loc[j, c])}</td>" for c in GEWESTEN) + "</tr>"
        for j in jaren)
    koppen = "".join(f'<th scope="col">{n} index</th><th scope="col">{n} aantal</th>' for n, _ in GEWESTEN.values())
    # De noot over ontbrekende gemeenten is vaste tekst: controleer die bij nieuwe cijfers
    return f"""
<section>
  <h2>{escape(titel)}</h2>
  <p class="sub">Index, gemiddelde van {IJK_START}-{BASIS_EINDE} = 100. Januari-augustus van elk jaar.</p>
  <div class="legende regio">{sleutel}</div>
  <div class="plot lijn index" data-tips="{tips}">{raster}
    <div class="kruis" hidden></div>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{lijnen}</svg>
    {assen}
  </div>
  <p class="sub noot">Voor {JAAR} ontbreken maanden van enkele Brusselse en Waalse gemeenten. De gewestcijfers liggen daar ongeveer 10% hoger dan de som van de gemeenten.</p>
  <details><summary>Bekijk als tabel</summary><div class="scroll">
    <table><thead><tr><th scope="col">Jaar</th>{koppen}</tr></thead><tbody>{rijen}</tbody></table></div>
  </details>
</section>"""


# Statbel, gebouwenpark op 1 januari 2026 per gewest (be.STAT): woongebouwen = huizen in gesloten, halfopen en open
# bebouwing + buildings en flatgebouwen met appartementen, zonder handelshuizen. Zelfde afbakening als gemeenten_noemers.csv.
WOONGEBOUWEN_GEWEST_2026 = {4000: 167184, 2000: 2351849, 3000: 1393607}


def gewesten_maand(kolom, titel, stap, wat="renovaties"):
    """De drie gewesten per maand: vergunde renovaties over de voorbije twaalf maanden per 10.000 woongebouwen.
    Noemer is het gebouwenpark van 2026 voor alle jaren: het park groeit maar traag, en oudere jaren per gewest
    staan niet in een eenvoudige Statbel-tabel."""
    g = df[df["REFNIS"].isin(GEWESTEN) & df["CD_PERIOD"].between(1, 12)]
    reeks = g.pivot_table(index=["CD_YEAR", "CD_PERIOD"], columns="REFNIS", values=kolom, aggfunc="sum").sort_index()
    reeks = reeks.loc[(IJK_START - 1, 1):(JAAR, LAATSTE_MAAND)]
    if reeks.isna().any().any():
        raise SystemExit("Er zijn lege maanden bij de gewesten.")
    som12 = reeks.rolling(12).sum().loc[(IJK_START, 1):]
    per = som12 / pd.Series(WOONGEBOUWEN_GEWEST_2026) * 10_000
    sleutels = list(per.index)
    n = len(sleutels)
    top = math.ceil(per.max().max() * 1.05 / stap) * stap

    def x(i):
        return (i + 0.5) / n * 100

    lijnen = sleutel = notitie = ""
    for code, (naam, klasse) in reversed(GEWESTEN.items()):  # Brussel bovenop
        punten = [f"{x(i):.3f} {100 - v / top * 100:.3f}" for i, v in enumerate(per[code])]
        lijnen += (f'<g class="{klasse}"><path d="M{"L".join(punten)}"/>'
                   f'<path class="stip" d="M{punten[-1]}h0"/></g>')
    # Cijfer bij het laatste punt van Brussel, zoals in de grafiek per maand
    (lj, lm), brussel = sleutels[-1], per[4000].iloc[-1]
    notitie = (f'\n    <div class="notitie boven rechts" style="left:{x(n - 1):.3f}%;bottom:{brussel / top * 100:.3f}%">'
               f'<b>{getal(brussel)}</b>{MAANDEN[lm - 1]} {lj}</div>')
    for naam, klasse in GEWESTEN.values():
        sleutel += f'<span class="paar {klasse}"><span class="k1"></span>{naam}</span>'
    raster = "".join(
        f'<div class="grid" style="bottom:{v / top * 100:.3f}%"><span>{v}</span></div>'
        for v in range(0, top + 1, stap))
    assen = "".join(
        f'<span class="jaar" style="left:{x(i):.3f}%"><i>{str(j)[:2]}</i>{str(j)[2:]}</span>'
        for i, (j, m) in enumerate(sleutels) if m == 1)

    def periode(i):
        (j0, m0), (j1, m1) = reeks.index[reeks.index.get_loc(sleutels[i]) - 11], sleutels[i]
        return f"{MAANDEN[m0 - 1]} {j0} - {MAANDEN[m1 - 1]} {j1}"

    tips = escape(json.dumps(["|".join([periode(i)] + [
        f"{naam}: {getal(per.loc[k, code])} per 10.000 woongebouwen ({getal(som12.loc[k, code])} {wat})"
        for code, (naam, _) in GEWESTEN.items()]) for i, k in enumerate(sleutels)], ensure_ascii=False))
    rijen = "".join(f'<tr><th scope="row">{periode(i)}</th>' + "".join(
        f"<td>{getal(per.loc[(j, m), c])}</td><td>{getal(som12.loc[(j, m), c])}</td>" for c in GEWESTEN) + "</tr>"
        for i, (j, m) in enumerate(sleutels))
    koppen = "".join(f'<th scope="col">{n} per 10.000</th><th scope="col">{n} aantal</th>' for n, _ in GEWESTEN.values())
    (lj, lm) = sleutels[-1]
    return f"""
<section class="rood-blauw">
  <h2>{escape(titel)}</h2>
  <p class="sub">Vergunde {wat} over de voorbije twaalf maanden, per 10.000 woongebouwen.</p>
  <div class="legende regio">{sleutel}</div>
  <div class="plot lijn index" data-tips="{tips}">{raster}
    <div class="kruis" hidden></div>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{lijnen}</svg>{notitie}
    {assen}
  </div>
  <p class="sub noot">Elk punt telt de vergunde {wat} van die maand en de elf maanden ervoor. Laatste maand: {MAANDEN[lm - 1]} {lj}.</p>
  <details><summary>Waarom per woongebouw en niet per inwoner?</summary>
    <p class="sub">Een renovatievergunning geldt voor een heel gebouw. In Brussel wonen veel mensen in appartementsgebouwen, dus per inwoner zijn er minder gebouwen om te renoveren dan in Vlaanderen of Wallonië. Per inwoner zou Brussel daardoor altijd lager uitkomen, ook als het naar verhouding evenveel renoveert. Woongebouwen zijn huizen en appartementsgebouwen, zonder handelshuizen, op 1 januari 2026 (Statbel, gebouwenpark): {getal(WOONGEBOUWEN_GEWEST_2026[4000])} in Brussel, {getal(WOONGEBOUWEN_GEWEST_2026[2000])} in Vlaanderen en {getal(WOONGEBOUWEN_GEWEST_2026[3000])} in Wallonië. Dat aantal geldt voor alle jaren in de grafiek: het gebouwenpark groeit maar traag.</p>
  </details>
  <p class="bronlijn">Bron: Statbel, bouwvergunningen en gebouwenpark (CC BY 4.0), eigen berekeningen</p>
</section>"""


def in_commentaar(html):
    """Zet een stuk HTML in commentaar: het staat nog in de broncode van de pagina, maar wordt niet getoond."""
    if "-->" in html:
        raise SystemExit("Dit stuk HTML bevat zelf '-->' en kan niet in commentaar.")
    return "\n<!-- IN COMMENTAAR (zie vergelijk_2026.py)\n" + html + "\n-->\n"


# --- Analyse ---
KORT = {"geb": "MS_BUILDING_RES_NEW", "won": "MS_DWELLING_RES_NEW", "app": "MS_APARTMENT_RES_NEW",
        "huis": "MS_SINGLE_HOUSE_RES_NEW", "opp": "MS_TOTAL_SURFACE_RES_NEW",
        "reno": "MS_BUILDING_RES_RENOVATION", "nr": "MS_BUILDING_NONRES_NEW",
        "nrvol": "MS_VOLUME_NONRES_NEW", "nrreno": "MS_BUILDING_NONRES_RENOVATION"}
INWONERS_GEWEST = {  # Statbel, bevolking op 1 januari, 2021 tot en met 2025
    2000: [6653062, 6698876, 6774807, 6821770, 6864766],
    3000: [3648206, 3662495, 3681575, 3692283, 3704990],
    4000: [1219970, 1222637, 1241175, 1249597, 1255795]}
_tekstdata = df.set_index(["REFNIS", "CD_YEAR", "CD_PERIOD"]).sort_index()


NU_OPS = {"boven", "somgem", "onvolledig", "verh26", "verhg26", "p100k", "geen", "maanden", "telonder", "aandeel26", "n26", "g26", "vg26", "n25", "v25", "sinds"}


def tekst_invullen(tekst):
    """Vervang elke [[opdracht ...]] door het cijfer. Stopt als een gevraagd cijfer onvolledig is."""
    def som(kolom, gebied, jaar, maanden):
        s = _tekstdata.loc[(gebied, jaar)][KORT[kolom]]
        s = s.loc[[0]] if maanden == 0 else s.loc[1:maanden]
        if s.isna().any():
            raise SystemExit(f"Onvolledig cijfer in de tekst: {kolom} {gebied} {jaar}")
        return s.sum()

    def gem(kolom, gebied, periode):
        van, tot = map(int, periode.split("-"))
        if gebied <= 4000:
            return sum(som(kolom, gebied, j, 0) for j in range(van, tot + 1)) / (tot - van + 1)
        d = df[(df["REFNIS"] == gebied) & df["CD_YEAR"].between(van, tot) & (df["CD_PERIOD"] > 0)]
        return d[KORT[kolom]].mean() * 12  # lege maanden tellen niet mee

    def inwoners(gebied):
        if gebied in INWONERS_GEWEST:
            return sum(INWONERS_GEWEST[gebied]) / 5
        return NOEMERS[NOEMERS["refnis"] == gebied].filter(like="inwoners").mean(axis=1).iloc[0]

    evo = evolutie("MS_BUILDING_RES_RENOVATION")[2]

    MAANDNAMEN = ["januari", "februari", "maart", "april", "mei", "juni", "juli",
                  "augustus", "september", "oktober", "november", "december"]

    def maanden_nu(gebied):
        """Maanden van het laatste jaar waarin zowel woningen als renovaties gekend zijn."""
        d = _tekstdata.loc[(gebied, JAAR)]
        return [m for m in range(1, LAATSTE_MAAND + 1)
                if m in d.index and d.loc[m, ["MS_DWELLING_RES_NEW", "MS_BUILDING_RES_RENOVATION"]].notna().all()]

    def zelfde(kolom, gebied, jaar):
        """Som over dezelfde maanden als in het laatste jaar; None als er daarvan een ontbreekt."""
        d = _tekstdata.loc[(gebied, jaar)][KORT[kolom]]
        s = d.reindex(maanden_nu(gebied))
        return None if s.isna().any() else s.sum()

    def gemiddeld(kolom, gebied):
        w = [zelfde(kolom, gebied, j) for j in range(IJK_START, IJK_EINDE + 1)]
        w = [x for x in w if x is not None]
        if len(w) < 8:
            raise SystemExit(f"Te weinig vergelijkbare jaren: {kolom} {gebied}")
        return sum(w) / len(w)

    def meer_minder(nieuw, oud):
        p = round((nieuw / oud - 1) * 100)
        return "evenveel" if p == 0 else f"{abs(p)}% {'meer' if p > 0 else 'minder'}"

    def nu(op, a):
        if op == "maanden":
            m = maanden_nu(int(a[0]))
            if m == list(range(m[0], m[-1] + 1)) and len(m) > 2:
                return f"{MAANDNAMEN[m[0] - 1]} tot en met {MAANDNAMEN[m[-1] - 1]}"
            return opsomming([MAANDNAMEN[x - 1] for x in m])
        if op == "boven":  # gemeenten waar het laatste jaar boven het gemiddelde van dezelfde maanden ligt
            namen_ = [mooi(namen[g]) for g in sorted(df.loc[df["CD_REFNIS_LEVEL"] == 5, "REFNIS"].unique(), key=lambda g: namen[g])
                      if zelfde(a[0], g, JAAR) > gemiddeld(a[0], g)]
            return opsomming(namen_)
        if op == "somgem":  # som van de gemeenten over hun bekende maanden
            return getal(sum(zelfde(a[0], g, JAAR) for g in df.loc[df["CD_REFNIS_LEVEL"] == 5, "REFNIS"].unique()))
        if op == "onvolledig":
            return str(sum(len(maanden_nu(g)) < LAATSTE_MAAND for g in df.loc[df["CD_REFNIS_LEVEL"] == 5, "REFNIS"].unique()))
        if op in ("verh26", "verhg26"):  # verhouding van twee kolommen, in het laatste jaar of gemiddeld
            v = (zelfde(a[0], int(a[2]), JAAR) / zelfde(a[1], int(a[2]), JAAR) if op == "verh26"
                 else gemiddeld(a[0], int(a[2])) / gemiddeld(a[1], int(a[2])))
            return getal(v) if a[0] == "opp" else komma(v)
        if op == "p100k":  # vergunde woningen in het laatste jaar per 100.000 inwoners (bevolking 2025)
            return getal(zelfde("won", int(a[0]), JAAR) / INWONERS_GEWEST[int(a[0])][-1] * 100_000)
        if op == "telonder":  # aantal gemeenten met minder dan a[1] in het laatste jaar
            gem = df.loc[df["CD_REFNIS_LEVEL"] == 5, "REFNIS"].unique()
            return str(sum(zelfde(a[0], g, JAAR) < int(a[1]) for g in gem))
        if op == "aandeel26":
            deel = sum(zelfde(a[0], int(g), JAAR) for g in a[1].split(","))
            return f"{getal(deel / zelfde(a[0], 4000, JAAR) * 100)}%"
        kolom, gebied = a[0], int(a[1])
        nieuw = zelfde(kolom, gebied, JAAR)
        if nieuw is None:
            raise SystemExit(f"Onvolledig cijfer in de tekst: {op} {kolom} {gebied}")
        if op == "geen":  # schrijft 'geen enkele' en controleert dat het echt nul is
            if nieuw != 0:
                raise SystemExit(f"Niet nul: {op} {kolom} {gebied}")
            return "geen enkele"
        if op == "n26":
            return getal(nieuw)
        if op == "g26":
            return getal(gemiddeld(kolom, gebied))
        if op == "vg26":
            return meer_minder(nieuw, gemiddeld(kolom, gebied))
        oud = zelfde(kolom, gebied, JAAR - 1)
        if oud is None:
            raise SystemExit(f"{JAAR - 1} onvolledig: {op} {kolom} {gebied}")
        if op == "n25":
            return getal(oud)
        if op == "v25":
            return meer_minder(nieuw, oud)
        if op == "sinds":  # 'het hoogste/laagste aantal sinds ...' voor dezelfde maanden
            hoog = a[2] == "hoog"
            jaren = [j for j in range(1996, JAAR) if (v := zelfde(kolom, gebied, j)) is not None
                     and (v >= nieuw if hoog else v <= nieuw)]
            woord = "hoogste" if hoog else "laagste"
            if not jaren:
                return f"het {woord} aantal sinds het begin van de cijfers in 1996"
            if jaren[-1] == JAAR - 1:
                raise SystemExit(f"Geen record: {op} {a}")
            return f"het {woord} aantal sinds {jaren[-1]}"
        raise SystemExit(f"Onbekende opdracht: {op}")
    namen = dict(zip(df["REFNIS"], df["REFNIS_NL"]))

    def vul(m):
        op, *a = m[1].split()
        if op == "gem":
            return getal(gem(a[0], int(a[1]), a[2]))
        if op == "jaar":
            return getal(som(a[0], int(a[1]), int(a[2]), 12 if int(a[1]) > 4000 else 0))
        if op == "ja":
            return getal(som(a[0], int(a[1]), int(a[2]), LAATSTE_MAAND))
        if op == "maand":
            jaar, maand = map(int, a[2].split("-"))
            return getal(_tekstdata.loc[(int(a[1]), jaar, maand)][KORT[a[0]]])
        if op in NU_OPS:
            return nu(op, a)
        def reeks(kolom, gebied, van, tot):  # som van een maand tot en met een andere maand, ook over de jaargrens
            van, tot = (int(x.split("-")[0]) * 12 + int(x.split("-")[1]) for x in (van, tot))
            t = df["CD_YEAR"] * 12 + df["CD_PERIOD"]
            s = df.loc[(df["REFNIS"] == int(gebied)) & (df["CD_PERIOD"] > 0) & t.between(van, tot), KORT[kolom]]
            if len(s) != tot - van + 1 or s.isna().any():
                raise SystemExit(f"Onvolledig cijfer in de tekst: {m[1]}")
            return s.sum()
        if op == "reeks":
            return getal(reeks(*a))
        if op == "reeksverschil":  # tweede periode tegenover de eerste: "x% meer" of "x% minder"
            v = reeks(a[0], a[1], a[4], a[5]) / reeks(a[0], a[1], a[2], a[3]) - 1
            p = round(abs(v) * 100)
            return "evenveel" if p == 0 else f"{p}% {'meer' if v > 0 else 'minder'}"
        if op in ("per", "per0"):
            v = gem(a[0], int(a[2]), a[3]) / gem(a[1], int(a[2]), a[3])
            return komma(v) if op == "per" else getal(v)
        if op == "deel":
            return f"{getal(gem(a[0], int(a[2]), a[3]) / gem(a[1], int(a[2]), a[3]) * 100)}%"
        if op == "daling":
            v = som(a[0], int(a[1]), int(a[3]), LAATSTE_MAAND) / som(a[0], int(a[1]), int(a[2]), LAATSTE_MAAND)
            if v >= 1:
                raise SystemExit(f"Geen daling: {m[1]}")
            return f"{getal((1 - v) * 100)}%"
        if op == "stijging":  # zonder teken; de zin zegt of het meer of minder is
            return f"{getal(abs(gem(a[0], int(a[1]), a[3]) / gem(a[0], int(a[1]), a[2]) - 1) * 100)}%"
        if op == "inw":
            return getal(gem("won", int(a[0]), "2021-2025") / inwoners(int(a[0])) * 100_000)
        if op == "woongeb":
            n = NOEMERS.loc[NOEMERS["refnis"] == int(a[0]), "woongebouwen_2026"].iloc[0]
            return getal(gem("reno", int(a[0]), "2021-2025") / n * 10_000)
        if op in ("evo", "evodaling"):
            p = evo[namen[int(a[0])]][2]
            return procent(p) if op == "evo" else f"{abs(round(p))}%"
        raise SystemExit(f"Onbekende opdracht in analyse.html: {m[0]}")

    return re.sub(r"\[\[(.+?)\]\]", vul, tekst)


# De titel is een conclusie: herlees die als de cijfers veranderen
HTML = """<!DOCTYPE html>
<html lang="nl-BE">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bouwvergunningen in Brussel</title>
<style>
:root { color-scheme: light; --vlak:#fff; --inkt:#191919; --inkt2:#666; --raster:#e7e7e7; --as:#c2c2c2; --accent:#257de0; --stil:#c2c2c2; --licht:#b6d5f8; --g2:#f47230; --g3:#00b894;
  --d0:#c23536; --d1:#ec7f7d; --d2:#f8cfce; --d3:#e7e7e7; --d4:#cce3fd; --d5:#6aabf1; --d6:#2370cd;
  --q0:#f1f1f1; --q1:#cce3fd; --q2:#9dc8f7; --q3:#519ced; --q4:#2370cd; --q5:#0f4a96; --laag:#191919; --hoog:#fff; }
@media (prefers-color-scheme: dark) {
  :root { color-scheme: dark; --vlak:#191919; --inkt:#efefef; --inkt2:#9c9c9c; --raster:#303030; --as:#474747; --accent:#338ced; --stil:#5c5c5c; --licht:#27486e; --g2:#e76624; --g3:#00a888;
  --d0:#f08a89; --d1:#b8403f; --d2:#6b2c2d; --d3:#383838; --d4:#1a3f6b; --d5:#2370cd; --d6:#6aabf1;
  --q0:#262626; --q1:#0e3d7e; --q2:#1757ac; --q3:#2370cd; --q4:#6aabf1; --q5:#b6d5f8; --laag:#fff; --hoog:#0b0b0b; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--vlak); color:var(--inkt); font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }
main { max-width:720px; margin:0 auto; padding:40px 16px; }
h1 { font-size:clamp(1.5rem,5vw,2rem); line-height:1.2; margin:0 0 12px; text-wrap:balance; }
h2 { font-size:1.125rem; margin:0; }
p { margin:0; }
section { margin-top:40px; }
.sub, footer { color:var(--inkt2); font-size:.875rem; }
.plot { position:relative; height:240px; margin:28px 76px 32px 44px; }
.grid { position:absolute; left:0; right:0; border-top:1px solid var(--raster); }
.grid:first-child { border-color:var(--as); }
.grid span { position:absolute; right:100%; top:-.75em; margin-right:8px; font-size:.75rem; color:var(--inkt2); font-variant-numeric:tabular-nums; }
.cols { position:absolute; inset:0; display:flex; }
.col { position:relative; flex:1; display:flex; align-items:flex-end; justify-content:center; outline:0; }
.bar { position:relative; width:calc(100% - 4px); max-width:24px; background:var(--stil); border-radius:4px 4px 0 0; }
.nu .bar { background:var(--accent); }
.col:hover .bar, .col:focus-visible .bar { filter:brightness(.85); }
.col:focus-visible { outline:2px solid var(--accent); outline-offset:1px; }
.bar b { position:absolute; bottom:100%; left:50%; transform:translateX(-50%); margin-bottom:5px; font-size:.8125rem; line-height:1.2; background:var(--vlak); }
.jaar { position:absolute; top:100%; margin-top:6px; font-size:.75rem; color:var(--inkt2); }
.jaar i { font-style:normal; }
.nu .jaar { color:var(--inkt); font-weight:600; }
.gem { position:absolute; z-index:1; left:0; right:0; height:1.5px; pointer-events:none;
  background:repeating-linear-gradient(90deg,var(--inkt2) 0 6px,transparent 6px 10px); }
.gem span { position:absolute; left:100%; top:50%; transform:translateY(-50%); margin-left:8px; font-size:.75rem; line-height:1.3; color:var(--inkt2); }
.noot { margin-bottom:12px; }
.noot b { color:var(--inkt); }
.tekst { margin-top:56px; }
.tekst h2 { font-size:1.5rem; line-height:1.25; text-wrap:balance; }
.tekst h3 { font-size:1.0625rem; line-height:1.3; margin:24px 0 4px; }
.tekst p { max-width:66ch; }
.tekst p + p, .tekst h2 + p { margin-top:12px; }
a { color:inherit; text-decoration-color:var(--accent); text-underline-offset:3px; }
a:hover { text-decoration-thickness:2px; }
a:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
details { font-size:.875rem; }
summary { cursor:pointer; color:var(--inkt2); }
table { border-collapse:collapse; margin-top:8px; font-variant-numeric:tabular-nums; }
th, td { padding:4px 24px 4px 0; text-align:left; font-weight:400; border-bottom:1px solid var(--raster); }
td { text-align:right; padding-right:0; }
thead th { color:var(--inkt2); }
footer { margin-top:40px; border-top:1px solid var(--raster); padding-top:16px; }
#tip { position:fixed; z-index:2; pointer-events:none; background:var(--vlak); border:1px solid var(--as); border-radius:6px; padding:6px 10px; font-size:.8125rem; line-height:1.4; color:var(--inkt2); }
#tip strong { display:block; color:var(--inkt); font-size:1rem; }
#tip span { display:block; }
.knoppen { display:flex; flex-wrap:wrap; gap:6px; margin-top:16px; }
button { font:inherit; font-size:.8125rem; padding:4px 10px; color:var(--inkt); background:none; border:1px solid var(--as); border-radius:6px; cursor:pointer; }
button:hover { border-color:var(--inkt2); }
button[aria-pressed=true] { border-color:var(--accent); box-shadow:inset 0 0 0 1px var(--accent); }
button:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
.legende { display:flex; flex-wrap:wrap; align-items:center; gap:0 8px; margin-top:16px; font-size:.875rem; }
.paar { display:flex; align-items:center; gap:8px; }
.legende b { margin-right:12px; }
.k1, .k2 { width:20px; border-top:3px solid var(--accent); }
.k2 { border-top:2px dashed var(--inkt2); }
.plot.lijn { height:340px; margin:20px 8px 36px 44px; cursor:pointer; }
svg { position:absolute; inset:0; width:100%; height:100%; overflow:visible; }
svg path { fill:none; stroke-linecap:round; stroke-linejoin:round; vector-effect:non-scaling-stroke; }
.gemeente path { stroke:var(--licht); stroke-width:1.5px; }
.gemeente .los { stroke-width:5px; }
.gemeente .punten { display:none; }
.gemeente.aan path { stroke:var(--accent); stroke-width:2.5px; }
.gemeente.aan .punten { display:inline; stroke-width:8px; }
.gemlijn { stroke:var(--inkt2); stroke-width:2px; stroke-dasharray:6 4; }
svg .gemlijn { stroke-linecap:butt; }
.lijn .jaar { transform:translateX(-50%); }
.scroll { overflow-x:auto; }
.scroll td, .scroll thead th + th { padding-left:12px; text-align:right; }
.scroll th { white-space:nowrap; }
.q0 { background:var(--q0); } .q1 { background:var(--q1); } .q2 { background:var(--q2); }
.q3 { background:var(--q3); } .q4 { background:var(--q4); } .q5 { background:var(--q5); }
.leeg { background:repeating-linear-gradient(45deg,var(--raster) 0 2px,transparent 2px 6px); }
.d0 { background:var(--d0); fill:var(--d0); }
.d1 { background:var(--d1); fill:var(--d1); }
.d2 { background:var(--d2); fill:var(--d2); }
.d3 { background:var(--d3); fill:var(--d3); }
.d4 { background:var(--d4); fill:var(--d4); }
.d5 { background:var(--d5); fill:var(--d5); }
.d6 { background:var(--d6); fill:var(--d6); }
use.q0 { fill:var(--q0); }
use.q1 { fill:var(--q1); }
use.q2 { fill:var(--q2); }
use.q3 { fill:var(--q3); }
use.q4 { fill:var(--q4); }
use.q5 { fill:var(--q5); }
use.leeg { fill:url(#arcering); }
.p0 { fill:var(--vlak); } .p1 { fill:var(--as); }
svg.bron { width:0; height:0; inset:auto; }
.bronlijn { margin:12px 0 0; font-size:.75rem; color:var(--inkt2); }
svg path.vorm { fill:inherit; stroke:inherit; stroke-width:inherit; }
.kaart { position:relative; max-width:640px; margin:20px auto 16px; }
.kaart use { stroke:var(--vlak); stroke-width:1.5px; }
.kaart use:hover { filter:brightness(.88); }
.kaart span { position:absolute; transform:translate(-50%,-50%); background:none; pointer-events:none; text-align:center; font-size:.6875rem; line-height:1.15; white-space:nowrap; color:var(--laag); }
.kaart span i { display:block; font-style:normal; }
.kaart span b { font-size:.8125rem; }
.kaart .q4, .kaart .q5, .kaart .d0, .kaart .d6 { color:var(--hoog); }
.kaart .leeg { color:var(--inkt); }
.kaart .leeg b, .kaart .leeg i { background:var(--vlak); padding:0 3px; border-radius:3px; width:fit-content; margin:0 auto; }
.sleutel { display:flex; flex-wrap:wrap; gap:4px 14px; margin-top:16px; font-size:.75rem; color:var(--inkt2); }
.sleutel span { display:flex; align-items:center; gap:6px; }
.sleutel i { width:14px; height:14px; border-radius:3px; }
.heat { width:100%; table-layout:fixed; border-collapse:separate; border-spacing:2px; margin-top:12px; font-size:.75rem; }
.heat th { border:0; padding:0 6px 0 0; line-height:1.2; }
.heat thead th:first-child { width:148px; }
.heat thead th + th { text-align:center; padding:0; }
.heat thead i { font-style:normal; }
.heat td { border:0; padding:0; height:26px; text-align:center; border-radius:3px; color:var(--laag); }
.heat td.q4, .heat td.q5 { color:var(--hoog); }
.heat td.leeg { color:var(--inkt); }
.heat td:hover { outline:2px solid var(--inkt); }
.minis { display:grid; grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:24px 16px; margin:20px 0 16px; }
.mini h3 { margin:0; font-size:.8125rem; line-height:1.3; }
.mini p { font-size:.8125rem; color:var(--inkt2); }
.vak { position:relative; height:90px; margin:10px 0 0 26px; }
.vak .grid span { font-size:.6875rem; margin-right:5px; }
.vak .eigen { stroke:var(--accent); stroke-width:2px; }
.vak .los { stroke-width:5px; }
.vak .gemlijn { stroke-width:1.5px; stroke-dasharray:4 3; }
.uiteinden { display:flex; justify-content:space-between; margin:4px 0 0 26px; font-size:.6875rem; color:var(--inkt2); }
.g1 { --kleur:var(--accent); } .g2 { --kleur:var(--g2); } .g3 { --kleur:var(--g3); }
.regio { gap:4px 20px; }
.regio .k1 { border-color:var(--kleur); }
.index { cursor:default; }
.index svg path { stroke:var(--kleur); stroke-width:2px; }
.index svg .g1 path { stroke-width:3px; }
/* Brussel rood, Vlaanderen en Wallonië in twee blauwtinten en dunner (grafiek met de gewesten per maand) */
.rood-blauw .g1 { --kleur:#ff0033; }  /* het rood van de scrolly-grafiek in bruzz.html */ .rood-blauw .g2 { --kleur:#6b6b6b; } .rood-blauw .g3 { --kleur:#b3b3b3; }
.rood-blauw .index svg .g1 path { stroke-width:2px; }
.rood-blauw .index svg .g2 path, .rood-blauw .index svg .g3 path { stroke-width:1.5px; }
.rood-blauw .regio .g2 .k1, .rood-blauw .regio .g3 .k1 { border-top-width:2px; }
.index svg .stip { stroke-width:8px !important; }
.grid.basis { border-color:var(--inkt2); }
.maand { cursor:default; }
.maand svg path { stroke:var(--accent); stroke-width:2.5px; }
.maand svg .stip { stroke-width:8px; }
.maand .gem span { left:0; top:auto; bottom:4px; transform:none; margin:0; padding-right:4px; background:var(--vlak); }
.notitie { position:absolute; z-index:1; transform:translateX(-50%); font-size:.75rem; line-height:1.25; color:var(--inkt2); text-align:center; white-space:nowrap; pointer-events:none; }
.notitie b { display:block; color:var(--inkt); font-size:.875rem; }
.notitie.boven { margin-bottom:8px; }
.notitie.onder { margin-top:8px; }
.notitie.rechts { transform:translateX(-100%); margin-left:6px; text-align:right; }
.kruis { position:absolute; top:0; bottom:0; border-left:1px solid var(--as); }
@media (max-width:520px) {
  .heat thead i, .heat td span, .kaart span i { display:none; }
  .kaart span b { font-size:.625rem; letter-spacing:-.02em; }
  .heat thead th:first-child { width:104px; }
  .jaar i { display:none; }
  .nu .bar b { left:auto; right:0; transform:none; }
}
</style>
</head>
<body>
<main>
<h1>Brussel vergunt weer meer nieuwe woningen, maar renovaties blijven achter</h1>
<p>__INTRO__</p>
__GRAFIEKEN__
<footer>Het gemiddelde is berekend over __PERIODE__. Vergunde woningen zijn niet noodzakelijk gebouwd. Enkele grote projecten kunnen het aantal nieuwe woningen sterk beïnvloeden. Cijfers over de laatste twee jaar zijn voorlopig en kunnen nog wijzigen. Gegevens: Statbel, bouwvergunningen, bevolking en gebouwenpark (CC BY 4.0), eigen berekeningen. Gemeentegrenzen: Paradigm, opendata.brussels.be (CC0).</footer>
</main>
<div id="tip" hidden><strong></strong><span></span><span></span><span></span></div>
<script>
const tip = document.getElementById("tip"), [waarde, jaar, gem, extra] = tip.children;
function toon(col) {
  waarde.textContent = col.dataset.waarde;
  jaar.textContent = "Januari-augustus " + col.dataset.jaar;
  gem.textContent = "Gemiddelde: " + col.dataset.gem;
  tip.hidden = false;
  const r = col.querySelector(".bar").getBoundingClientRect(), t = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2)) + "px";
  tip.style.top = Math.max(8, r.top - t.height - 26) + "px";
}
const weg = () => { tip.hidden = true; extra.textContent = ""; };
for (const col of document.querySelectorAll(".col")) {
  col.addEventListener("pointerenter", () => toon(col));
  col.addEventListener("pointerleave", weg);
  col.addEventListener("focus", () => toon(col));
  col.addEventListener("blur", weg);
}

// Lijngrafieken per gemeente
function lijngrafiek(sectie) {
  const D = JSON.parse(sectie.querySelector(".data").textContent);
  const plot = sectie.querySelector(".plot.lijn"), svg = plot.querySelector("svg");
  const groepen = new Map([...svg.querySelectorAll(".gemeente")].map(g => [g.dataset.naam, g]));
  const knoppen = [...sectie.querySelectorAll(".knoppen button")];
  let keuze = D.keuze, actief = null;
  function markeer(naam) {
    if (naam === actief) return;
    groepen.get(actief)?.classList.remove("aan");
    const g = groepen.get(naam);
    g.classList.add("aan");
    svg.append(g, svg.querySelector(".gemlijn"));
    sectie.querySelector(".gekozen").textContent = naam;
    actief = naam;
  }
  function kies(naam) {
    keuze = naam;
    for (const k of knoppen) k.setAttribute("aria-pressed", k.textContent === naam);
    markeer(naam);
  }
  function dichtst(e) {
    const r = plot.getBoundingClientRect(), n = D.jaren.length;
    const i = Math.max(0, Math.min(n - 1, Math.floor((e.clientX - r.left) / r.width * n)));
    const v = (1 - (e.clientY - r.top) / r.height) * D.top;
    let naam = null, best = Infinity;
    for (const [k, w] of Object.entries(D.gemeenten)) {
      if (w[i] === null) continue;
      const a = Math.abs(w[i] - v);
      if (a < best || (a === best && k === keuze)) { best = a; naam = k; }
    }
    return { naam, i, r };
  }
  function volg(e) {
    const { naam, i, r } = dichtst(e);
    markeer(naam);
    waarde.textContent = D.gemeenten[naam][i].toLocaleString("nl-BE");
    jaar.textContent = naam + ", " + D.jaren[i];
    gem.textContent = "Gemiddelde: " + D.gem[i];
    tip.hidden = false;
    const t = tip.getBoundingClientRect();
    const px = r.left + (i + .5) / D.jaren.length * r.width, py = r.top + (1 - D.gemeenten[naam][i] / D.top) * r.height;
    tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, px - t.width / 2)) + "px";
    tip.style.top = Math.max(8, py - t.height - 14) + "px";
  }
  plot.addEventListener("pointermove", volg);
  plot.addEventListener("pointerleave", () => { weg(); markeer(keuze); });
  plot.addEventListener("click", e => { kies(dichtst(e).naam); volg(e); });
  for (const k of knoppen) k.addEventListener("click", () => kies(k.textContent));
  kies(keuze);
}
document.querySelectorAll(".gemeenten").forEach(lijngrafiek);
// Heatmap en small multiples: tekst staat klaar als "waarde|regel 1|regel 2"
function toonTekst(tekst, px, py) {
  [waarde.textContent, jaar.textContent, gem.textContent, extra.textContent = ""] = tekst.split("|");
  tip.hidden = false;
  const t = tip.getBoundingClientRect();
  tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, px - t.width / 2)) + "px";
  tip.style.top = Math.max(8, py - t.height - 8) + "px";
}
for (const vlak of document.querySelectorAll(".kaart use")) {
  vlak.addEventListener("pointermove", e => toonTekst(vlak.dataset.tip, e.clientX, e.clientY - 6));
  vlak.addEventListener("pointerleave", weg);
}
for (const cel of document.querySelectorAll(".heat td")) {
  cel.addEventListener("pointerenter", () => {
    const r = cel.getBoundingClientRect();
    toonTekst(cel.dataset.tip, r.left + r.width / 2, r.top);
  });
  cel.addEventListener("pointerleave", weg);
}
for (const vak of document.querySelectorAll(".vak, .index, .maand")) {
  const tips = JSON.parse(vak.dataset.tips), kruis = vak.querySelector(".kruis");
  vak.addEventListener("pointermove", e => {
    const r = vak.getBoundingClientRect();
    const i = Math.max(0, Math.min(tips.length - 1, Math.floor((e.clientX - r.left) / r.width * tips.length)));
    if (kruis) { kruis.hidden = false; kruis.style.left = (i + .5) / tips.length * 100 + "%"; }
    toonTekst(tips[i], r.left + (i + .5) / tips.length * r.width, r.top);
  });
  vak.addEventListener("pointerleave", () => { weg(); if (kruis) kruis.hidden = true; });
}
addEventListener("scroll", weg, { passive: true });
</script>
</body>
</html>
"""


def tegenover(x, basis):
    p = round(float((x / basis - 1) * 100))
    return "evenveel als" if p == 0 else f"{abs(p)}% {'meer' if p > 0 else 'minder'} dan"


w, r = "Nieuwe woningen", "Woongebouwen met renovatievergunning"
intro = (
    f"In de eerste acht maanden van {JAAR} werden {getal(nu[w])} nieuwe woningen vergund, "
    f"{tegenover(nu[w], vorig[w])} in dezelfde periode van {JAAR - 1} en "
    f"{tegenover(nu[w], gemiddelde[w])} het gemiddelde van de tien jaar ervoor. "
    f"Daarnaast kregen {getal(nu[r])} woongebouwen een renovatievergunning, "
    f"{tegenover(nu[r], gemiddelde[r])} gemiddeld."
)
# Grafieken voor het BRUZZ-artikel: apart bewaard, zodat bruzz_artikel.py ze kan gebruiken,
# ook als ze niet (meer) in tests.html staan
maandgrafiek = voortschrijdend("MS_DWELLING_RES_NEW", "Hoeveel nieuwe woningen vergunt Brussel per maand? Bekijk de evolutie.", 50,
                               laagste=(2016, 2025), hoogste=(2021,))
gemeentekaart = herstelkaart("MS_DWELLING_RES_NEW", "Van 699 in Brussel-Stad tot geen enkele in Sint-Gillis: zoveel nieuwe woningen vergunde elke gemeente")
gewestgrafiek = gewesten_maand("MS_BUILDING_RES_RENOVATION", "Brussel raakte zijn voorsprong op de andere gewesten grotendeels kwijt", 20)
(MAP / "bruzz_grafieken.html").write_text(
    "<!-- Gemaakt door vergelijk_2026.py voor bruzz_artikel.py: niet met de hand aanpassen -->\n"
    + maandgrafiek + gemeentekaart + gewestgrafiek, encoding="utf-8")

pagina = (
    HTML.replace("__INTRO__", intro)
    .replace("__PERIODE__", f"januari-augustus {IJK_START}-{IJK_EINDE}")
    # Voorlopig alleen renovaties: alle grafieken over nieuwbouw staan in commentaar (ze worden wel gemaakt)
    .replace("__GRAFIEKEN__", in_commentaar(
                 nightingale("MS_DWELLING_RES_NEW", "Drie gemeenten dragen ruim twee derde van het herstel")
                 + gemeentekaart
                 + heatmap("MS_DWELLING_RES_NEW", "Nieuwe woningen: pieken per gemeente en jaar"))
             + grafiek(r, "Vergunde renovaties van woongebouwen", 500)
             + in_commentaar(gewesten("MS_DWELLING_RES_NEW", "Nieuwe woningen: Brussel vergeleken met Vlaanderen en Wallonië", 100))
             + gewesten_maand("MS_BUILDING_RES_RENOVATION", "Brussel vergeleken met de andere gewesten", 20)
             + kaart_vormen()
             # De twee kaarten over nieuwbouw staan voorlopig in commentaar: ze worden wel gemaakt, maar niet getoond
             + in_commentaar(
                 kaart_ratio("MS_DWELLING_RES_NEW", "Kaart: vergunde nieuwe woningen per 100.000 inwoners", "woningen",
                             NOEMERS[[f"inwoners_{j}" for j in range(RATIO_START, RATIO_EINDE + 1)]].mean(axis=1),
                             "inwoners", [100, 200, 300, 500],
                             "Enkele grote projecten kunnen het cijfer van een gemeente sterk verhogen.", 100_000)
                 + kaart_verschil("MS_DWELLING_RES_NEW", f"Kaart: nieuwe woningen, {JAAR} vergeleken met {JAAR - 1}",
                                  "vergunde woningen", (10, 50, 100), "Eén groot project kan het verschil al bepalen."))
             + kaart_ratio("MS_BUILDING_RES_RENOVATION", "Kaart: renovaties per 10.000 woongebouwen", "woongebouwen met een renovatievergunning",
                           NOEMERS["woongebouwen_2026"], "woongebouwen", [40, 70, 100, 130],
                           "Renovaties zijn woongebouwen met een renovatievergunning. Woongebouwen zijn huizen en appartementsgebouwen in 2026, zonder handelshuizen.",
                           10_000, twaalf=True)
             + kaart_ratio("MS_BUILDING_RES_RENOVATION", "Kaart: renovaties per 10.000 woongebouwen, laatste twaalf volledige maanden",
                           "woongebouwen met een renovatievergunning",
                           NOEMERS["woongebouwen_2026"], "woongebouwen", [40, 70, 100, 130],
                           "Dit zijn de laatste twaalf maanden op rij waarvoor alle 19 gemeenten cijfers hebben. "
                           "Woongebouwen zijn huizen en appartementsgebouwen in 2026, zonder handelshuizen.",
                           10_000, twaalf=True, eind=laatste_volledige_twaalf("MS_BUILDING_RES_RENOVATION"))
             + kaart_evolutie("MS_BUILDING_RES_RENOVATION", "Kaart: evolutie van de renovaties per gemeente")
             + verschilkaart_procent("MS_BUILDING_RES_RENOVATION",
                                     "Kaart: renovaties, voorbije twaalf maanden vergeleken met de twaalf maanden ervoor")
             + tekst_invullen((MAP / "analyse.html").read_text(encoding="utf-8")))
)
(MAP / "tests.html").write_text(pagina, encoding="utf-8")
print(samenvatting.to_string())
