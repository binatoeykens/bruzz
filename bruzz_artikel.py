"""Maak bruzz.html: het artikel in de opmaak van BRUZZ, met de grafieken uit bruzz_grafieken.html.

Leest  bruzz_sjabloon.html (opmaak en tekst van het artikel)
       bruzz_grafieken.html (gemaakt door vergelijk_2026.py: daar komen de grafieken uit)
Maakt  bruzz.html (wordt bij elke run overschreven: pas de tekst aan in bruzz_sjabloon.html)
"""
import re
from pathlib import Path

MAP = Path(__file__).parent

tests = (MAP / "bruzz_grafieken.html").read_text(encoding="utf-8")
secties = re.findall(r"<section>.*?</section>", tests, flags=re.S)
grafiek = next((s for s in secties if 'class="plot lijn maand"' in s), None)
if grafiek is None:
    raise SystemExit("Geen grafiek per maand gevonden in bruzz_grafieken.html: draai eerst vergelijk_2026.py.")

# Splits de grafiek: titel en plot blijven staan in de scrolly, de leesuitleg en de bron komen eronder
binnen = grafiek[len("<section>"):-len("</section>")]
i = [m.start() for m in re.finditer(r'\n  <p class="sub">', binnen)][1]
vast = f'<div class="grafiek">{binnen[:i]}\n</div>'
uitleg = re.match(r'\n  <p class="sub">(.*?)</p>', binnen[i:], flags=re.S)
# Geen "Bekijk als tabel" in het artikel
rest = re.sub(r'\n?\s*<details><summary>Bekijk als tabel</summary>.*?</details>', "", binnen[i + uitleg.end():], flags=re.S)
noot = (f'<div class="grafiek grafiek-noot">\n  <details><summary>Hoe lees je deze grafiek?</summary><p>{uitleg[1]}</p></details>{rest}\n'
        '  <p class="bron">Bron: Statbel, bouwvergunningen (CC BY 4.0), eigen berekeningen</p>\n</div>')

kaart = re.search(r'<section class="herstelkaart"[^>]*>.*?</section>', tests, flags=re.S)
if kaart is None:
    raise SystemExit("Geen kaart per gemeente gevonden in bruzz_grafieken.html: draai eerst vergelijk_2026.py.")
kaart = re.sub(r'\n?\s*<details><summary>Cijfers per gemeente als tabel</summary>.*?</details>', "", kaart[0], flags=re.S)
kaart = kaart.replace('<section class="herstelkaart"', '<section class="herstelkaart grafiek"', 1).replace(
    "</section>", '  <p class="bron">Bron: Statbel, bouwvergunningen (CC BY 4.0), eigen berekeningen</p>\n</section>')

gewesten = re.search(r'<section class="rood-blauw">.*?</section>', tests, flags=re.S)
if gewesten is None:
    raise SystemExit("Geen grafiek van de gewesten gevonden in bruzz_grafieken.html: draai eerst vergelijk_2026.py.")
gewesten = (gewesten[0].replace('<section class="rood-blauw">', '<section class="grafiek gewesten">', 1)
            .replace('<p class="bronlijn">', '<p class="bron">')
            # Kortere tooltip op mobiel: de eenheid staat al in de ondertitel
            .replace(" per 10.000 woongebouwen (", " ("))

# Bovenaan in de broncode
TEKENING = r"""<!--
⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣤⣤⣤⣤⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⢠⣿⠋⠀⠀⠙⢿⣦⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⣸⡇⠀⠀⠀⠀⠀⠙⢿⣦⡀⠀⠀⢀⣀⣀⣠⣤⣀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⣿⠇⠀⠀⠀⠀⠀⠀⠀⠙⠿⠿⠟⠛⠛⠋⠉⠉⠛⣷⡄
⠀⠀⠀⠀⠀⠀⠀⢠⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇
⠀⠀⠀⠀⣀⣤⣶⠿⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡿⠃
⠀⣠⣶⠿⠛⠉⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣠⡿⠃⠀
⢸⡟⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢠⡿⠁⠀⠀
⢸⣧⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⣷⡀⠀⠀
⠀⠙⠿⣶⣤⣀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⣷⡄⠀
⠀⠀⠀⠀⠉⠛⠿⣶⣄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⣿⡄
⠀⠀⠀⠀⠀⠀⠀⠘⣿⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇
⠀⠀⠀⠀⠀⠀⠀⠀⣿⡆⠀⠀⠀⠀⠀⠀⠀⣠⣶⣶⣦⣤⣤⣄⣀⣀⣤⡿⠃
⠀⠀⠀⠀⠀⠀⠀⠀⢹⡇⠀⠀⠀⠀⠀⣠⣾⠏⠀⠀⠀⠈⠉⠉⠙⠛⠉⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠘⣿⣄⠀⠀⣠⣾⠟⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠛⠛⠛⠛⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀

            tibo

   Grotere appartementsblokken trekken cijfers woningbouw uit het slop
   Data: Statbel, bouwvergunningen en gebouwenpark (CC BY 4.0)
-->
"""

sjabloon = (MAP / "bruzz_sjabloon.html").read_text(encoding="utf-8")
# Notities in <!-- commentaar --> zijn voor wie de bestanden bewerkt: niet voor de lezer
pagina = re.sub(r"[ \t]*<!--.*?-->\n?", "", sjabloon, flags=re.S)
for naam in ("__GRAFIEK_MAAND__", "__GRAFIEK_NOOT__", "__GRAFIEK_KAART__", "__GRAFIEK_GEWESTEN__"):
    if pagina.count(naam) != 1:
        raise SystemExit(f"{naam} moet precies een keer in bruzz_sjabloon.html staan, buiten commentaar.")
pagina = (pagina.replace("__GRAFIEK_MAAND__", vast).replace("__GRAFIEK_NOOT__", noot)
          .replace("__GRAFIEK_KAART__", kaart).replace("__GRAFIEK_GEWESTEN__", gewesten))
pagina = pagina.replace("<!DOCTYPE html>\n", "<!DOCTYPE html>\n" + TEKENING, 1)
(MAP / "bruzz.html").write_text(pagina, encoding="utf-8")
print(f"bruzz.html gemaakt ({len(pagina.encode()) // 1024} kB)")
