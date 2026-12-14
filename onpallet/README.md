# Onpallet

Palletisatie van identieke dozen op een (euro)pallet, met plaatje. Geen extra Python-pakketten nodig.

```
python3 -I onpallet.py 400 250 110 --netto 5 --bruto 5.6 --uit /tmp/pallet.png
python3 -I onpallet.py 40 25 11 --cm --bruto 5.6 --json --uit /tmp/pallet.png   # voor andere skills
python3 -I test_onpallet.py
```

## Gebruik vanuit een andere skill
Roep het script aan met `--json`. Op stdout staat dan precies een JSON-object:
- altijd `ok` (true/false); bij false ook `fout` (tekst).
- bij ok: `dozen_per_laag`, `lagen`, `dozen_per_pallet`, `netto_kg`, `bruto_kg`, `hoogte_totaal_mm`,
  `beperkende_factor` (hoogte/gewicht), `kruisverband`, `patroon`, `vulgraad_oppervlak_pct`,
  `vulgraad_volume_pct`, `ruimte_over_hoogte_mm`, `ruimte_over_gewicht_kg`, `png` en `svg` (paden, png kan null zijn),
  `laag_oneven` en `laag_even` (lijsten van [x, y, lengte, breedte] in mm).
- exitcode 0 = gelukt, 2 = ongeldige invoer, 3 = doos past niet.
Met `--geen-plaatje` alleen de getallen (sneller).
