# Weijert

Stapelplan voor een (euro)pallet met een of meer doosmaten, met plaatje. Gebaseerd op de pallet-planner van een collega van Cornelis. Geen extra Python-pakketten nodig.

Wat Weijert meer doet dan Onpallet: meerdere doosmaten boven elkaar, buitenste dozen altijd tegen de palletrand (rechte kanten), per blok lagen spiegelen (patroon A/B), optioneel een staande doos in een opening voorin, en een dozencatalogus (`dozen-catalogus.csv`, Baarssen Fish Processing en Diepvries Urk).

```
python3 -I weijert.py --doos 390x290x110,kg=5.6 --uit /tmp/stapel.png
python3 -I weijert.py --doos 71.025,lagen=6,kg=10.8 --doos "390x290x110,kg=5.6,naam=5 kg" --json --uit /tmp/stapel.png
python3 -I weijert.py --catalogus
python3 -I test_weijert.py
```

Doos-spec: `LxBxH` in mm of een code/naam uit de catalogus, dan komma-opties `lagen=N`, `kg=X` (bruto per doos), `naam=...`, `staand`, `spiegel=vb|lr|rot|geen`, `per=N`. De eerste `--doos` ligt onderop. Alleen de bovenste doos mag zonder `lagen`: die vult tot de maximale hoogte (2150 mm) en het maximale gewicht (1000 kg bruto incl. pallet).

## Gebruik vanuit een andere skill
Met `--json` staat op stdout precies een JSON-object:
- `ok`; bij false de reden in `fout`. Exitcode 0 = gelukt, 2 = ongeldige invoer, 3 = past niet.
- `dozen_per_pallet`, `lagen`, `hoogte_totaal_mm`, `bruto_kg`, `beperkende_factor`, `waarschuwingen` (lijst), `png`, `svg`.
- `secties`: per doosmaat `naam`, `doos_mm`, `lagen`, `van_laag`, `tot_laag`, `dozen_per_laag`, `dozen_per_laag_zonder_staande`, `staande_dozen`, `dozen`, `spiegelen`, `vulgraad_oppervlak_pct`, `patroon_A`, `patroon_B` ([x, y, lengte, breedte] in mm, x langs de voorkant, y = 0 is de voorkant).
