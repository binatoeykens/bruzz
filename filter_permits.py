"""Behoud enkel België, de gewesten, arrondissement Brussel en de 19 gemeenten."""
from pathlib import Path

import pandas as pd

MAP = Path(__file__).parent
BRON = MAP / "TF_BUILDING_PERMITS.xlsx"
DOEL = MAP / "TF_BUILDING_PERMITS_gefilterd.xlsx"

GEBIEDEN = [
    "BELGIE",
    "VLAAMS GEWEST",
    "WAALS GEWEST",
    "BRUSSELS HOOFDSTEDELIJK GEWEST",  # in de bron met een S: BRUSSELS
    "ARRONDISSEMENT BRUSSEL-HOOFDSTAD",
    "ANDERLECHT",
    "BRUSSEL",
    "ELSENE",
    "ETTERBEEK",
    "EVERE",
    "GANSHOREN",
    "JETTE",
    "KOEKELBERG",
    "OUDERGEM",
    "SCHAARBEEK",
    "SINT-AGATHA-BERCHEM",
    "SINT-GILLIS",
    "SINT-JANS-MOLENBEEK",
    "SINT-JOOST-TEN-NODE",
    "SINT-LAMBRECHTS-WOLUWE",
    "SINT-PIETERS-WOLUWE",
    "UKKEL",
    "VORST",
    "WATERMAAL-BOSVOORDE",
]

df = pd.read_excel(BRON, sheet_name="BV_OD")

# Stop als een naam niet in de bron voorkomt, zodat er niets stil wegvalt
ontbrekend = set(GEBIEDEN) - set(df["REFNIS_NL"])
if ontbrekend:
    raise SystemExit(f"Niet gevonden in REFNIS_NL: {sorted(ontbrekend)}")

resultaat = df[df["REFNIS_NL"].isin(GEBIEDEN)]
resultaat.to_excel(DOEL, sheet_name="BV_OD", index=False)

print(f"{len(df)} rijen gelezen, {len(resultaat)} behouden -> {DOEL.name}")
